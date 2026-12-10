"""Paired Task 06 resident full-recheck and checkpoint-reuse measurements."""

import argparse
import hashlib
import json
import math
import os
import platform
from dataclasses import asdict
from pathlib import Path
from statistics import median
from time import perf_counter_ns

from skfd.proof.workspace import ProofWorkspace


ARCHIVES = Path(__file__).resolve().parents[1]
TRIALS = 20


def compare(seed: Path, *, compare_suffix: bool = False) -> dict[str, object]:
    data = seed.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    results = []
    modes = ("B", "C", "S") if compare_suffix else ("B", "C")
    for position, archive_name in (
        ("middle", "project030-middle"),
        ("suffix", "project030-window"),
    ):
        archive = ARCHIVES / archive_name
        task = json.loads((archive / "task.json").read_bytes())
        if digest != task["base_sha256"]:
            raise ValueError("unexpected Task 06 seed")
        workspace = ProofWorkspace(
            data, verified_sha256=digest, helpers={k: set(v) for k, v in task["targets"].items()}
        )
        handoff = json.loads((archive / "handoff.json").read_bytes())
        for assignment in handoff["assignments"]:
            target = assignment["target"]
            raw = (archive / "responses" / f"{target}.json").read_bytes()
            if hashlib.sha256(raw).hexdigest() != assignment["response_sha256"]:
                raise ValueError("unexpected archived response")
            reply = json.loads(raw)
            patch = reply["replace_steps"]
            start, stop = task["proof_windows"][target]
            if [start, stop] != [patch["start"], patch["stop"]] or stop != start + 1:
                raise ValueError("expected the archived one-step window")
            session = workspace.session(target)
            parents = {
                mode: session.start_attempt(
                    reuse_prefix=mode != "B", expected_proof_hash=reply["proof_hash"],
                    **({"reuse_suffix": True} if mode == "S" else {}),
                )
                for mode in modes
            }
            for parent in parents.values():
                if parent.check().status != "accepted_locally":
                    raise ValueError("seed rejected")

            for edit, steps in (("delete", ()), ("replace", tuple(patch["steps"]))):
                times: dict[str, list[float]] = {mode: [] for mode in modes}
                phases: dict[str, list[tuple[float, float, float]]] = {mode: [] for mode in modes}
                work: dict[str, tuple[int, int]] = {}
                reference = None
                for trial in range(TRIALS):
                    rotate = trial % len(modes)
                    for mode in modes[rotate:] + modes[:rotate]:
                        begin = perf_counter_ns()
                        child = parents[mode].fork(revision=0)
                        forked = perf_counter_ns()
                        child.replace_steps(start, stop, steps, revision=0)
                        edited = perf_counter_ns()
                        result = child.check()
                        checked = perf_counter_ns()
                        times[mode].append((checked - begin) / 1e6)
                        phases[mode].append((
                            (forked - begin) / 1e6,
                            (edited - forked) / 1e6,
                            (checked - edited) / 1e6,
                        ))
                        child.rollback()
                        del child
                        verdict = (result.status, result.diagnostic)
                        if reference is None:
                            reference = verdict
                        if verdict != reference or result.status != (
                            "rejected" if edit == "delete" else "accepted_locally"
                        ):
                            raise ValueError(f"unexpected verdict at {target} {position} {edit}")
                        counts = (result.reused_steps, result.checked_steps)
                        if work.setdefault(mode, counts) != counts:
                            raise ValueError("non-repeatable step count")
                if (
                    work["B"][0] != 0
                    or not (0 < work["C"][0] <= start)
                    or any(sum(counts) != sum(work["B"]) for counts in work.values())
                ):
                    raise ValueError("checkpoint runs must reach the same stopping point")
                diagnostic = None
                if edit == "delete":
                    error = result.diagnostic
                    expected_code = "floating_type" if position == "middle" else "final_stack_size"
                    if error is None or error.code != expected_code:
                        raise ValueError("unexpected deletion diagnostic")
                    # Final-stack diagnostics can contain the entire target formula.
                    payload = json.dumps(
                        asdict(error), sort_keys=True, separators=(",", ":")
                    ).encode()
                    diagnostic = {
                        "code": error.code,
                        "offset": error.offset,
                        "rule": error.rule,
                        "sha256": hashlib.sha256(payload).hexdigest(),
                    }
                results.append(
                    {
                        "target": target,
                        "position": position,
                        "edit": edit,
                        "offset": start,
                        "status": result.status,
                        "diagnostic": diagnostic,
                        "modes": {
                            mode: {
                                "reused": work[mode][0],
                                "checked": work[mode][1],
                                "p50_ms": median(values),
                                "p95_ms": sorted(values)[math.ceil(0.95 * len(values)) - 1],
                                "samples_ms": values,
                                "phase_samples_ms": phases[mode],
                            }
                            for mode, values in times.items()
                        },
                    }
                )
    return {
        "seed_sha256": digest,
        "trials_per_mode": TRIALS,
        "platform": platform.platform(),
        "python": platform.python_version(),
        "available_cpus": len(os.sched_getaffinity(0)),
        "phase_columns": ["fork", "replace_steps", "check"],
        "cases": results,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("seed", type=Path)
    parser.add_argument("--compare-suffix", action="store_true")
    args = parser.parse_args()
    print(json.dumps(compare(args.seed, compare_suffix=args.compare_suffix), indent=2))
