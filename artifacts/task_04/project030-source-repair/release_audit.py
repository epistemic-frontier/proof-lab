"""Audit the repaired Task 04 package and replay its policy controls."""

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

from skfd.proof.workspace import ProofWorkspace
from skfd.verifier.axiom_audit import AuditError, _frames, audit_release


TARGET = "five_hat_conclusion"
HERE = Path(__file__).resolve().parent
PACKAGE_AXIOMS_SHA256 = "b88340f4bd99c8233a7c835273946ba392b63320550905ad05ab3f38693dd8d4"


def replay(repaired: Path, package_policy: Path, knife: Path, out: Path) -> None:
    if not __debug__:
        raise RuntimeError("experiment checks require Python assertions")
    data = repaired.read_bytes()
    expected = json.loads((HERE / "diagnostic.json").read_bytes())["repaired_artifact_sha256"]
    assert hashlib.sha256(data).hexdigest() == expected
    raw = package_policy.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == PACKAGE_AXIOMS_SHA256
    approved = raw.decode()
    exports = (HERE / "target.policy").read_text()
    basis = (HERE / "target-axioms.policy").read_bytes()
    permitted = _frames(basis.decode(), policy=True).axioms
    full = _frames(approved, policy=True).axioms
    assert all(full.get(label) == frame for label, frame in permitted.items())
    forbidden = {TARGET: full.keys() - permitted.keys()}
    out.mkdir(parents=True, exist_ok=False)
    ws = ProofWorkspace(data, verified_sha256=expected, helpers={})
    assert (
        ws.verify_full(
            knife=knife,
            approved_axioms=approved,
            expected_exports=exports,
            final_forbidden_dependencies=forbidden,
            record_path=out / "verification.json",
        )
        == data
    )

    source = data.decode()
    edges: dict[str, frozenset[str]] = {}
    _frames(source, policy=False, edges=edges)
    closure = {TARGET}
    pending = [TARGET]
    while pending:
        for dep in edges.get(pending.pop(), ()):
            if dep not in closure:
                closure.add(dep)
                pending.append(dep)

    controls = {}
    # The unused premise changes the public frame while the existing proof still verifies.
    marker = TARGET + " $p"
    assert source.count(marker) == 1
    drifted = source.replace(marker, "extra_premise $e |- ph $.\n" + marker)
    candidate = out / "extra-premise.mm"
    candidate.write_text(drifted)
    for command in ([sys.executable, "-m", "skfd.verifier.mmverify"], [str(knife), "--verify"]):
        subprocess.run([*command, str(candidate)], check=True, capture_output=True, timeout=60)

    for name, text, bans, reason in (
        ("extra_premise", drifted, forbidden, "changed theorem export frame: " + TARGET),
        ("exclude_ax3", source, {TARGET: forbidden[TARGET] | {"ax-3"}}, "forbidden dependency: "),
    ):
        try:
            audit_release(text, approved, expected_exports=exports, forbidden_dependencies=bans)
        except AuditError as exc:
            message = str(exc)
            assert message.startswith(reason)
            if name == "exclude_ax3":
                path = message.removeprefix(reason).split(" -> ")
                assert path[0] == TARGET and path[-1] == "ax-3"
                assert all(b in edges[a] for a, b in zip(path, path[1:]))
            controls[name] = message
        else:
            raise AssertionError(f"unexpected acceptance of {name}")
    result = {
        "target": TARGET,
        "target_axioms_sha256": hashlib.sha256(basis).hexdigest(),
        "direct_assertions": sorted(edges[TARGET]),
        "reachable_axioms": sorted(closure & full.keys()),
        "reachable_theorems_including_target": len(closure & edges.keys()),
        "negative_controls": controls,
    }
    (out / "closure.json").write_text(json.dumps(result, indent=2) + "\n")
    assert result == json.loads((HERE / "closure.json").read_bytes())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("repaired", "package_policy", "knife", "output"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    replay(args.repaired, args.package_policy, args.knife, args.output)
