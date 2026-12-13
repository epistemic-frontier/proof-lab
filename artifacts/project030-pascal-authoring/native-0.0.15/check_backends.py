"""Replay one independently verified cramertripp proof through both 0.0.15 backends."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from contextlib import nullcontext
from dataclasses import asdict
from importlib.metadata import version
from pathlib import Path
from statistics import median
from time import perf_counter_ns

from skfd.proof import TheoremSlice
from skfd.proof.session import Attempt, LocalResult, ProofSession, attempt_backend


def replay(database: Path, digest: str, metamath: Path) -> dict[str, object]:
    data = database.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("artifact differs from the independent verifier receipt")
    display = subprocess.check_output(
        [
            metamath,
            "set scroll continuous",
            "set width 9999",
            f"read {database.name}",
            "show proof cramertripp /normal",
            "exit",
        ],
        cwd=database.parent,
    )
    marker = b"Clip out the proof below this line to put it in the source file:"
    if display.count(marker) != 1 or b"?Error" in display:
        raise ValueError("Metamath could not export the normal proof")
    tokens = tuple(display.split(marker, 1)[1].split(b"$.", 1)[0].decode().split())
    env = TheoremSlice.for_authoring(
        data, "cramertripp", verified_sha256=digest, references=set(tokens)
    )
    sessions = {k: ProofSession(env) for k in ("python", "native")}

    def check(backend: str, steps: tuple[str, ...]) -> LocalResult:
        with attempt_backend(Attempt) if backend == "python" else nullcontext():
            attempt = sessions[backend].start_attempt()
        try:
            attempt.replace_steps(0, 0, steps, revision=0)
            result = attempt.check()
            if attempt.last_check_backend != backend:
                raise ValueError(f"expected {backend}, used {attempt.last_check_backend}")
            return result
        finally:
            attempt.rollback()

    accepted = check("python", tokens)
    if accepted.status != "accepted_locally" or check("native", tokens) != accepted:
        raise ValueError("accepted candidate differs between checkers")
    # Both paths must locate the same real failure after a one-label mutation.
    invalid = ("__unavailable_030__", *tokens[1:])
    rejected = check("native", invalid)
    if rejected.status != "rejected" or check("python", invalid) != rejected:
        raise ValueError("rejection differs between checkers")

    samples: dict[str, list[int]] = {"python": [], "native": []}
    for order in (("python", "native"), ("native", "python")) * 3:
        for backend in order:
            start = perf_counter_ns()
            observed = check(backend, tokens)
            elapsed = perf_counter_ns() - start
            if observed != accepted:
                raise ValueError("timed replay changed the verdict")
            samples[backend].append(elapsed)
    return {
        "artifact_sha256": digest,
        "versions": {pkg: version(pkg) for pkg in ("proof-scaffold", "proof-scaffold-native")},
        "target": "cramertripp",
        "normal_rpn_steps": len(tokens),
        "normal_rpn_sha256": hashlib.sha256(" ".join(tokens).encode()).hexdigest(),
        "statement_anchors": asdict(env.anchors),
        "accepted": asdict(accepted),
        "rejected_control": asdict(rejected),
        "warm_check_ns": samples,
        "median_ms": {name: median(times) / 1e6 for name, times in samples.items()},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifact", type=Path)
    parser.add_argument("verified_digest")
    parser.add_argument("metamath", type=Path)
    args = parser.parse_args()
    print(
        json.dumps(
            replay(args.artifact.resolve(), args.verified_digest, args.metamath.resolve()), indent=2
        )
    )
