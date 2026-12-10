"""Resume Task 06 worker candidates in bounded slices against the audited corpus."""

import argparse
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from distinct_stream import ARCHIVE, digest, encode
from parallel_stream import archived_requests, exchange, validate


def replay(seed: Path, task: Path) -> dict[str, object]:
    results = {}
    for target, cases, requests in archived_requests(seed, task):
        trials = {}
        for budget in (63, 64, 1024):
            cmd = [
                sys.executable,
                "-m",
                "skfd.proof.agent_handoff",
                "check-stream",
                str(task),
                target,
                "--reuse-suffix",
                "--max-suspended",
                "1",
                "--max-checked-steps",
                str(budget),
            ]
            slices = []
            avoided = 0
            checked_total = 0
            replies = {}
            with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
                try:
                    for i, (case, request) in enumerate(zip(cases, requests)):
                        checked = 0
                        expected = case["suffix"]["checked"]
                        raw = exchange(proc, request)
                        while (msg := json.loads(raw))["status"] == "step_limit":
                            checked += budget
                            if (
                                msg["checked_steps"] != budget
                                or checked >= expected
                                or msg["next_offset"] != case["prefix"]["reused"] + checked
                            ):
                                raise ValueError(f"unexpected suspension at {target}/{i}")
                            raw = exchange(
                                proc,
                                encode(
                                    {
                                        "schema": "skfd.stream-control.v1",
                                        "action": "resume",
                                        "token": msg["token"],
                                    }
                                )
                                + b"\n",
                            )
                        total = checked + msg["checked_steps"]
                        if total != expected or not 0 < msg["checked_steps"] <= budget:
                            raise ValueError("unexpected executed work")
                        slices.append(1 + checked // budget)
                        # Normalize per-slice counters to a single check before comparison.
                        msg["reused_steps"] -= checked
                        msg["checked_steps"] = total
                        replies[i] = encode(msg)
                        checked_total += total
                        if slices[-1] > 1:
                            avoided += budget
                    validate(target, cases, replies)
                    assert proc.stdin
                    proc.stdin.close()
                    if proc.wait(timeout=15):
                        raise ValueError("worker failed")
                finally:
                    if proc.poll() is None:
                        proc.kill()
            trials[str(budget)] = {
                "slices_per_case": slices,
                "executed_steps": checked_total,
                "steps_saved_vs_one_capped_check_then_uncapped_retry": avoided,
            }
        results[target] = trials
    return {
        "seed_sha256": digest(seed.read_bytes()),
        "archive_sha256": digest((ARCHIVE / "distinct-stream.json").read_bytes()),
        "targets": results,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("seed", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as directory:
        print(json.dumps(replay(args.seed, Path(directory) / "task.json"), indent=2))
