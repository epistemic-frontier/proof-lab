"""Time worker continuation and warm full retry on the audited Task 06 corpus."""

import argparse
import json
import os
import platform
import subprocess
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from typing import Any

from distinct_stream import ARCHIVE, digest, encode
from parallel_stream import archived_requests, exchange, validate

ROUNDS = 6


@contextmanager
def worker(task: Path, target: str, *options: str) -> Iterator[subprocess.Popen[bytes]]:
    cmd = [
        sys.executable,
        "-m",
        "skfd.proof.agent_handoff",
        "check-stream",
        str(task),
        target,
        "--reuse-suffix",
        *options,
    ]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        try:
            if json.loads(exchange(proc, b"{}\n"))["status"] != "invalid_response":
                raise ValueError("worker warmup failed")
            yield proc
            assert proc.stdin
            proc.stdin.close()
            if proc.wait(timeout=30):
                raise ValueError("worker exited unsuccessfully")
        finally:
            if proc.poll() is None:
                proc.kill()


def batch(
    target: str,
    cases: list[dict[str, Any]],
    requests: list[bytes],
    budget: int,
    initial: subprocess.Popen[bytes],
    fallback: subprocess.Popen[bytes] | None,
    *,
    resume_steps: int | None = None,
) -> dict[str, object]:
    first_ms, terminal_ms = [], []
    replies = {}
    exchanges = executed = 0
    for i, request in enumerate(requests):
        begin = perf_counter_ns()
        msg = json.loads(exchange(initial, request))
        first = perf_counter_ns()
        calls = 1
        prior = 0
        allowance = budget
        while msg["status"] == "step_limit":
            prior += msg["checked_steps"]
            if (
                msg["target"] != target
                or msg["checked_steps"] != allowance
                or msg["next_offset"] != cases[i]["prefix"]["reused"] + prior
                or prior >= cases[i]["suffix"]["checked"]
            ):
                raise ValueError("unexpected suspension")
            if fallback is None:
                control = {
                    "schema": "skfd.stream-control.v1",
                    "action": "resume",
                    "token": msg["token"],
                }
                allowance = resume_steps if resume_steps is not None else budget
                msg = json.loads(exchange(initial, encode(control) + b"\n"))
            else:
                if calls != 1 or "token" in msg:
                    raise ValueError("unexpected full retry")
                msg = json.loads(exchange(fallback, request))
            calls += 1
        end = perf_counter_ns() if calls > 1 else first
        executed += prior + msg["checked_steps"]
        if fallback is None:
            if msg["checked_steps"] > allowance:
                raise ValueError("terminal check exceeded step allowance")
            msg["checked_steps"] += prior
            msg["reused_steps"] -= prior
        replies[i] = encode(msg)
        exchanges += calls
        first_ms.append((first - begin) / 1e6)
        terminal_ms.append((end - begin) / 1e6)
    validate(target, cases, replies)
    return {
        "first_ms": first_ms,
        "terminal_ms": terminal_ms,
        "requests": exchanges,
        "executed_steps": executed,
    }


def replay(seed: Path, task: Path) -> dict[str, object]:
    results = {}
    for target, cases, requests in archived_requests(seed, task):
        budgets = {}
        for budget in (63, 64, 1024):
            opts = ("--max-checked-steps", str(budget))
            rounds = []
            with (
                worker(task, target, *opts, "--max-suspended", "1") as resumable,
                worker(task, target, *opts) as capped,
                worker(task, target) as uncapped,
            ):
                for n in range(ROUNDS):
                    pair = {}
                    for mode in ("resume", "retry") if n % 2 == 0 else ("retry", "resume"):
                        a, b = (resumable, None) if mode == "resume" else (capped, uncapped)
                        pair[mode] = batch(target, cases, requests, budget, a, b)
                    rounds.append(pair)
            budgets[str(budget)] = rounds
        results[target] = budgets
    return {
        "archive_sha256": digest((ARCHIVE / "distinct-stream.json").read_bytes()),
        "seed_sha256": digest(seed.read_bytes()),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "allowed_cpus": sorted(os.sched_getaffinity(0)),
        "targets": results,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("seed", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as directory:
        print(json.dumps(replay(args.seed, Path(directory) / "task.json"), indent=2))
