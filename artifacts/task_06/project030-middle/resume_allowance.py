"""Compare separate submission and continuation step allowances on warm worker streams."""

import argparse
import json
import os
import platform
from contextlib import ExitStack
from itertools import permutations
from pathlib import Path
from tempfile import TemporaryDirectory

from continuation_latency import batch, worker
from distinct_stream import ARCHIVE, digest
from parallel_stream import archived_requests

MODES = {"64/64": (64, 64), "64/1024": (64, 1024), "1024/1024": (1024, 1024)}


def replay(seed: Path, task: Path) -> dict[str, object]:
    targets = {}
    for target, cases, requests in archived_requests(seed, task):
        rounds = []
        with ExitStack() as stack:
            streams = {}
            for name, (first, followup) in MODES.items():
                streams[name] = stack.enter_context(
                    worker(
                        task,
                        target,
                        "--max-checked-steps",
                        str(first),
                        "--max-suspended",
                        "1",
                        "--resume-steps",
                        str(followup),
                    )
                )
            for order in permutations(MODES):
                results = {}
                for name in order:
                    first, followup = MODES[name]
                    results[name] = batch(
                        target, cases, requests, first, streams[name], None, resume_steps=followup
                    )
                rounds.append({"order": order, "results": results})
        targets[target] = rounds
    return {
        "archive_sha256": digest((ARCHIVE / "distinct-stream.json").read_bytes()),
        "seed_sha256": digest(seed.read_bytes()),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "allowed_cpus": sorted(os.sched_getaffinity(0)),
        "targets": targets,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("seed", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as directory:
        print(json.dumps(replay(args.seed, Path(directory) / "task.json"), indent=2))
