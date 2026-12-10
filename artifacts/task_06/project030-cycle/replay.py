"""Replay both commit schedules against the Task 06 control directory."""

import argparse
import hashlib
import json
import subprocess
import sys
from dataclasses import replace
from itertools import pairwise
from pathlib import Path

from skfd.driver.replay import ReplaySource, diagnose_compressed
from skfd.proof.session import Diagnostic
from skfd.proof.slice import Contract, TheoremSlice
from skfd.proof.workspace import ProofWorkspace, _normal_source
from skfd.verifier import VerificationFailure
from skfd.verifier.axiom_audit import _Frames, _frames, iter_mm_tokens


SEED_SHA256 = "c9b13c9a44c1b15219d3f79cccd949906652960363d72d0a420d69dd7b211756"


def measure_normal_emission(data: bytes) -> dict[str, object]:
    """Account for the pinned normal emitter's one-statement-per-line layout."""
    sizes: dict[str, int] = {}
    counts: dict[str, int] = {}
    proof_steps = 0
    for line in data.splitlines(keepends=True):
        fields = line.split(maxsplit=2)
        tag = fields[0] if fields[0].startswith(b"$") else fields[1]
        kind = tag.decode("ascii")
        counts[kind] = counts.get(kind, 0) + 1
        size = len(line)
        if tag == b"$p":
            _, proof = line.split(b" $= ", 1)
            payload = proof.removesuffix(b" $.\n")
            if payload == proof or payload.startswith(b"("):
                raise ValueError("expected a complete normal proof on this line")
            proof_steps += len(payload.split())
            sizes["rpn"] = sizes.get("rpn", 0) + len(payload)
            size -= len(payload)
        sizes[kind] = sizes.get(kind, 0) + size
    assert sum(sizes.values()) == len(data)
    return {
        "artifact_bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "proof_steps": proof_steps,
        "statements": counts,
        "bytes": sizes,
    }


def assertion_frames(data: bytes, edges: dict[str, frozenset[str]] | None = None) -> _Frames:
    text = data.decode("ascii")
    labels = {label for label, kind in pairwise(iter_mm_tokens(text)) if kind == "$p"}
    return _frames(text, policy=False, export_labels=labels, edges=edges)


def check_failed_release(normal: bytes, packed: bytes, knife: Path, output: Path) -> None:
    target = "dc_payer_bijection_table"
    env = TheoremSlice.from_verified(
        normal, target, verified_sha256=hashlib.sha256(normal).hexdigest()
    )
    mandatory = Contract.from_active(
        tuple(env.hypotheses.values()), env.conclusion, env.variables, env.disjoint
    ).hypotheses
    extra = mandatory[0].label  # Metamath compressed instruction A.
    start = packed.index(b"\n" + target.encode() + b" $p ")
    end = packed.index(b"\n$.\n", start)
    damaged = packed[:end] + b"\n  A" + packed[end:]
    digest = hashlib.sha256(damaged).hexdigest()
    path = output / "damaged.compressed.mm"
    path.write_bytes(damaged)
    source = _normal_source(normal, target)
    results = []
    for verifier, command in (
        ("mmverify", [sys.executable, "-m", "skfd.verifier.mmverify"]),
        ("knife", [str(knife), "--verify"]),
    ):
        result = subprocess.run([*command, str(path)], capture_output=True, text=True, timeout=60)
        assert result.returncode > 0
        log = result.stdout + result.stderr
        (output / f"{verifier}-rejection.txt").write_text(log)
        failure = VerificationFailure("rejected control", result.returncode, log)
        for expected in ("encoding", "proof"):
            selected = (
                source if expected == "encoding" else replace(source, proof=(*source.proof, extra))
            )
            requests = []

            def lookup(label: str) -> ReplaySource:
                requests.append(label)
                assert label == target
                return selected

            report = diagnose_compressed(
                path, failure, command, lookup, evidence_dir=output / verifier / expected
            )
            assert (report.kind, report.theorem, requests) == (expected, target, [target]), report
            assert report.sha256 == digest and Path(report.evidence).read_bytes() == damaged
            local = Path(report.evidence).with_name("normal.dev.mm").read_bytes()
            assert local.count(b" $p ") == 1 and b"DEV_STUBBED" in local
            step = report.step
            if expected == "proof":
                assert step and (step.code, step.offset) == (
                    "final_stack_size",
                    len(selected.proof),
                )
            else:
                assert step is None
            results.append(
                {
                    "verifier": verifier,
                    "returncode": result.returncode,
                    "classification": report.kind,
                    "replay_sha256": hashlib.sha256(local).hexdigest(),
                    "diagnostic": None
                    if step is None
                    else {"code": step.code, "offset": step.offset},
                }
            )
    summary = {
        "target": target,
        "normal_steps": len(source.proof),
        "extra_hypothesis": extra,
        "verified_compressed_sha256": hashlib.sha256(packed).hexdigest(),
        "rejected_sha256": digest,
        "results": results,
    }
    (output / "diagnostics.json").write_text(json.dumps(summary, indent=2) + "\n")
    archived = Path(__file__).with_name("projected") / "diagnostics.json"
    assert summary == json.loads(archived.read_bytes())


def replay(
    control: Path,
    knife: Path,
    output: Path,
    receipts: Path,
    compressed: bool = False,
    diagnostics: bool = False,
    save_artifacts: bool = False,
) -> None:
    seed = (control / "seed.mm").read_bytes()
    seed_frames = assertion_frames(seed)
    axioms = (control / "axioms.policy").read_text()
    exports = (control / "exports.policy").read_text()
    for target in ("id", "id0"):
        exports += f"\n{target} $a |- ( ph -> ph ) $.\n"
    previous = Path(__file__).resolve().parents[1] / "project030-dependent"
    reply = json.loads((previous / "responses/id0.json").read_bytes())
    repair = tuple(reply["replace_steps"]["steps"])
    output.mkdir(parents=True, exist_ok=False)

    profiles = {}
    for first, second in (("id", "id0"), ("id0", "id")):
        workspace = ProofWorkspace(
            seed,
            verified_sha256=SEED_SHA256,
            helpers={first: {second, "ax-2", "ax-mp"}, second: {first, "ax-2", "ax-mp"}},
        )
        sessions = [workspace.session(name) for name in (first, second)]
        attempts = [session.start_attempt() for session in sessions]
        accepted, pending = attempts
        revisions = []
        for session, attempt, other in zip(sessions, attempts, (second, first)):
            revisions.append(
                attempt.replace_steps(0, len(session.proof_tokens), ("wph", other), revision=0)
            )
            assert attempt.check().status == "accepted_locally"

        original = sessions[1].proof_tokens
        accepted.commit(revision=revisions[0])
        before = workspace.emit_full()
        try:
            pending.commit(revision=revisions[1])
        except ValueError as exc:
            diagnostic = exc.args[0]
            assert isinstance(diagnostic, Diagnostic)
            assert diagnostic.code == "dependency_cycle"
            assert diagnostic.path == (second, first, second)
        else:
            raise AssertionError("cyclic commit succeeded")
        assert workspace.emit_full() == before
        assert sessions[1].proof_tokens == original
        assert sessions[0].proof_tokens == ("wph", second)
        checked = pending.check()
        assert checked.status == "rejected" and checked.diagnostic == diagnostic
        revision = pending.replace_steps(0, 2, repair, revision=revisions[1])
        assert pending.check().status == "accepted_locally"
        pending.commit(revision=revision)
        data = workspace.verify_full(
            knife=knife,
            approved_axioms=axioms,
            expected_exports=exports,
            final_forbidden_dependencies={first: {"mpd"}, second: {"mpd"}},
            record_path=output / f"{first}-first.json",
        )
        normal_edges: dict[str, frozenset[str]] = {}
        assert assertion_frames(data, normal_edges if compressed else None) == seed_frames
        archived = receipts / f"{first}-first.json"
        expected = json.loads(archived.read_bytes())["artifact_sha256"]
        profile = measure_normal_emission(data)
        assert profile["sha256"] == expected
        if save_artifacts:
            (output / f"{first}-first.mm").write_bytes(data)
        profiles[first + "-first"] = profile
        print(first, diagnostic.path, len(data), hashlib.sha256(data).hexdigest())

        if compressed:
            name = f"{first}-first-compressed.json"
            packed = workspace.verify_full(
                knife=knife,
                approved_axioms=axioms,
                expected_exports=exports,
                final_forbidden_dependencies={first: {"mpd"}, second: {"mpd"}},
                compressed=True,
                record_path=output / name,
            )
            packed_edges: dict[str, frozenset[str]] = {}
            assert assertion_frames(packed, packed_edges) == seed_frames
            assert packed_edges == normal_edges
            starts = [
                token
                for mark, token in pairwise(iter_mm_tokens(packed.decode("ascii")))
                if mark == "$="
            ]
            assert len(starts) == len(normal_edges) and all(token == "(" for token in starts)
            packed_digest = hashlib.sha256(packed).hexdigest()
            expected_digest = json.loads((receipts / name).read_bytes())["artifact_sha256"]
            assert packed_digest == expected_digest
            if save_artifacts:
                (output / f"{first}-first-compressed.mm").write_bytes(packed)
            print(name, len(packed), packed_digest)
            if diagnostics and first == "id":
                check_failed_release(data, packed, knife, output)

    (output / "emission-profile.json").write_text(
        json.dumps(profiles, indent=2, sort_keys=True) + "\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("control", "knife", "output"):
        parser.add_argument(arg, type=Path)
    parser.add_argument(
        "--projected", action="store_true", help="compare with projected-frame receipts"
    )
    parser.add_argument(
        "--compressed",
        action="store_true",
        help="also verify compressed release bytes and compare direct dependencies",
    )
    parser.add_argument(
        "--diagnostics",
        action="store_true",
        help="exercise failed-proof replay on the projected forward-reference release",
    )
    parser.add_argument(
        "--save-artifacts",
        action="store_true",
        help="retain verified monoliths for external measurements",
    )
    args = parser.parse_args()
    if args.diagnostics and not (args.projected and args.compressed):
        parser.error("--diagnostics requires --projected and --compressed")
    receipts = Path(__file__).resolve().parent
    replay(
        args.control,
        args.knife,
        args.output,
        receipts / "projected" if args.projected else receipts,
        args.compressed,
        args.diagnostics,
        args.save_artifacts,
    )
