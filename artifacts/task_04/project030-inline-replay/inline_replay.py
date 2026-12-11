"""Compare resident Python and mapped PyO3 replay on existing library and hats proofs."""

from __future__ import annotations

import argparse
import importlib
import json
import os
import platform
import sys
from contextlib import nullcontext
from dataclasses import asdict
from itertools import pairwise, permutations
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from typing import Any

from skfd.proof.agent_handoff import Handoff
from skfd.proof.session import ProofSession
from skfd.proof.workspace import ProofWorkspace
from skfd.verifier.axiom_audit import policy_labels

HERE = Path(__file__).resolve().parent
REPLAY = HERE.parents[1] / "task_06" / "project030-middle"
sys.path.insert(0, str(REPLAY))
from distinct_stream import digest, encode  # noqa: E402
from revision_replay import EDITED_PREFIX_WORDS, Edit, replay_options, trial, verdict  # noqa: E402

TARGETS = {"five_hat_conclusion": "con3", "mercolem6": "merco2", "minimp-syllsimp": "mp2"}
ARMS = ("python", "mapped", "mapped_repeat")


def trajectory(
    caller: ProofSession, callee: ProofSession, lemma: str
) -> tuple[list[Edit], list[str], list[int]]:
    """Substitute the actual argument subproofs for the lemma's ordered hypotheses."""
    env = caller.environment
    proof = caller.proof_tokens
    formals = [h.label for h in env.imports[lemma].hypotheses]
    body = callee.proof_tokens
    if (set(body) & callee.environment.hypotheses.keys()) - set(formals):
        raise ValueError("callee uses proof-only hypotheses")

    sites = []
    edits: list[Edit] = []
    actions: list[str] = []
    stack: list[int] = []  # Start offset of each complete RPN argument.
    for i, label in enumerate(proof):
        arity = len(env.imports[label].hypotheses) if label in env.imports else 0
        if arity > len(stack):
            raise ValueError("invalid seed arity")
        if arity:
            starts = stack[-arity:]
            del stack[-arity:]
        else:
            starts = []
        start = starts[0] if starts else i
        if label == lemma:
            sites.append(i)
            args = [proof[left:right] for left, right in pairwise([*starts, i])]
            bindings = dict(zip(formals, args, strict=True))
            expanded = tuple(token for step in body for token in bindings.get(step, (step,)))
            original = proof[start : i + 1]
            # Leave any already equal leading arguments outside the patch.
            prefix = 0
            while (
                prefix < min(len(expanded), len(original)) and expanded[prefix] == original[prefix]
            ):
                prefix += 1
            if prefix == len(expanded) or expanded[-1] == "wph":
                raise ValueError("expected a distinct final inference")
            end = start + len(expanded)
            edits.extend(
                [
                    (start + prefix, i + 1, expanded[prefix:]),
                    (end - 1, end, ("wph",)),
                    (end - 1, end, expanded[-1:]),
                    (start + prefix, end, original[prefix:]),
                ]
            )
            actions.extend(("inline", "break", "repair", "fold"))
        stack.append(start)
    if not sites or stack != [0]:
        raise ValueError("expected a complete caller with at least one lemma application")
    # Keep the last expansion in the released proof.
    return edits[:-1], actions[:-1], sites


def prepare(args: argparse.Namespace, root: Path) -> tuple[Path, ProofWorkspace]:
    source = args.seed.read_bytes()
    receipt = json.loads((REPLAY / "verification.json").read_bytes())
    if digest(source) != receipt["base_sha256"]:
        raise ValueError("unexpected seed")
    axiom_path = args.seed.parent / "axioms.policy"
    ax = axiom_path.read_bytes()
    exports = (args.seed.parent / "exports.policy").read_bytes()
    for key, policy in (("approved_axioms", ax), ("expected_exports", exports)):
        if digest(policy) != receipt["audit"][key + "_sha256"]:
            raise ValueError(f"unexpected {key} policy")
    full_exports = root / "combined.policy"
    full_exports.write_bytes(exports + b"\n" + (HERE / "library-exports.policy").read_bytes())
    basis = (HERE.parent / "project030-source-repair" / "target-axioms.policy").read_text()
    excluded = sorted(policy_labels(ax.decode()) - policy_labels(basis))
    callees = ProofWorkspace(
        source, verified_sha256=digest(source), helpers={n: set() for n in TARGETS.values()}
    )
    task = root / "task.json"
    task.write_bytes(
        encode(
            {
                "schema": "skfd.agent-task.v1",
                "base": str(args.seed.resolve()),
                "base_sha256": digest(source),
                "approved_axioms": str(axiom_path.resolve()),
                "expected_exports": str(full_exports),
                "targets": {
                    name: sorted(callees.session(lemma).environment.imports)
                    for name, lemma in TARGETS.items()
                },
                "forbidden_dependencies": {"five_hat_conclusion": excluded},
            }
        )
    )
    return task, callees


def reference(
    session: ProofSession, edits: list[Edit], actions: list[str]
) -> tuple[list[dict[str, object]], tuple[str, ...]]:
    seed = session.proof_tokens
    proof = seed
    expected = []
    for revision, ((start, stop, steps), action) in enumerate(zip(edits, actions, strict=True), 1):
        if not 0 <= start <= stop <= len(proof):
            raise ValueError("edit outside current revision")
        proof = proof[:start] + steps + proof[stop:]
        cold = session.start_attempt(reuse_prefix=False)
        cold.replace_steps(0, len(seed), proof, revision=0)
        result = cold.check()
        if result.status != ("rejected" if action == "break" else "accepted_locally"):
            raise ValueError(f"unexpected cold verdict for {action}: {result}")
        expected.append(json.loads(encode(verdict(result) | {"revision": revision})))
        cold.rollback()
    if proof == seed:
        raise ValueError("final edit has no effect")
    return expected, proof


def integrate(
    session: ProofSession,
    edits: list[Edit],
    expected: list[dict[str, object]],
    proof: tuple[str, ...],
    prefix_trace: list[list[int | None]] | None = None,
) -> list[list[int]]:
    attempt = session.start_attempt(reuse_suffix=True)
    if attempt.check().status != "accepted_locally":
        raise ValueError("warm seed rejected")
    counts = []
    for rev, (edit, ref) in enumerate(zip(edits, expected, strict=True)):
        attempt.replace_steps(*edit, revision=rev)
        result = attempt.check()
        if json.loads(encode(verdict(result))) != ref:
            raise ValueError(f"{session.environment.target} revision {rev + 1}: diagnostic differs")
        counts.append([result.checked_steps, result.reused_steps])
        if prefix_trace is not None:
            cache = attempt.edited_prefix
            if cache is not None and cache.allocated_words > EDITED_PREFIX_WORDS:
                raise ValueError("native checkpoint exceeded its buffer budget")
            prefix_trace.append(
                [cache.position, cache.allocated_words, cache.restores] if cache else [None, 0, 0]
            )
    attempt.commit(revision=len(edits))
    if session.proof_tokens != proof:
        raise ValueError("committed proof differs from reference")
    return counts


def run(args: argparse.Namespace, root: Path) -> dict[str, Any]:
    sys.path.insert(0, str(args.adapter.resolve().parent))
    adapter = importlib.import_module("shared_worker")
    if Path(adapter.__file__ or "").resolve() != args.adapter.resolve():
        raise ValueError("unexpected shared worker")
    task, callees = prepare(args, root)
    modes = (
        {"mapped": "adaptive-8", "prefix": "edited-prefix"}
        if args.edited_prefix
        else {"python": "python", "mapped": "adaptive-8"}
    )
    arms = ("mapped", "prefix", "prefix_repeat") if args.edited_prefix else ARMS
    archived = json.loads((HERE / "first.json").read_bytes()) if args.edited_prefix else None
    workspaces = {arm: Handoff.load(task) for arm in modes}
    base = next(iter(workspaces.values()))
    seed_record = root / "seed-verification.json"
    if base.verify(args.knife, seed_record, final=True) != args.seed.read_bytes():
        raise ValueError("base verification changed the seed")
    targets = {}
    for name, lemma in TARGETS.items():
        session = base.workspace.session(name)
        seed_length = len(session.proof_tokens)
        edits, actions, sites = trajectory(session, callees.session(lemma), lemma)
        expected, proof = reference(session, edits, actions)
        prepare_start = perf_counter_ns()
        with adapter.checkpoint_image(session) as image:
            prepare_ns = perf_counter_ns() - prepare_start
            image_bytes = os.fstat(image[0]).st_size
            prefix_trace: list[list[int | None]] = []
            work = {}
            for arm, handoff in workspaces.items():
                target = handoff.workspace.session(name)
                context = (
                    nullcontext()
                    if arm == "python"
                    else adapter.shared_replay(
                        args.extension, {name: image}, **replay_options(modes[arm])
                    )
                )
                with context:
                    work[arm] = integrate(
                        target, edits, expected, proof, prefix_trace if arm == "prefix" else None
                    )
            rounds = []
            orders = list(permutations(arms))
            for order in orders + orders[::-1]:
                samples = {}
                for arm in order:
                    route = arm.removesuffix("_repeat")
                    result = trial(
                        args,
                        modes[route],
                        name,
                        edits,
                        image,
                        task,
                        expected,
                        session.proof_hash,
                        sample_rss=False,
                    )
                    if [row[1:] for row in result["edits"]] != work[route]:
                        raise ValueError(f"{name} {arm}: worker replay work changed")
                    samples[arm] = [row[0] for row in result["edits"]]
                rounds.append({"order": order, "rtt_ns": samples})
        targets[name] = {
            "anchors": asdict(session.anchors),
            "lemma": lemma,
            "offsets": sites,
            "seed_steps": seed_length,
            "final_steps": len(proof),
            "final_proof_hash": session.proof_hash,
            "actions": actions,
            "edits_sha256": digest(encode(edits)),
            "expected": expected,
            "checked_reused": work,
            "rounds": rounds,
            "image_sha256": image[1],
            "image_bytes": image_bytes,
            "image_prepare_ns": prepare_ns,
        }
        if archived is not None:
            prior = archived["targets"][name]
            for field in (
                "anchors",
                "edits_sha256",
                "expected",
                "image_sha256",
                "final_proof_hash",
            ):
                if targets[name][field] != prior[field]:
                    raise ValueError(f"{name}: archived {field} differs")
            if work["mapped"] != prior["checked_reused"]["mapped"]:
                raise ValueError(f"{name}: baseline replay work differs")
            targets[name]["prefix_trace"] = prefix_trace
    receipts = {}
    artifacts = []
    for arm, handoff in workspaces.items():
        path = root / f"{arm}-verification.json"
        artifacts.append(handoff.verify(args.knife, path, final=True))
        receipts[arm] = json.loads(path.read_bytes())
    left, right = receipts.values()
    if artifacts[0] != artifacts[1] or left != right:
        raise ValueError("release bytes or receipts differ")
    if archived is not None:
        # Verifier binary digests and interpreter versions may differ across hosts.
        for key in ("artifact_sha256", "cold_rebuild_sha256", "committed_edits_sha256", "audit"):
            if left[key] != archived["verification"]["mapped"][key]:
                raise ValueError(f"archived release differs on {key}")
    return {
        "schema": "proof-lab.edited-prefix.v1"
        if args.edited_prefix
        else "proof-lab.inline-replay.v1",
        **(
            {
                "prefix_word_budget": EDITED_PREFIX_WORDS,
                "prefix_trace_columns": ["position", "allocated_words", "restores"],
            }
            if args.edited_prefix
            else {}
        ),
        "targets": targets,
        "seed_verification": json.loads(seed_record.read_bytes()),
        "verification": receipts,
        "python": sys.version,
        "platform": platform.platform(),
        "affinity": sorted(os.sched_getaffinity(0)),
        "adapter_sha256": digest(args.adapter.read_bytes()),
        "extension_sha256": digest(args.extension.read_bytes()),
        "session_sha256": digest(
            Path(sys.modules[ProofSession.__module__].__file__ or "").read_bytes()
        ),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("seed", "adapter", "extension", "knife"):
        parser.add_argument(arg, type=Path)
    parser.add_argument(
        "--edited-prefix",
        action="store_true",
        help="compare mapped replay with one private edited checkpoint",
    )
    with TemporaryDirectory() as temp:
        print(json.dumps(run(parser.parse_args(), Path(temp)), indent=2))
