"""Compare the Task 04 basis with upstream set.mm and verify the C-extracted closure."""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

from skfd.verifier.axiom_audit import _frames, audit_release, iter_mm_tokens


HERE = Path(__file__).resolve().parent
UPSTREAM_SHA256 = "cf534eb74bd665c41a3ba8867296ad969e80834c750eea2094f6428e9af1f931"
TARGET = "five_hat_conclusion"


def run_mm(executable: Path, out: Path, name: str, *commands: str) -> str:
    result = subprocess.run(
        [str(executable), "set scroll continuous", *commands, "exit"],
        cwd=out,
        capture_output=True,
        text=True,
        timeout=120,
        stdin=subprocess.DEVNULL,
    )
    log = result.stdout + result.stderr
    (out / f"{name}.log").write_text(log)
    # This tool can return zero and verify proofs even after a READ syntax error.
    if (
        result.returncode
        or "No errors were found." not in log
        or any(line.startswith("?") for line in log.splitlines())
    ):
        raise ValueError(f"Metamath failed; see {out / (name + '.log')}")
    if "verify proof *" in commands and "All proofs in the database were verified" not in log:
        raise ValueError(f"no completed proof verification in {name}")
    return log


def replay(upstream: Path, repaired: Path, executable: Path, out: Path) -> None:
    upstream = upstream.resolve()
    executable = executable.resolve()
    data = repaired.read_bytes()
    receipt = json.loads((HERE / "verification.json").read_bytes())
    if hashlib.sha256(data).hexdigest() != receipt["artifact_sha256"]:
        raise ValueError("expected the pinned Task 04 artifact")
    if hashlib.sha256(upstream.read_bytes()).hexdigest() != UPSTREAM_SHA256:
        raise ValueError("expected the pinned upstream set.mm")
    out.mkdir(parents=True, exist_ok=False)
    (out / "upstream.mm").symlink_to(upstream)
    (out / "repaired.mm").write_bytes(data)
    run_mm(executable, out, "package", "read repaired.mm", "verify proof *")
    # The C extractor appends a dated comment immediately before the source's first token.
    (out / "extraction-input.mm").write_bytes(b"\n" + data)
    run_mm(
        executable,
        out,
        "extract-target",
        "read extraction-input.mm",
        f"write source slice.mm /extract {TARGET}",
    )
    run_mm(executable, out, "slice", "read slice.mm", "verify proof *")

    basis = (HERE / "target-axioms.policy").read_text()
    exports = (HERE / "target.policy").read_text()
    labels = sorted(_frames(basis, policy=True).axioms)
    run_mm(
        executable,
        out,
        "extract-basis",
        "read upstream.mm",
        f"write source upstream-basis.mm /extract {','.join(labels)}",
    )
    reference = (out / "upstream-basis.mm").read_text()
    # The extracted upstream database must consist of exactly the proposed axiom frames.
    audit_release(reference, basis)
    # Parsing as policy also rejects an unexpected theorem in the upstream extract.
    text = (out / "slice.mm").read_text()
    audit_release(text, reference, expected_exports=exports)
    edges: dict[str, frozenset[str]] = {}
    _frames(text, policy=False, edges=edges)
    package_edges: dict[str, frozenset[str]] = {}
    _frames(data.decode(), policy=False, edges=package_edges)
    reachable: set[str] = set()
    pending = [TARGET]
    while pending:
        label = pending.pop()
        if label in reachable:
            continue
        reachable.add(label)
        pending.extend(dep for dep in package_edges[label] if dep in package_edges)
    if edges != {name: package_edges[name] for name in reachable}:
        raise ValueError("C extraction changed the target's reachable theorem graph")
    previous = json.loads((HERE / "closure.json").read_bytes())
    if len(edges) != previous["reachable_theorems_including_target"] or (
        sorted(edges[TARGET]) != previous["direct_assertions"]
        or labels != previous["reachable_axioms"]
    ):
        raise ValueError("C extraction disagrees with the archived closure counts or labels")
    result = {
        "upstream_set_mm_sha256": UPSTREAM_SHA256,
        "package_sha256": receipt["artifact_sha256"],
        "axioms": labels,
        "extracted_theorems": sorted(edges),
        "slice_token_sha256": hashlib.sha256(" ".join(iter_mm_tokens(text)).encode()).hexdigest(),
        "metamath_binary_sha256": hashlib.sha256(executable.read_bytes()).hexdigest(),
    }
    (out / "upstream-basis.json").write_text(json.dumps(result, indent=2) + "\n")
    archived = json.loads((HERE / "upstream-basis.json").read_bytes())
    # Compiler and platform can change the executable hash.
    for key in result.keys() - {"metamath_binary_sha256"}:
        if result[key] != archived[key]:
            raise ValueError(f"upstream comparison differs from archive: {key}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("upstream", "repaired", "metamath", "output"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    replay(args.upstream, args.repaired, args.metamath, args.output)
