"""Measure distinct resident CLI submissions and cross-check every edited monolith."""

import argparse
import hashlib
import json
import math
import platform
import re
import subprocess
import sys
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from skfd.proof.agent_handoff import Handoff

ARCHIVE = Path(__file__).resolve().parent
SITES = 12


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def encode(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def measure(
    task: Path, target: str, requests: list[bytes], mode: str
) -> tuple[dict[str, float], list[tuple[float, bytes]]]:
    cmd = [sys.executable, "-m", "skfd.proof.agent_handoff", "check-stream", str(task), target]
    if mode == "suffix":
        cmd.append("--reuse-suffix")
    rows = []
    with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        assert proc.stdin and proc.stdout
        proc.stdin.write(b"{}\n")
        proc.stdin.flush()
        if json.loads(proc.stdout.readline())["status"] != "invalid_response":
            raise ValueError("stream warmup failed")
        begin = perf_counter_ns()
        for request in requests:
            start = perf_counter_ns()
            proc.stdin.write(request)
            proc.stdin.flush()
            feedback = proc.stdout.readline()
            rows.append(((perf_counter_ns() - start) / 1e6, feedback))
        elapsed = (perf_counter_ns() - begin) / 1e9
        proc.stdin.close()
        if proc.wait(timeout=60):
            raise ValueError("stream exited unsuccessfully")
    times = sorted(ms for ms, _ in rows)
    return {
        "batch_seconds": elapsed,
        "distinct_per_second": len(rows) / elapsed,
        "p50_ms": median(times),
        "p95_ms": times[math.ceil(0.95 * len(times)) - 1],
    }, rows


def run(seed: Path, knife: Path, directory: Path) -> dict[str, object]:
    manifest = json.loads((ARCHIVE / "task.json").read_bytes())
    original = seed.read_bytes()
    if digest(original) != manifest["base_sha256"]:
        raise ValueError("unexpected input monolith")
    manifest["base"] = str(seed.resolve())
    audit = json.loads((ARCHIVE / "verification.json").read_bytes())["audit"]
    for name in ("approved_axioms", "expected_exports"):
        path = seed.parent / manifest[name]
        if digest(path.read_bytes()) != audit[name + "_sha256"]:
            raise ValueError(f"unexpected {name} policy")
        manifest[name] = str(path.resolve())
    task = directory / "task.json"
    task.write_bytes(encode(manifest))
    workspace = Handoff.load(task).workspace
    sites = {}
    for target, window in manifest["proof_windows"].items():
        proof = workspace.session(target).proof_tokens
        # Skip consecutive copies to keep each deletion a distinct normal proof.
        eligible = (
            i for i in range(1, len(proof)) if proof[i] == "pm3.2i" and proof[i - 1] != proof[i]
        )
        sites[target] = sorted(sorted(eligible, key=lambda i: abs(i - window[0]))[:SITES])
        if len(sites[target]) != SITES:
            raise ValueError("too few distinct sites")
        manifest["proof_windows"][target] = [sites[target][0], sites[target][-1] + 1]
    task.write_bytes(encode(manifest))
    handoff = Handoff.load(task)
    output = {}
    for number, (target, offsets) in enumerate(sites.items()):
        template = handoff.packet(target)["response_template"]
        match = re.search(rb"^" + target.encode() + rb" \$p [^$]+ \$=([^$]+)\$\.", original, re.M)
        if match is None:
            raise ValueError(f"missing pinned proof: {target}")
        tokens = list(re.finditer(rb"\S+", match[1]))
        proof = workspace.session(target).proof_tokens
        if tuple(t[0].decode() for t in tokens) != proof:
            raise ValueError("target token locations disagree")
        cases, requests = [], []
        seen = set()
        for offset in offsets:
            for steps in ([], ["pm3.2i0"]):
                edited = proof[:offset] + tuple(steps) + proof[offset + 1 :]
                fingerprint = digest(" ".join(edited).encode())
                if fingerprint in seen:
                    raise ValueError("duplicate candidate")
                seen.add(fingerprint)
                patch = {"start": offset, "stop": offset + 1, "steps": steps}
                requests.append(encode(template | {"replace_steps": patch}) + b"\n")
                token = tokens[offset]
                origin = match.start(1)
                data = (
                    original[: origin + token.start()]
                    + " ".join(steps).encode()
                    + original[origin + token.end() :]
                )
                artifact = directory / "candidate.mm"
                artifact.write_bytes(data)
                expected = "accepted_locally" if steps else "rejected"
                codes = {}
                for name, command in (
                    ("mmverify", [sys.executable, "-m", "skfd.verifier.mmverify"]),
                    ("knife", [str(knife), "--verify"]),
                ):
                    result = subprocess.run(
                        [*command, str(artifact)], capture_output=True, timeout=90
                    )
                    if (
                        result.returncode < 0
                        or (result.returncode == 0) != bool(steps)
                        or (not steps and target.encode() not in result.stdout + result.stderr)
                    ):
                        raise ValueError(f"{name}: unexpected verdict on {target} at {offset}")
                    codes[name] = result.returncode
                cases.append(
                    {
                        "offset": offset,
                        "steps": steps,
                        "proof_sha256": fingerprint,
                        "status": expected,
                        "verifier_codes": codes,
                    }
                )
        modes = ("prefix", "suffix") if number == 0 else ("suffix", "prefix")
        summaries = {}
        for mode in modes:
            summaries[mode], rows = measure(task, target, requests, mode)
            for case, (ms, raw) in zip(cases, rows):
                msg = json.loads(raw)
                diag = msg["diagnostic"]
                if msg["target"] != target or msg["status"] != case["status"]:
                    raise ValueError("unexpected stream verdict")
                if (diag is None) != (case["status"] == "accepted_locally"):
                    raise ValueError("unexpected diagnostic presence")
                case["error_code"] = diag["code"] if diag else None
                case["error_offset"] = diag["offset"] if diag else None
                diag_hash = digest(encode(diag)) if diag else None
                if case.setdefault("diagnostic_sha256", diag_hash) != diag_hash:
                    raise ValueError("diagnostic changed")
                covered = msg["checked_steps"] + msg["reused_steps"]
                if case.setdefault("covered_steps", covered) != covered:
                    raise ValueError("stream modes reached different stopping points")
                checked = msg["checked_steps"]
                case[mode] = {
                    "round_trip_ms": ms,
                    "checked": checked,
                    "reused": msg["reused_steps"],
                }
        output[target] = {
            "window": manifest["proof_windows"][target],
            "order": modes,
            "summary": summaries,
            "cases": cases,
        }
    return {
        "seed_sha256": digest(original),
        "knife_sha256": digest(knife.read_bytes()),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "targets": output,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("seed", type=Path)
    parser.add_argument("knife", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as temp:
        print(json.dumps(run(args.seed, args.knife, Path(temp)), indent=2))
