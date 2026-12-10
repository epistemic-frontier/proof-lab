"""Measure Task 06 worker PSS while filling, cancelling and reusing suspended slots."""

import argparse
import json
import os
import platform
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from continuation_latency import worker
from distinct_stream import ARCHIVE, digest, encode
from parallel_stream import ROUNDS, archived_requests, exchange, pss_kib, validate


def control(proc: subprocess.Popen[bytes], action: str, token: str) -> dict[str, Any]:
    line = encode({"schema": "skfd.stream-control.v1", "action": action, "token": token})
    result = json.loads(exchange(proc, line + b"\n"))
    if not isinstance(result, dict):
        raise ValueError("expected a worker response object")
    return result


def trial(
    task: Path, target: str, cases: list[dict[str, Any]], requests: list[bytes], retain: bool
) -> dict[str, object]:
    capacity = len(cases) if retain else 0
    opts = ["--max-suspended", str(capacity), "--max-checked-steps", "63"]
    if retain:
        opts.extend(["--resume-steps", "2048"])
    with worker(task, target, *opts) as proc:
        samples = {"ready": pss_kib(proc)}
        tokens: list[str] = []
        used: set[str] = set()

        def suspend(i: int, expect_token: bool) -> None:
            feedback = json.loads(exchange(proc, requests[i]))
            token = feedback.pop("token", None)
            if feedback != {
                "target": target,
                "status": "step_limit",
                "checked_steps": 63,
                "next_offset": cases[i]["prefix"]["reused"] + 63,
            }:
                raise ValueError("unexpected first slice")
            if expect_token:
                if not isinstance(token, str) or not token or token in used:
                    raise ValueError("expected a fresh continuation")
                used.add(token)
                tokens.append(token)
            elif token is not None:
                raise ValueError("worker exceeded its slot capacity")

        for i in range(len(requests)):
            suspend(i, retain)
            if i + 1 in (1, 4, 8, 16, len(requests)):
                samples[f"after_{i + 1}"] = pss_kib(proc)
        suspend(0, False)
        samples["after_overflow"] = pss_kib(proc)
        if retain:
            for token in tokens:
                if control(proc, "cancel", token) != {"target": target, "status": "cancelled"}:
                    raise ValueError("failed to cancel retained candidate")
            samples["after_cancel"] = pss_kib(proc)
            for token in tokens:
                if control(proc, "resume", token)["status"] != "invalid_response":
                    raise ValueError("cancelled token still active")
            tokens.clear()
            for i in range(len(requests)):
                suspend(i, True)
            samples["after_refill"] = pss_kib(proc)
            replies = {}
            for i in reversed(range(len(tokens))):
                msg = control(proc, "resume", tokens[i])
                msg["checked_steps"] += 63
                msg["reused_steps"] -= 63
                replies[i] = encode(msg)
            validate(target, cases, replies)
            samples["after_completion"] = pss_kib(proc)
        return {"capacity": capacity, "worker_pss_kib": samples}


def replay(seed: Path, task: Path) -> dict[str, object]:
    results = {}
    for target, cases, requests in archived_requests(seed, task):
        results[target] = [
            [trial(task, target, cases, requests, retain) for retain in order]
            for order in [(False, True), (True, False)] * (ROUNDS // 2)
        ]
    return {
        "seed_sha256": digest(seed.read_bytes()),
        "archive_sha256": digest((ARCHIVE / "distinct-stream.json").read_bytes()),
        "platform": platform.platform(),
        "python": platform.python_version(),
        "allowed_cpus": sorted(os.sched_getaffinity(0)),
        "targets": results,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("seed", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as directory:
        print(json.dumps(replay(args.seed, Path(directory) / "task.json"), indent=2))
