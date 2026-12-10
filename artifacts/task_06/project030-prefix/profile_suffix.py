"""Profile 50 warm payer-table suffix repairs without timing setup or seed checks."""

import argparse
import cProfile
import json
import pstats
from pathlib import Path

from skfd.proof.workspace import ProofWorkspace


def profile(seed: Path) -> None:
    archive = Path(__file__).resolve().parents[1] / "project030-window"
    task = json.loads((archive / "task.json").read_bytes())
    target = "dc_payer_bijection_table"
    reply = json.loads((archive / "responses" / f"{target}.json").read_bytes())
    patch = reply["replace_steps"]
    workspace = ProofWorkspace(
        seed.read_bytes(),
        verified_sha256=task["base_sha256"],
        helpers={target: set(task["targets"][target])},
    )
    parent = workspace.session(target).start_attempt(expected_proof_hash=reply["proof_hash"])
    if parent.check().status != "accepted_locally":
        raise ValueError("seed rejected")
    start, stop = task["proof_windows"][target]
    steps = tuple(patch["steps"])

    def batch() -> None:
        for _ in range(50):
            child = parent.fork(revision=0)
            child.replace_steps(start, stop, steps, revision=0)
            result = child.check()
            if result.status != "accepted_locally" or result.checked_steps != 23:
                raise ValueError("unexpected suffix result")
            child.rollback()

    profiler = cProfile.Profile()
    profiler.runcall(batch)
    pstats.Stats(profiler).strip_dirs().sort_stats("cumulative").print_stats(16)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("seed", type=Path)
    profile(parser.parse_args().seed)
