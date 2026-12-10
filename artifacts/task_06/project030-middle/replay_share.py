"""Measure the RPN batch boundary inside Task 06 worker round trips."""

import argparse
import json
import os
import platform
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from typing import Any
from unittest.mock import patch

from continuation_latency import ROUNDS
from distinct_stream import ARCHIVE, digest, measure
from parallel_stream import archived_requests, exchange, validate
from skfd.proof.agent_handoff import main as worker_main
from skfd.proof.session import Attempt, LocalResult


def instrument(task: Path, target: str, output: Path) -> None:
    durations = []
    original = Attempt._check_rpn

    def timed(attempt: Attempt, budget: int | None) -> LocalResult:
        start = perf_counter_ns()
        result = original(attempt, budget)
        durations.append(perf_counter_ns() - start)
        return result

    with patch.object(Attempt, "_check_rpn", timed):
        worker_main(["check-stream", str(task), target, "--reuse-suffix"])
    output.write_text(json.dumps(durations))


def trace(
    task: Path, target: str, cases: list[dict[str, Any]], requests: list[bytes], output: Path
) -> dict[str, object]:
    command = [sys.executable, __file__, "worker", str(task), target, str(output)]
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        try:
            if json.loads(exchange(proc, b"{}\n"))["status"] != "invalid_response":
                raise ValueError("worker warmup failed")
            elapsed, replies = [], {}
            for index, request in enumerate(requests):
                start = perf_counter_ns()
                replies[index] = exchange(proc, request)
                elapsed.append(perf_counter_ns() - start)
            assert proc.stdin
            proc.stdin.close()
            if proc.wait(timeout=30):
                raise ValueError("instrumented worker failed")
        finally:
            if proc.poll() is None:
                proc.kill()
    validate(target, cases, replies)
    # The first RPN call seeds the parent before the warmup reply.
    durations = json.loads(output.read_text())
    if len(durations) != len(cases) + 1 or any(
        not 0 < inner <= outer for inner, outer in zip(durations[1:], elapsed, strict=True)
    ):
        raise ValueError("unexpected RPN timing boundaries")
    return {"round_trip_ns": elapsed, "rpn_ns": durations[1:]}


def replay(seed: Path, directory: Path) -> dict[str, object]:
    targets = {}
    task = directory / "task.json"
    for target, cases, requests in archived_requests(seed, task):
        rounds = []
        for i in range(ROUNDS):
            pair = {}
            for arm in ("control", "timed") if i % 2 == 0 else ("timed", "control"):
                if arm == "timed":
                    pair[arm] = trace(task, target, cases, requests, directory / "timings.json")
                else:
                    _, rows = measure(task, target, requests, "suffix")
                    validate(target, cases, {j: raw for j, (_, raw) in enumerate(rows)})
                    pair[arm] = {"round_trip_ns": [round(ms * 1e6) for ms, _ in rows]}
            rounds.append(pair)
        targets[target] = {"status": [case["status"] for case in cases], "rounds": rounds}
    return {
        "seed_sha256": digest(seed.read_bytes()),
        "archive_sha256": digest((ARCHIVE / "distinct-stream.json").read_bytes()),
        "python": sys.version,
        "platform": platform.platform(),
        "allowed_cpus": sorted(os.sched_getaffinity(0)),
        "targets": targets,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("replay").add_argument("seed", type=Path)
    worker = commands.add_parser("worker")
    worker.add_argument("task", type=Path)
    worker.add_argument("target")
    worker.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "worker":
        instrument(args.task, args.target, args.output)
    else:
        with TemporaryDirectory() as temp:
            print(json.dumps(replay(args.seed, Path(temp)), indent=2))
