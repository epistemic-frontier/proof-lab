"""Expand and contract the nearest wph/id subproof to each pinned Task 06 middle edit."""

import argparse
import hashlib
import json
import platform
from pathlib import Path
from statistics import median
from time import perf_counter_ns

from skfd.proof.workspace import ProofWorkspace

ARCHIVE = Path(__file__).resolve().parents[1] / "project030-middle"


def compare(seed: Path, knife: Path, receipt: Path) -> dict[str, object]:
    task = json.loads((ARCHIVE / "task.json").read_bytes())
    data = seed.read_bytes()
    if hashlib.sha256(data).hexdigest() != task["base_sha256"]:
        raise ValueError("unexpected Task 06 seed")
    helpers = {target: {"ax-1", "wi", "mpd"} for target in task["targets"]}
    helpers["id"] = set()
    workspace = ProofWorkspace(data, verified_sha256=task["base_sha256"], helpers=helpers)
    expanded = workspace.session("id").proof_tokens
    compact = ("wph", "id")
    cases = []
    accepted = []
    for target, window in task["proof_windows"].items():
        session = workspace.session(target)
        proof = session.proof_tokens
        start = min(
            (i for i in range(len(proof) - 1) if proof[i : i + 2] == compact),
            key=lambda i: abs(i - window[0]),
        )
        parents = {
            mode: session.start_attempt(reuse_prefix=mode != "B", reuse_suffix=mode == "S")
            for mode in ("B", "C", "S")
        }
        for parent in parents.values():
            if parent.check().status != "accepted_locally":
                raise ValueError("seed rejected")
        for edit, old, new in (("expand", compact, expanded), ("contract", expanded, compact)):
            modes = list(parents)
            samples: dict[str, list[float]] = {m: [] for m in modes}
            counts: dict[str, int] = {}
            for trial in range(20):
                order = trial % len(modes)
                for mode in modes[order:] + modes[:order]:
                    begin = perf_counter_ns()
                    child = parents[mode].fork(revision=0)
                    child.replace_steps(start, start + len(old), new, revision=0)
                    result = child.check()
                    samples[mode].append((perf_counter_ns() - begin) / 1e6)
                    expected_length = len(proof) + (
                        len(expanded) - len(compact) if edit == "expand" else 0
                    )
                    if (
                        result.status != "accepted_locally"
                        or result.checked_steps + result.reused_steps != expected_length
                        or counts.setdefault(mode, result.checked_steps) != result.checked_steps
                    ):
                        raise ValueError(f"unexpected {target} {edit} {mode} outcome")
                    child.rollback()
                    del child
            if counts["S"] >= counts["C"]:
                raise ValueError("shifted tail did not converge")
            cases.append(
                {
                    "target": target,
                    "start": start,
                    "edit": edit,
                    "delta": len(new) - len(old),
                    "checked_steps": counts,
                    "samples_ms": samples,
                    "p50_ms": {m: median(v) for m, v in samples.items()},
                    "p95_ms": {m: sorted(v)[18] for m, v in samples.items()},
                }
            )
            if edit == "expand":
                for mode, parent in parents.items():
                    updated = parent.fork(revision=0)
                    updated.replace_steps(start, start + len(old), new, revision=0)
                    if updated.check().status != "accepted_locally":
                        raise ValueError("expanded parent rejected")
                    # A fork owns revision zero for the contraction trials.
                    parents[mode] = updated.fork(revision=1)
                    if mode == "S":
                        accepted.append(updated)
    for attempt in accepted:
        attempt.commit(revision=1)
    workspace.verify_full(
        knife=knife,
        approved_axioms=(seed.parent / task["approved_axioms"]).read_text(),
        expected_exports=(seed.parent / task["expected_exports"]).read_text(),
        record_path=receipt,
    )
    return {
        "seed_sha256": task["base_sha256"],
        "expanded_id": expanded,
        "trials": 20,
        "python": platform.python_version(),
        "platform": platform.platform(),
        "cases": cases,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("seed", type=Path)
    parser.add_argument("--knife", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(compare(args.seed, args.knife, args.receipt), indent=2))
