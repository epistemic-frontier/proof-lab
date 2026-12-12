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
from skfd.proof.integration import rebuild_committed
from skfd.proof.session import ProofSession
from skfd.proof.workspace import ProofWorkspace
from skfd.verifier.aggregate import run_all

TARGET = "minimp-syllsimp"
REMOVE = {"mp2", "mp2b"}
SYL = "syl5com"
MERCO = "mercolem6"
MERCO_RULES = {"wi", "ax-1", "ax-2", "ax-mp", "pm2.04", "pm2.43", "syl"}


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
    if session.environment.target == MERCO:
        allowed = MERCO_RULES | {"wph", "wps", "wch"}
        if len(proof) >= len(session.proof_tokens) or set(proof) - allowed:
            raise ValueError("expected a shorter proof using the admitted implication rules")
    elif session.environment.target == SYL:
        if proof == session.proof_tokens:
            raise ValueError("expected a new derivation of the pinned statement")
    elif set(proof) != set(session.proof_tokens) - REMOVE:
        raise ValueError("final proof did not remove exactly the two designated rule labels")
    return edits, expected, proof


def rejected_artifacts(
    seed: bytes,
    session: ProofSession,
    edits: list[Edit],
    expected: list[dict[str, object]],
    knife: Path,
    root: Path,
) -> list[dict[str, object]]:
    proof = session.proof_tokens
    target = session.environment.target
    records = []
    for (start, stop, steps), feedback in zip(edits, expected, strict=True):
        proof = proof[:start] + steps + proof[stop:]
        if feedback["status"] != "rejected":
            continue
        artifact = rebuild_committed(seed, session.environment.digest, {target: proof})
        path = root / "candidate.mm"
        path.write_bytes(artifact)
        codes = {}
        commands = {
            "mmverify": [sys.executable, "-m", "skfd.verifier.mmverify"],
            "knife": [str(knife), "--verify"],
        }
        for result in run_all(path, commands.items()):
            if not result.completed or result.returncode != 1 or target not in result.output:
                raise ValueError(f"{result.name} did not reject the named theorem")
            codes[result.name] = result.returncode
        records.append(
            {
                "revision": feedback["revision"],
                "artifact_sha256": digest(artifact),
                "verifiers": codes,
            }
        )
    return records


def replay(args: argparse.Namespace, task: Path, root: Path) -> dict[str, Any]:
    sys.path.insert(0, str(args.adapter.resolve().parent))
    adapter = importlib.import_module("shared_worker")
    if Path(adapter.__file__ or "").resolve() != args.adapter.resolve():
        raise ValueError("unexpected shared worker adapter")
    base = Handoff.load(task)
    seed_record = root / "seed-verification.json"
    if base.verify(args.knife, seed_record, final=True) != args.seed.read_bytes():
        raise ValueError("unexpected verified seed")
    session = base.workspace.session(args.target)
    edits, expected, proof = cold_reference(args.trace, session)
    rejected = rejected_artifacts(
        args.seed.read_bytes(), session, edits, expected, args.knife, root
    )
    work = {}
    traces = {}
    receipts = {}
    with adapter.checkpoint_image(session) as image:
        for arm, mode in MODES.items():
            handoff = Handoff.load(task)
            s = handoff.workspace.session(args.target)
            trace: list[list[int | None]] = []
            with adapter.shared_replay(
                args.extension, {args.target: image}, **replay_options(mode)
            ):
                work[arm] = integrate(s, edits, expected, proof, None if arm == "off" else trace)
            traces[arm] = trace
            record_path = root / f"{arm}-verification.json"
            artifact = handoff.verify(args.knife, record_path, final=True)
            receipt = json.loads(record_path.read_bytes())
            sha = digest(artifact)
            if sha != receipt["artifact_sha256"] or sha != receipt["cold_rebuild_sha256"]:
                raise ValueError(f"{arm}: final artifact digest mismatch")
            reopened = ProofWorkspace(artifact, verified_sha256=sha, helpers={args.target: set()})
            if reopened.session(args.target).proof_tokens != proof:
                raise ValueError(f"{arm}: emitted proof differs from the last submission")
            receipts[arm] = receipt
            if receipts[arm] != receipts["off"]:
                raise ValueError("checkpoint placements produced different release evidence")
        rounds = measure(args, task, args.target, image, edits, expected, s.proof_hash, work)
    return {
        "schema": "proof-lab.author-replay.v1",
        **({"rejected_artifacts": rejected} if rejected else {}),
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


def prepare_target(args: argparse.Namespace, root: Path) -> Path:
    task, _ = prepare(args, root)
    if args.target != TARGET:
        manifest = json.loads(task.read_bytes())
        if args.target == SYL:
            manifest["targets"][SYL] = ["wi", "ax-1", "ax-2", "ax-mp", "syl", "syl5", "com12"]
            with Path(manifest["expected_exports"]).open("ab") as out:
                out.write(Path(__file__).with_name("syl5com-export.policy").read_bytes())
        else:
            manifest["targets"][MERCO] = sorted(MERCO_RULES)
        task.write_bytes(encode(manifest))
    return task


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for action in ("record", "replay"):
        cmd = sub.add_parser(action)
        cmd.add_argument("seed", type=Path)
        cmd.add_argument("trace", type=Path)
        cmd.add_argument("--target", choices=(TARGET, MERCO, SYL), default=TARGET)
        if action == "replay":
            for field in ("adapter", "extension", "knife"):
                cmd.add_argument(field, type=Path)
            cmd.add_argument("--reverse", action="store_true")
    args = parser.parse_args()
    with TemporaryDirectory() as directory:
        root = Path(directory)
        task = prepare_target(args, root)
        if args.action == "record":
            record(Handoff.load(task).workspace.session(args.target), args.trace)
        else:
            print(json.dumps(replay(args, task, root), indent=2))
