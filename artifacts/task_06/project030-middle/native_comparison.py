"""Compare warm Python and PyO3 worker feedback and replay the archived final release."""

import argparse
import json
import os
import platform
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from continuation_latency import ROUNDS
from distinct_stream import ARCHIVE, digest
from parallel_stream import archived_requests, exchange, validate


def batch(command: list[str], requests: list[bytes]) -> tuple[list[int], dict[int, bytes]]:
    replies, timings = {}, []
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        try:
            if json.loads(exchange(proc, b"{}\n"))["status"] != "invalid_response":
                raise ValueError("warmup failed")
            for i, request in enumerate(requests):
                start = perf_counter_ns()
                replies[i] = exchange(proc, request)
                timings.append(perf_counter_ns() - start)
            assert proc.stdin
            proc.stdin.close()
            if proc.wait(timeout=30):
                raise ValueError("worker failed")
        finally:
            if proc.poll() is None:
                proc.kill()
    return timings, replies


def run(seed: Path, worker: Path, extension: Path, knife: Path, root: Path) -> dict[str, object]:
    commands = {
        "python": [sys.executable, "-m", "skfd.proof.agent_handoff"],
        "native": [sys.executable, str(worker), str(extension)],
    }
    task = root / "task.json"
    targets = {}
    for target, cases, requests in archived_requests(seed, task):
        pairs = []
        for i in range(ROUNDS):
            pair = {}
            for mode in commands if i % 2 == 0 else reversed(commands):
                command = commands[mode] + ["check-stream", str(task), target, "--reuse-suffix"]
                pair[mode], replies = batch(command, requests)
                validate(target, cases, replies)
            pairs.append(pair)
        targets[target] = {"status": [case["status"] for case in cases], "round_trip_ns": pairs}

    # The archived responses bind the original relative-path manifest.
    # Use that manifest and the pinned seed/policies in a fresh directory.
    release = root / "release"
    release.mkdir()
    (release / "task.json").write_bytes((ARCHIVE / "task.json").read_bytes())
    for name, source in [
        ("seed.mm", seed),
        ("axioms.policy", seed.parent / "axioms.policy"),
        ("exports.policy", seed.parent / "exports.policy"),
    ]:
        (release / name).write_bytes(source.read_bytes())
    expected = json.loads((ARCHIVE / "verification.json").read_bytes())
    receipts = {}
    for mode, cmd in commands.items():
        out = root / mode
        subprocess.run(
            cmd
            + [
                "integrate",
                str(release / "task.json"),
                *map(str, sorted((ARCHIVE / "responses").glob("*.json"))),
                "--knife",
                str(knife),
                "--out",
                str(out),
            ],
            check=True,
        )
        record = json.loads((out / "verification.json").read_bytes())
        for field in ("artifact_sha256", "cold_rebuild_sha256", "audit", "committed_edits_sha256"):
            if record[field] != expected[field]:
                raise ValueError(f"{mode}: changed {field}")
        if digest((out / "artifact.mm").read_bytes()) != expected["artifact_sha256"]:
            raise ValueError("unexpected release bytes")
        if {k: v["returncode"] for k, v in record["verifiers"].items()} != {
            "mmverify": 0,
            "knife": 0,
        }:
            raise ValueError("incomplete verifier evidence")
        receipts[mode] = record
    return {
        "python": sys.version,
        "platform": platform.platform(),
        "allowed_cpus": sorted(os.sched_getaffinity(0)),
        "extension_sha256": digest(extension.read_bytes()),
        "seed_sha256": digest(seed.read_bytes()),
        "archive_sha256": digest((ARCHIVE / "distinct-stream.json").read_bytes()),
        "targets": targets,
        "releases": receipts,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("seed", "worker", "extension", "knife"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as directory:
        print(
            json.dumps(
                run(args.seed, args.worker, args.extension, args.knife, Path(directory)), indent=2
            )
        )
