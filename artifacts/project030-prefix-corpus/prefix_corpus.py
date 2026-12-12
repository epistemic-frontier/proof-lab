"""Validate saved-prefix comparison on recorded Task 04 edits and the upstream elpred fix."""

from __future__ import annotations

import argparse
import importlib
import json
import os
import platform
import subprocess
import sys
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from types import MappingProxyType, ModuleType
from typing import Any

from skfd.proof.agent_handoff import Handoff
from skfd.proof.integration import rebuild_committed
from skfd.proof.session import ProofSession
from skfd.proof.slice import Contract, TheoremSlice
from skfd.verifier import mmverify

ARTIFACTS = Path(__file__).resolve().parents[1]
AUTHORS = ARTIFACTS / "task_04/project030-inline-replay"
sys.path[:0] = [str(AUTHORS), str(ARTIFACTS / "project030-wzel")]
from author_trace import MERCO, SYL, TARGET, cold_reference, prepare_target  # noqa: E402
from wzel_replay import Proof, dual, emit, extract_at, measure, sha, trial, verdict  # noqa: E402

Edit = tuple[int, int, Proof]
ELPRED = "elpred"
PARENT = (
    "8183e72a970ddf9317be49122d86c45ff80b2b5d",
    "2c3b6a680ebd4c1f966e4ee84453fe4b93b7a02697c6e33485acc5d8e80f5a65",
)
FIX = (
    "24d12333dbe5a48c8c60a63d63e2ba007ee4d642",
    "1d951bcbff437106ddee2acfbfc0bae0f211bd5c054397dea87641bf16448377",
)


def cold_verdict(env: TheoremSlice, proof: Proof) -> dict[str, Any]:
    attempt = ProofSession(env).start_attempt(reuse_prefix=False)
    attempt.replace_steps(0, len(env.proof), proof, revision=0)
    result = verdict(attempt.check())
    attempt.rollback()
    return result


def recorded(
    args: argparse.Namespace, adapter: ModuleType, target: str, trace: str, archive: str, root: Path
) -> dict[str, Any]:
    task = prepare_target(argparse.Namespace(seed=args.seed, target=target), root)
    handoff = Handoff.load(task)
    seed = args.seed.read_bytes()
    seed_path = root / "seed.json"
    if handoff.verify(args.knife, seed_path, final=True) != seed:
        raise ValueError("verified seed differs")
    session = handoff.workspace.session(target)
    env = session.environment
    pinned = json.loads((AUTHORS / archive).read_bytes())
    trace_path = AUTHORS / trace
    if sha(trace_path.read_bytes()) != pinned["trace_sha256"]:
        raise ValueError("trace digest differs from its published receipt")
    # Check every archived parent and child hash, diagnostic, and final authoring goal.
    edits, feedback, fixed = cold_reference(trace_path, session)
    proof = session.proof_tokens
    resubmitted: list[Edit] = []
    references = []
    artifacts = []
    for revision, ((start, stop, labels), expected) in enumerate(
        zip(edits, feedback, strict=True), 1
    ):
        length = len(proof)
        proof = proof[:start] + labels + proof[stop:]
        resubmitted.append((0, length, proof))
        ref = cold_verdict(env, proof)
        if json.loads(json.dumps(ref | {"revision": revision})) != expected:
            raise ValueError("standalone diagnostic differs from the recorded workspace")
        references.append(ref)
        candidate = rebuild_committed(seed, env.digest, {target: proof})
        artifacts.append(
            dual(
                root / "candidate.mm",
                candidate,
                args.knife,
                target if ref["status"] == "rejected" else None,
            )
        )

    cases = {
        "recorded": measure(
            env, fixed, edits, references, adapter, args.extension, args.reverse, "invalidation"
        )
    }
    if edits != resubmitted:
        cases["full_submission"] = measure(
            env,
            fixed,
            resubmitted,
            references,
            adapter,
            args.extension,
            args.reverse,
            "invalidation",
        )

    # Commit the recorded edits through the real workspace and rebuild its final closure.
    with adapter.checkpoint_image(session) as image:
        rows, _, _ = trial(
            session,
            fixed,
            edits,
            references,
            adapter,
            args.extension,
            image,
            "three_quarters_exact",
            True,
        )
    if rows != cases["recorded"]["work"]["three_quarters_exact"]:
        raise ValueError("workspace replay work differs from the timed session")
    release_path = root / "release.json"
    artifact = handoff.verify(args.knife, release_path, final=True)
    release = json.loads(release_path.read_bytes())
    published = pinned["verification"]["off"]
    for field in (
        "base_sha256",
        "artifact_sha256",
        "cold_rebuild_sha256",
        "committed_edits_sha256",
        "audit",
    ):
        if release[field] != published[field]:
            raise ValueError(f"{target}: changed release field {field}")
    if sha(artifact) != artifacts[-1]["sha256"] or sha(artifact) != release["artifact_sha256"]:
        raise ValueError("last measured revision differs from the release")
    return {
        "trace": trace,
        "trace_sha256": pinned["trace_sha256"],
        "cases": cases,
        "seed_receipt": json.loads(seed_path.read_bytes()),
        "candidate_receipts": artifacts,
        "release_receipt": release,
    }


def historical(args: argparse.Namespace, adapter: ModuleType, root: Path) -> dict[str, Any]:
    parent = (
        subprocess.check_output(["git", "-C", args.repo, "rev-parse", FIX[0] + "^"])
        .decode()
        .strip()
    )
    if parent != PARENT[0]:
        raise ValueError("expected adjacent commits")
    failed_db, failed, before = extract_at(
        args.repo,
        args.metamath,
        root / "before",
        ELPRED,
        *PARENT,
        "The result of the proof (step 109) does not match the statement being proved.",
    )
    fixed_db, fixed, after = extract_at(
        args.repo, args.metamath, root / "after", ELPRED, *FIX, None
    )
    fixed_normal = emit(fixed_db, fixed, target=ELPRED)
    if emit(failed_db, fixed, target=ELPRED) != fixed_normal or len(failed) != len(fixed):
        raise ValueError("the two extracted closures differ outside the target proof")
    receipts = {
        "upstream_failure": dual(root / "parent.mm", failed_db, args.knife, ELPRED),
        "upstream_repair": dual(root / "repair.mm", fixed_db, args.knife),
        "normal_repair": dual(root / "normal.mm", fixed_normal, args.knife),
    }
    known = TheoremSlice.from_verified(
        fixed_normal, ELPRED, verified_sha256=receipts["normal_repair"]["sha256"]
    )
    mandatory = Contract.from_active(
        tuple(known.hypotheses.values()), known.conclusion, known.variables, known.disjoint
    )
    short = tuple(h.label for h in mandatory.hypotheses) + (ELPRED + ".replay-seed",)
    seed = emit(fixed_db, short, fixed, target=ELPRED)
    receipts["short_seed"] = dual(root / "seed.mm", seed, args.knife)
    env = TheoremSlice.from_verified(seed, ELPRED, verified_sha256=receipts["short_seed"]["sha256"])
    if env.anchors != known.anchors:
        raise ValueError("short seed changed the target contract")
    env = replace(env, imports=MappingProxyType(dict(known.imports) | dict(env.imports)))
    refs = [cold_verdict(env, p) for p in (failed, fixed)]
    if (
        refs[0]["status"] != "rejected"
        or refs[0]["diagnostic"]["code"] != "conclusion_mismatch"
        or refs[1]["status"] != "accepted_locally"
    ):
        raise ValueError("unexpected historical verdicts")
    for name, proof in (("failure", failed), ("repair", fixed)):
        receipts[f"short_{name}"] = dual(
            root / f"short-{name}.mm",
            emit(fixed_db, proof, fixed, target=ELPRED),
            args.knife,
            ELPRED if name == "failure" else None,
        )
    changes = [i for i, (a, b) in enumerate(zip(failed, fixed, strict=True)) if a != b]
    start, stop = changes[0], changes[-1] + 1
    cases = {}
    for name, edit in (
        ("minimal_span", (start, stop, fixed[start:stop])),
        ("full_submission", (0, len(failed), fixed)),
    ):
        cases[name] = measure(
            env,
            fixed,
            [(0, len(short), failed), edit],
            refs,
            adapter,
            args.extension,
            args.reverse,
            "invalidation",
        )
    return {
        "sources": [before, after],
        "changed_offsets": changes,
        "receipts": receipts,
        "cases": cases,
    }


def main(args: argparse.Namespace, root: Path) -> dict[str, Any]:
    sys.path.insert(0, str(args.adapter.parent))
    adapter = importlib.import_module("shared_worker")
    if Path(adapter.__file__ or "").resolve() != args.adapter:
        raise ValueError("unexpected adapter")
    targets = {}
    for name, trace, archive in (
        (TARGET, "author-minimp.jsonl", "author-first.json"),
        (MERCO, "merco-author.jsonl", "merco-first.json"),
        (SYL, "syl5com-repair.jsonl", "syl5com-first.json"),
    ):
        directory = root / name
        directory.mkdir()
        targets[name] = recorded(args, adapter, name, trace, archive, directory)
    directory = root / ELPRED
    directory.mkdir()
    targets[ELPRED] = historical(args, adapter, directory)
    return {
        "schema": "proof-lab.prefix-corpus.v1",
        "targets": targets,
        "machine": {
            "python": sys.version,
            "platform": platform.platform(),
            "affinity": sorted(os.sched_getaffinity(0)),
        },
        "tools_sha256": {
            k: sha(p.read_bytes())
            for k, p in (
                ("metamath", args.metamath),
                ("knife", args.knife),
                ("mmverify", Path(mmverify.__file__)),
                ("adapter", args.adapter),
                ("extension", args.extension),
            )
        },
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for field in ("seed", "repo", "metamath", "knife", "adapter", "extension"):
        cli.add_argument(field, type=lambda value: Path(value).resolve())
    cli.add_argument("--reverse", action="store_true", help="reverse timing block order")
    with TemporaryDirectory() as temp:
        print(json.dumps(main(cli.parse_args(), Path(temp)), indent=2, sort_keys=True))
