"""Rebuild the pinned Pascal trial artifacts and independently verify their proof metrics."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

TARGET = "cramertripp"
SEED = "c05f5acd17e5d41a699627a4cd081f9df4c3e3a09f0647b52a29e0ed410b86ff"
HERE = Path(__file__).resolve().parent


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def formulas(display: str) -> list[tuple[str, int]]:
    """Count formula tokens across all display lines, including wrapped formulas."""
    rows: list[tuple[str, int]] = []
    for line in display.splitlines():
        match = re.match(r"^\s*(\d+)\s+(?:[0-9,]+\s+)?([\w.-]+)\s+\$[aep]\s+(.+)$", line)
        if match:
            if int(match[1]) != len(rows) + 1:
                raise ValueError("nonconsecutive displayed steps")
            rows.append((match[2], len(match[3].split())))
        elif line.strip():
            if not rows or not line[0].isspace():
                raise ValueError(f"unexpected proof display: {line[:100]}")
            label, size = rows[-1]
            rows[-1] = label, size + len(line.split())
    if not rows:
        raise ValueError("missing displayed proof")
    return rows


def verify(
    data: bytes, targets: list[str], metamath: Path, knife: Path
) -> tuple[dict[str, object], set[str], Counter[str]]:
    with TemporaryDirectory() as tmp:
        (Path(tmp) / "candidate.mm").write_bytes(data)
        commands = [
            f"show proof {target} /lemmon /renumber /no_repeated_steps" for target in targets
        ]
        log = subprocess.check_output(
            [
                metamath,
                "set scroll continuous",
                "set width 9999",
                "read candidate.mm",
                "verify proof *",
                *commands,
                f"show trace_back {TARGET} /axioms",
                "exit",
            ],
            cwd=tmp,
            text=True,
            stderr=subprocess.STDOUT,
        )
        if "All proofs in the database were verified" not in log or "?Error" in log:
            raise ValueError("metamath rejected the database")
        checked = subprocess.run(
            [knife, "--verify", "--jobs", "1", "candidate.mm"],
            cwd=tmp,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            check=True,
        )
        if "0 diagnostics issued." not in checked.stdout:
            raise ValueError(checked.stdout)
    all_rows: list[tuple[str, int]] = []
    steps = {}
    for target, command in zip(targets, commands, strict=True):
        section = log.split(f"MM> {command}\n", 1)[1].split("MM>", 1)[0]
        rows = formulas(section)
        all_rows.extend(rows)
        steps[target] = len(rows)
    anchor = f'Statement "{TARGET}" assumes the following axioms ($a statements):'
    axioms = set(log.split(anchor, 1)[1].split("MM>", 1)[0].split())
    return (
        {
            "artifact_sha256": sha(data),
            "displayed_steps": steps,
            "total_steps": len(all_rows),
            "formula_tokens": sum(n for _, n in all_rows),
            "max_formula_tokens": max(n for _, n in all_rows),
        },
        axioms,
        Counter(label for label, _ in all_rows),
    )


def audit(
    seed: bytes,
    metamath: Path,
    knife: Path,
    artifacts: Path | None = None,
    *,
    candidates: Path = HERE,
) -> dict[str, object]:
    if sha(seed) != SEED:
        raise ValueError("unexpected set.mm bytes")
    pos = seed.index(b"    cramertripp $p ")
    start = seed.index(b"$=", pos) + 2
    stop = seed.index(b"$.", start)
    block = seed.rindex(b"\n  ${", 0, pos) + 1
    baseline, original_axioms, original_calls = verify(seed, [TARGET], metamath, knife)
    baseline["proof_bytes"] = len(seed[start:stop].strip())
    baseline["used_axiom_frames"] = len(original_axioms)
    outcomes = {}
    for path in sorted(candidates.glob("*/candidate.proof")):
        proof = path.read_bytes().strip()
        helper_path = path.parent / "helpers.mm.txt"
        helpers = helper_path.read_bytes() if helper_path.exists() else b""
        tokens = re.sub(rb"\$\(\s.*?\s\$\)", b" ", helpers, flags=re.S).split()
        if not proof or any(t.startswith(b"$") or t == b"?" for t in proof.split()):
            raise ValueError("expected a closed proof body")
        if any(t in {b"$a", b"$c", b"$[", b"$]", b"?"} for t in tokens):
            raise ValueError("unexpected helper declaration")
        depth = 0
        for token in tokens:
            if token == b"${":
                depth += 1
            elif token == b"$}":
                depth -= 1
                if depth < 0:
                    raise ValueError("helper closed a seed scope")
            elif depth == 0 and token in {b"$d", b"$e", b"$f", b"$v"}:
                raise ValueError("helper context leaks into the public theorem")
        if depth:
            raise ValueError("unclosed helper context")
        labels = [t.decode() for t, kind in zip(tokens, tokens[1:]) if kind == b"$p"]
        data = seed[:block] + (helpers + b"\n" if helpers else b"") + seed[block:start]
        data += b"\n" + proof + b"\n" + seed[stop:]
        result, axioms, calls = verify(data, labels + [TARGET], metamath, knife)
        result["added_axioms"] = sorted(axioms.difference(original_axioms))
        result["removed_axioms"] = sorted(set(original_axioms) - axioms)
        result["call_deltas"] = {
            label: calls[label] - original_calls[label]
            for label in sorted(calls.keys() | original_calls.keys())
            if calls[label] != original_calls[label]
        }
        result["proof_bytes"] = len(proof)
        result["helper_bytes"] = len(helpers)
        if artifacts is not None:
            artifacts.mkdir(parents=True, exist_ok=True)
            with (artifacts / f"{path.parent.name}.mm").open("xb") as output:
                output.write(data)
        outcomes[path.parent.name] = result
    return {"seed": baseline, "outcomes": outcomes}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("seed", type=Path)
    parser.add_argument("metamath", type=Path)
    parser.add_argument("knife", type=Path)
    parser.add_argument("--artifacts", type=Path, help="save verified databases as A.mm and B.mm")
    parser.add_argument(
        "--candidates", type=Path, default=HERE, help="directory containing route submissions"
    )
    args = parser.parse_args()
    print(
        json.dumps(
            audit(
                args.seed.read_bytes(),
                args.metamath.resolve(),
                args.knife.resolve(),
                args.artifacts,
                candidates=args.candidates,
            ),
            indent=2,
        )
    )
