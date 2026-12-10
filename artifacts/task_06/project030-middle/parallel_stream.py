"""Replay the audited Task 06 candidate set on one or two warm worker processes."""

import argparse
import json
import os
import platform
import subprocess
import sys
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
from time import perf_counter_ns

from distinct_stream import ARCHIVE, digest, encode
from skfd.proof.agent_handoff import Handoff

ROUNDS = 6


def exchange(proc: subprocess.Popen[bytes], request: bytes) -> bytes:
    assert proc.stdin and proc.stdout
    proc.stdin.write(request)
    proc.stdin.flush()
    line: bytes = proc.stdout.readline()
    if not line:
        raise RuntimeError("worker closed its output")
    return line


def send_batch(
    proc: subprocess.Popen[bytes], requests: list[tuple[int, bytes]]
) -> list[tuple[int, bytes]]:
    return [(index, exchange(proc, line)) for index, line in requests]


def pss_kib(proc: subprocess.Popen[bytes]) -> int:
    lines = Path(f"/proc/{proc.pid}/smaps_rollup").read_text().splitlines()
    return int(next(line for line in lines if line.startswith("Pss:")).split()[1])


def validate(target: str, cases: list[dict[str, Any]], replies: dict[int, bytes]) -> None:
    if set(replies) != set(range(len(cases))):
        raise ValueError("missing or extra worker result")
    for i, case in enumerate(cases):
        msg = json.loads(replies[i])
        diag = msg["diagnostic"]
        if (
            msg["target"],
            msg["status"],
            digest(encode(diag)) if diag else None,
            msg["checked_steps"],
            msg["reused_steps"],
        ) != (
            target,
            case["status"],
            case["diagnostic_sha256"],
            case["suffix"]["checked"],
            case["suffix"]["reused"],
        ):
            raise ValueError(f"worker disagrees with archive at {target} candidate {i}")


def trial(
    task: Path,
    target: str,
    requests: list[bytes],
    count: int,
    batches: int,
    check: Callable[[dict[int, bytes]], None],
) -> dict[str, object]:
    # Assign deletion/repair pairs together so each worker gets the same mix.
    shards: list[list[tuple[int, bytes]]] = [[] for _ in range(count)]
    for index, request in enumerate(requests):
        shards[(index // 2) % count].append((index, request))
    cmd = [
        sys.executable,
        "-m",
        "skfd.proof.agent_handoff",
        "check-stream",
        str(task),
        target,
        "--reuse-suffix",
    ]
    with ExitStack() as stack, ThreadPoolExecutor(max_workers=count) as threads:
        start = perf_counter_ns()
        workers = [
            stack.enter_context(
                subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
            )
            for _ in shards
        ]
        try:
            ready = [threads.submit(exchange, proc, b"{}\n") for proc in workers]
            for future in ready:
                if json.loads(future.result(timeout=60))["status"] != "invalid_response":
                    raise ValueError("warmup failed")
            setup_ms = (perf_counter_ns() - start) / 1e6
            before = [pss_kib(proc) for proc in workers]
            elapsed_ms = []
            memory = {}
            for index in range(1, batches + 1):
                batch_start = perf_counter_ns()
                pending = [
                    threads.submit(send_batch, proc, batch) for proc, batch in zip(workers, shards)
                ]
                replies = dict(row for f in pending for row in f.result(timeout=60))
                finish = perf_counter_ns()
                seconds = (finish - batch_start) / 1e9
                elapsed_ms.append((finish - start) / 1e6)
                check(replies)
                if index == 1 or index % 8 == 0 or index == batches:
                    memory[index] = [pss_kib(proc) for proc in workers]
            after = memory[batches]
            for proc in workers:
                assert proc.stdin
                proc.stdin.close()
                if proc.wait(timeout=15):
                    raise ValueError("worker exited unsuccessfully")
        finally:
            for proc in workers:
                if proc.poll() is None:
                    proc.kill()
    if batches > 1:
        return {
            "workers": count,
            "ready_ms": setup_ms,
            "elapsed_ms": elapsed_ms,
            "worker_pss_kib_before": before,
            "worker_pss_kib_by_batch": memory,
        }
    return {
        "workers": count,
        "ready_ms": setup_ms,
        "batch_seconds": seconds,
        "distinct_per_second": len(requests) / seconds,
        "worker_pss_kib_before": before,
        "worker_pss_kib_after": after,
    }


def archived_requests(
    seed: Path, task_path: Path
) -> Iterator[tuple[str, list[dict[str, Any]], list[bytes]]]:
    archive = json.loads((ARCHIVE / "distinct-stream.json").read_bytes())
    manifest = json.loads((ARCHIVE / "task.json").read_bytes())
    if digest(seed.read_bytes()) != archive["seed_sha256"]:
        raise ValueError("unexpected Task 06 seed")
    manifest["base"] = str(seed.resolve())
    audit = json.loads((ARCHIVE / "verification.json").read_bytes())["audit"]
    for key in ("approved_axioms", "expected_exports"):
        policy = seed.parent / manifest[key]
        if digest(policy.read_bytes()) != audit[key + "_sha256"]:
            raise ValueError(f"unexpected {key} policy")
        manifest[key] = str(policy.resolve())
    for target, record in archive["targets"].items():
        manifest["proof_windows"][target] = record["window"]
    task_path.write_bytes(encode(manifest))
    handoff = Handoff.load(task_path)
    for target, record in archive["targets"].items():
        template = handoff.packet(target)["response_template"]
        proof = handoff.workspace.session(target).proof_tokens
        requests = []
        cases = record["cases"]
        for case in cases:
            i = case["offset"]
            steps = tuple(case["steps"])
            if (
                digest(" ".join(proof[:i] + steps + proof[i + 1 :]).encode())
                != case["proof_sha256"]
            ):
                raise ValueError("candidate differs from verified archive")
            requests.append(
                encode(template | {"replace_steps": {"start": i, "stop": i + 1, "steps": steps}})
                + b"\n"
            )
        yield target, cases, requests


def replay(seed: Path, task_path: Path, batches: int = 1) -> dict[str, object]:
    if batches < 1:
        raise ValueError("expected a positive number of batches")
    output = {}
    for target, cases, requests in archived_requests(seed, task_path):
        trials = []
        for iteration in range(ROUNDS):
            for count in (1, 2) if iteration % 2 == 0 else (2, 1):
                metrics = trial(
                    task_path, target, requests, count, batches, partial(validate, target, cases)
                )
                trials.append(metrics)
        output[target] = trials
    return {
        "seed_sha256": digest(seed.read_bytes()),
        "archive_sha256": digest((ARCHIVE / "distinct-stream.json").read_bytes()),
        "allowed_cpus": sorted(os.sched_getaffinity(0)),
        "platform": platform.platform(),
        "python": platform.python_version(),
        "rounds": ROUNDS,
        "batches_per_trial": batches,
        "targets": output,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("seed", type=Path)
    parser.add_argument("--batches", type=int, default=1)
    args = parser.parse_args()
    with TemporaryDirectory() as directory:
        print(json.dumps(replay(args.seed, Path(directory) / "task.json", args.batches), indent=2))
