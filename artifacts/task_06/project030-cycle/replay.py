"""Replay both commit schedules against the Task 06 control directory."""

import argparse
import hashlib
import json
from pathlib import Path

from skfd.proof.session import Diagnostic
from skfd.proof.workspace import ProofWorkspace


SEED_SHA256 = "c9b13c9a44c1b15219d3f79cccd949906652960363d72d0a420d69dd7b211756"


def replay(control: Path, knife: Path, output: Path) -> None:
    seed = (control / "seed.mm").read_bytes()
    axioms = (control / "axioms.policy").read_text()
    exports = (control / "exports.policy").read_text()
    for target in ("id", "id0"):
        exports += f"\n{target} $a |- ( ph -> ph ) $.\n"
    previous = Path(__file__).resolve().parents[1] / "project030-dependent"
    reply = json.loads((previous / "responses/id0.json").read_bytes())
    repair = tuple(reply["replace_steps"]["steps"])
    output.mkdir(parents=True, exist_ok=False)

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
        print(first, diagnostic.path, len(data), hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("control", "knife", "output"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    replay(args.control, args.knife, args.output)
