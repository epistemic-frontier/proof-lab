"""Attribute live Python allocations in the Task 06 worker to ProofScaffold source sites."""

import argparse
import gc
import io
import json
import linecache
import sys
import tracemalloc
from collections.abc import Iterator
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

from skfd.proof import agent_handoff

from distinct_stream import ARCHIVE, digest, encode
from parallel_stream import archived_requests, validate


def profile(
    task: Path, target: str, cases: list[dict[str, Any]], requests: list[bytes], capacity: int
) -> dict[str, object]:
    root = Path(agent_handoff.__file__).resolve().parents[1]
    handoff = agent_handoff.Handoff.load(task)
    stream = io.StringIO()
    filters = [tracemalloc.Filter(True, str(root / "*"))]
    snapshots = {}

    def sample(phase: str) -> None:
        gc.collect()
        snapshots[phase] = tracemalloc.take_snapshot().filter_traces(filters)

    def reply() -> dict[str, Any]:
        msg = json.loads(stream.getvalue())
        stream.seek(0)
        stream.truncate()
        if not isinstance(msg, dict) or msg.get("target") != target:
            raise ValueError("unexpected worker feedback")
        return msg

    def command(action: str, token: str) -> bytes:
        return (
            encode({"schema": "skfd.stream-control.v1", "action": action, "token": token}) + b"\n"
        )

    def inputs() -> Iterator[bytes]:
        # check_stream first reads stdin after warming its parent and binding the packet.
        tracemalloc.start()
        sample("ready")
        tokens = []
        for case, request in zip(cases, requests):
            yield request
            msg = reply()
            token = msg.pop("token", None)
            if msg != {
                "status": "step_limit",
                "target": target,
                "checked_steps": 63,
                "next_offset": case["prefix"]["reused"] + 63,
            }:
                raise ValueError("incorrect suspension")
            if capacity:
                if not isinstance(token, str) or token in tokens:
                    raise ValueError("missing or duplicate continuation")
                tokens.append(token)
            elif token is not None:
                raise ValueError("unexpected retention")
        sample("after_24")
        if not capacity:
            return
        for token in tokens:
            yield command("cancel", token)
            if reply()["status"] != "cancelled":
                raise ValueError("cancel failed")
        sample("after_cancel")
        tokens.clear()
        for request in requests:
            yield request
            tokens.append(reply()["token"])
        sample("after_refill")
        completed = {}
        for i in reversed(range(len(tokens))):
            yield command("resume", tokens[i])
            msg = reply()
            msg["checked_steps"] += 63
            msg["reused_steps"] -= 63
            completed[i] = encode(msg)
        validate(target, cases, completed)
        sample("after_completion")

    try:
        with patch.object(sys, "stdin", SimpleNamespace(buffer=inputs())), redirect_stdout(stream):
            handoff.check_stream(
                target,
                reuse_suffix=True,
                max_checked_steps=63,
                max_suspended=capacity,
                resume_steps=2048 if capacity else None,
            )
    finally:
        tracemalloc.stop()
    phases: dict[str, object] = {}
    for name, snapshot in snapshots.items():
        sites = []
        total = 0
        for diff in snapshot.compare_to(snapshots["ready"], "lineno"):
            if not diff.size_diff:
                continue
            total += diff.size_diff
            frame = diff.traceback[0]
            sites.append(
                {
                    "file": str(Path(frame.filename).relative_to(root)),
                    "line": frame.lineno,
                    "source": linecache.getline(frame.filename, frame.lineno).strip(),
                    "net_bytes": diff.size_diff,
                    "net_blocks": diff.count_diff,
                }
            )
        phases[name] = {"net_bytes": total, "sites": sites}
    return phases


def replay(seed: Path, task: Path) -> dict[str, object]:
    targets = {}
    for target, cases, requests in archived_requests(seed, task):
        targets[target] = {
            str(cap): profile(task, target, cases, requests, cap) for cap in (0, len(cases))
        }
    return {
        "seed_sha256": digest(seed.read_bytes()),
        "archive_sha256": digest((ARCHIVE / "distinct-stream.json").read_bytes()),
        "python": sys.version,
        "targets": targets,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("seed", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as directory:
        print(json.dumps(replay(args.seed, Path(directory) / "task.json"), indent=2))
