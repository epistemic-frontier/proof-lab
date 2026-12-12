"""Record cumulative author submissions and compare checkpoint placements on their exact bytes."""

from __future__ import annotations

import argparse
import importlib
import json
import sys
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from inline_replay import integrate, prepare
from placement import MODES, measure
from distinct_stream import digest, encode
from revision_replay import Edit, replay_options, verdict
from skfd.proof.agent_handoff import Handoff
from skfd.proof.session import ProofSession
from skfd.proof.workspace import ProofWorkspace

TARGET = "minimp-syllsimp"
REMOVE = {"mp2", "mp2b"}


def binding(session: ProofSession) -> dict[str, object]:
    return {
        "schema": "proof-lab.author-revisions.v1",
        "target": session.environment.target,
        "seed_sha256": session.environment.digest,
        "proof_hash": session.proof_hash,
        "environment_hash": session.environment_hash,
        "anchors": asdict(session.anchors),
    }


def edit_from(value: object, length: int) -> Edit:
    if not isinstance(value, list) or len(value) != 3:
        raise ValueError("expected [start, stop, labels]")
    start, stop, labels = value
    if type(start) is not int or type(stop) is not int or not 0 <= start <= stop <= length:
        raise ValueError("edit outside the current revision")
    if not isinstance(labels, list) or not all(isinstance(x, str) and x for x in labels):
        raise ValueError("expected RPN labels")
    return start, stop, tuple(labels)


def record(session: ProofSession, path: Path) -> None:
    """Keep the actual submitted splice, even when the checker rejects the candidate."""
    attempt = session.start_attempt(reuse_suffix=True)
    length = len(session.proof_tokens)
    with path.open("xb") as out:
        out.write(encode(binding(session)) + b"\n")
        out.flush()
        for revision, line in enumerate(sys.stdin.buffer):
            edit = edit_from(json.loads(line), length)
            start, stop, labels = edit
            parent = attempt.proof_hash
            attempt.replace_steps(*edit, revision=revision)
            response = verdict(attempt.check())
            row = {
                "parent_hash": parent,
                "edit": edit,
                "child_hash": attempt.proof_hash,
                "feedback": response,
            }
            out.write(encode(row) + b"\n")
            out.flush()
            print(json.dumps(response), flush=True)
            length += len(labels) - (stop - start)
    attempt.rollback()


def cold_reference(
    path: Path, session: ProofSession
) -> tuple[list[Edit], list[dict[str, object]], tuple[str, ...]]:
    proof = session.proof_tokens
    parent = session.proof_hash
    edits = []
    expected = []
    with path.open("rb") as file:
        if json.loads(file.readline()) != binding(session):
            raise ValueError("trace does not bind to this seed and target")
        for revision, line in enumerate(file, 1):
            row = json.loads(line)
            edit = edit_from(row["edit"], len(proof))
            start, stop, labels = edit
            proof = proof[:start] + labels + proof[stop:]
            attempt = session.start_attempt(reuse_prefix=False)
            attempt.replace_steps(0, len(session.proof_tokens), proof, revision=0)
            feedback = json.loads(encode(verdict(attempt.check()) | {"revision": revision}))
            if (
                row["parent_hash"] != parent
                or row["child_hash"] != attempt.proof_hash
                or row["feedback"] != feedback
            ):
                raise ValueError(f"revision {revision} differs from its cold reconstruction")
            parent = attempt.proof_hash
            attempt.rollback()
            edits.append(edit)
            expected.append(feedback)
    if not edits or expected[-1]["status"] != "accepted_locally":
        raise ValueError("trace has no accepted final revision")
    if set(proof) != set(session.proof_tokens) - REMOVE:
        raise ValueError("final proof did not remove exactly the two designated rule labels")
    return edits, expected, proof


def replay(args: argparse.Namespace, task: Path, root: Path) -> dict[str, Any]:
    sys.path.insert(0, str(args.adapter.resolve().parent))
    adapter = importlib.import_module("shared_worker")
    if Path(adapter.__file__ or "").resolve() != args.adapter.resolve():
        raise ValueError("unexpected shared worker adapter")
    base = Handoff.load(task)
    seed_record = root / "seed-verification.json"
    if base.verify(args.knife, seed_record, final=True) != args.seed.read_bytes():
        raise ValueError("unexpected verified seed")
    session = base.workspace.session(TARGET)
    edits, expected, proof = cold_reference(args.trace, session)
    work = {}
    traces = {}
    receipts = {}
    with adapter.checkpoint_image(session) as image:
        for arm, mode in MODES.items():
            handoff = Handoff.load(task)
            s = handoff.workspace.session(TARGET)
            trace: list[list[int | None]] = []
            with adapter.shared_replay(args.extension, {TARGET: image}, **replay_options(mode)):
                work[arm] = integrate(s, edits, expected, proof, None if arm == "off" else trace)
            traces[arm] = trace
            record_path = root / f"{arm}-verification.json"
            artifact = handoff.verify(args.knife, record_path, final=True)
            receipt = json.loads(record_path.read_bytes())
            sha = digest(artifact)
            if sha != receipt["artifact_sha256"] or sha != receipt["cold_rebuild_sha256"]:
                raise ValueError(f"{arm}: final artifact digest mismatch")
            reopened = ProofWorkspace(artifact, verified_sha256=sha, helpers={TARGET: set()})
            if reopened.session(TARGET).proof_tokens != proof:
                raise ValueError(f"{arm}: emitted proof differs from the last submission")
            receipts[arm] = receipt
            if receipts[arm] != receipts["off"]:
                raise ValueError("checkpoint placements produced different release evidence")
        rounds = measure(args, task, TARGET, image, edits, expected, s.proof_hash, work)
    return {
        "schema": "proof-lab.author-replay.v1",
        "trace_sha256": digest(args.trace.read_bytes()),
        "image_sha256": image[1],
        "adapter_sha256": digest(args.adapter.read_bytes()),
        "extension_sha256": digest(args.extension.read_bytes()),
        "reverse": args.reverse,
        "seed_verification": json.loads(seed_record.read_bytes()),
        "checked_reused": work,
        "checkpoint_position_words_restores": traces,
        "verification": receipts,
        "rounds": rounds,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for action in ("record", "replay"):
        cmd = sub.add_parser(action)
        cmd.add_argument("seed", type=Path)
        cmd.add_argument("trace", type=Path)
        if action == "replay":
            for field in ("adapter", "extension", "knife"):
                cmd.add_argument(field, type=Path)
            cmd.add_argument("--reverse", action="store_true")
    args = parser.parse_args()
    with TemporaryDirectory() as directory:
        root = Path(directory)
        task, _ = prepare(args, root)
        if args.action == "record":
            record(Handoff.load(task).workspace.session(TARGET), args.trace)
        else:
            print(json.dumps(replay(args, task, root), indent=2))
