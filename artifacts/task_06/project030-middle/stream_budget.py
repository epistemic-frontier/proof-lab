"""Check worker step ceilings and replay incomplete submissions against the archived verdicts."""

import argparse
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from distinct_stream import ARCHIVE, digest
from parallel_stream import archived_requests, validate


def submit(task: Path, target: str, requests: list[bytes], limit: int | None) -> list[bytes]:
    cmd = [
        sys.executable,
        "-m",
        "skfd.proof.agent_handoff",
        "check-stream",
        str(task),
        target,
        "--reuse-suffix",
    ]
    if limit is not None:
        cmd.extend(["--max-checked-steps", str(limit)])
    proc = subprocess.run(
        cmd, input=b"".join(requests), stdout=subprocess.PIPE, check=True, timeout=60
    )
    rows = proc.stdout.splitlines()
    if len(rows) != len(requests):
        raise ValueError("expected one reply per submission")
    return rows


def replay(seed: Path, task: Path) -> dict[str, object]:
    targets = {}
    for target, cases, requests in archived_requests(seed, task):
        trials = {}
        for limit in (63, 64, 1024):
            completed = {}
            pending = []
            offsets = {}
            for i, raw in enumerate(submit(task, target, requests, limit)):
                case = cases[i]
                if case["suffix"]["checked"] <= limit:
                    completed[i] = raw
                    continue
                stop = case["prefix"]["reused"] + limit
                if json.loads(raw) != {
                    "target": target,
                    "status": "step_limit",
                    "checked_steps": limit,
                    "next_offset": stop,
                }:
                    raise ValueError(f"unexpected budget feedback at {target}/{i}")
                pending.append(i)
                offsets[i] = stop
            accepted = sum(cases[i]["status"] == "accepted_locally" for i in completed)
            rejected = len(completed) - accepted
            retries = submit(task, target, [requests[i] for i in pending], None)
            completed.update(zip(pending, retries))
            validate(target, cases, completed)
            trials[str(limit)] = {
                "accepted": accepted,
                "rejected": rejected,
                "retried": len(pending),
                "next_offset_by_case_index": offsets,
            }
        targets[target] = trials
    return {
        "seed_sha256": digest(seed.read_bytes()),
        "archive_sha256": digest((ARCHIVE / "distinct-stream.json").read_bytes()),
        "targets": targets,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("seed", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as directory:
        print(json.dumps(replay(args.seed, Path(directory) / "task.json"), indent=2))
