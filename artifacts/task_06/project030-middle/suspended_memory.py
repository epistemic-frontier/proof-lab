"""Measure Task 06 worker PSS while filling, cancelling and reusing suspended slots."""

import argparse
import json
import os
import platform
import subprocess
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns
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


@contextmanager
def rss_window(
    proc: subprocess.Popen[bytes], windows: dict[str, dict[str, int]] | None, phase: str
) -> Iterator[None]:
    if windows is None:
        yield
        return
    proc_dir = Path(f"/proc/{proc.pid}")

    def status() -> dict[str, int]:
        fields = {}
        for line in (proc_dir / "status").read_text().splitlines():
            key, _, value = line.partition(":")
            if key in ("VmRSS", "VmHWM"):
                count, unit = value.split()
                if unit != "kB":
                    raise ValueError(f"unexpected {key} unit: {unit}")
                fields[key] = int(count)
        return fields

    # The worker is waiting for input at both boundaries. Resetting the
    # kernel high-water mark excludes startup and earlier phases.
    (proc_dir / "clear_refs").write_text("5")
    before = status()
    if before["VmHWM"] != before["VmRSS"]:
        raise ValueError("worker RSS high-water mark did not reset to current RSS")
    yield
    after = status()
    # Linux status counters are approximate. Keep the raw HWM and both
    # boundary readings: the reported HWM can be below the opening VmRSS.
    windows[phase] = {
        "start": before["VmRSS"],
        "kernel_hwm": after["VmHWM"],
        "end": after["VmRSS"],
        "observed_peak": max(before["VmRSS"], after["VmHWM"], after["VmRSS"]),
    }


def trial(
    task: Path,
    target: str,
    cases: list[dict[str, Any]],
    requests: list[bytes],
    retain: bool,
    *,
    compact: bool = False,
    measure_peaks: bool = False,
) -> dict[str, object]:
    capacity = len(cases) if retain else 0
    opts = ["--max-suspended", str(capacity), "--max-checked-steps", "63"]
    if retain:
        opts.extend(["--resume-steps", "2048"])
    if compact:
        opts.append("--compact-suspended")
    with worker(task, target, *opts) as proc:
        resume_ms = []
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

        windows: dict[str, dict[str, int]] | None = {} if measure_peaks else None
        with rss_window(proc, windows, "edit_and_suspend"):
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
            with rss_window(proc, windows, "resume_to_completion"):
                for i in reversed(range(len(tokens))):
                    begin = perf_counter_ns()
                    msg = control(proc, "resume", tokens[i])
                    resume_ms.append((perf_counter_ns() - begin) / 1e6)
                    msg["checked_steps"] += 63
                    msg["reused_steps"] -= 63
                    replies[i] = encode(msg)
            validate(target, cases, replies)
            samples["after_completion"] = pss_kib(proc)
        return {
            **({"phase_rss_kib": windows} if windows is not None else {}),
            "capacity": capacity,
            "worker_pss_kib": samples,
            "compact": compact,
            "resume_ms_reverse_order": resume_ms,
        }


def replay(
    seed: Path, task: Path, compare_compact: bool = False, measure_peaks: bool = False
) -> dict[str, object]:
    results = {}
    for target, cases, requests in archived_requests(seed, task):
        results[target] = [
            [
                trial(
                    task,
                    target,
                    cases,
                    requests,
                    compare_compact or arm,
                    compact=compare_compact and arm,
                    measure_peaks=measure_peaks,
                )
                for arm in order
            ]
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
    parser.add_argument(
        "--compare-compact",
        action="store_true",
        help="retain 24 candidates in both arms and compare tuple versus splice storage",
    )
    parser.add_argument(
        "--phase-peaks",
        action="store_true",
        help="reset and read Linux worker RSS high-water marks for edit and resume",
    )
    args = parser.parse_args()
    if args.phase_peaks and not args.compare_compact:
        parser.error("--phase-peaks requires --compare-compact")
    with TemporaryDirectory() as directory:
        print(
            json.dumps(
                replay(
                    args.seed, Path(directory) / "task.json", args.compare_compact, args.phase_peaks
                ),
                indent=2,
            )
        )
