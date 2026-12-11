"""Measure fixed-size sparse edits on controlled copies of the Task 06 proofs on Linux."""

import argparse
import importlib
import json
import os
import platform
import random
import subprocess
import sys
from bisect import bisect_left
from contextlib import ExitStack
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from typing import Any

from distinct_stream import ARCHIVE, digest, encode
from parallel_stream import exchange
from revision_replay import replay_options
from skfd.proof.workspace import ProofWorkspace

HELPER = "p030-wff-id"
TOKENS = 32
GAPS = (32, 128, 512, 2048, 8192)
COUNTS = (2, 4, 8, 16, 32)
ARMS = ("trim-both-8", "segments-8")
PAIRS, REPEATS = 12, 3


def layouts(proof: tuple[str, ...], gaps: tuple[int, ...]) -> dict[str, list[int]]:
    # These seed labels all produce wff expressions, so the additional
    # identity steps preserve the exact stack at each selected boundary.
    sites = [
        i for i, token in enumerate(proof, 1) if token in {"wph", "wi", "wxo", "wn", "wb", "wa"}
    ]
    available = set(sites)
    offsets = set(range(TOKENS + 1)).union(GAPS, gaps)
    anchor = next(
        i
        for i in sorted(sites, key=lambda i: abs(i - len(proof) // 2))
        if all(i + offset in available for offset in offsets)
    )
    grid = {"1/0": [anchor]}
    for gap in gaps:
        pool = sites[bisect_left(sites, anchor) : bisect_left(sites, anchor + gap) + 1]
        for count in COUNTS:
            indices = [0]
            for j in range(1, count - 1):
                ideal = anchor + j * gap / (count - 1)
                lo, hi = indices[-1] + 1, len(pool) - (count - j)
                idx = bisect_left(pool, ideal, lo, hi + 1)
                indices.append(
                    min({max(lo, idx - 1), min(hi, idx)}, key=lambda k: (abs(pool[k] - ideal), k))
                )
            positions = [pool[i] for i in [*indices, len(pool) - 1]]
            if len(set(positions)) != count or positions[-1] - positions[0] != gap:
                raise ValueError("unexpected geometry")
            grid[f"{count}/{gap}"] = positions
    return grid


def candidate(proof: tuple[str, ...], sites: list[int]) -> tuple[str, ...]:
    labels = (HELPER,) * (TOKENS // len(sites))
    for start in reversed(sites):
        proof = proof[:start] + labels + proof[start:]
    return proof


def controlled_seed(original: bytes) -> bytes:
    declaration = b"wph $f wff ph $.\n"
    if original.count(declaration) != 1 or HELPER.encode() in original:
        raise ValueError("unexpected fixture declarations")
    return original.replace(declaration, declaration + f"{HELPER} $p wff ph $= wph $.\n".encode())


def workspace(base: bytes, names: list[str]) -> ProofWorkspace:
    return ProofWorkspace(base, verified_sha256=digest(base), helpers={n: {HELPER} for n in names})


def worker(args: argparse.Namespace) -> None:
    adapter = importlib.import_module("shared_worker")
    session = workspace(args.seed.read_bytes(), [args.target]).session(args.target)
    with adapter.shared_replay(
        args.extension, {args.target: (args.fd, args.sha)}, **replay_options(args.arm)
    ):
        print("ready", flush=True)
        for line in sys.stdin.buffer:
            sites = json.loads(line)
            attempt = session.start_attempt(reuse_suffix=True)
            if attempt.check().status != "accepted_locally":
                raise ValueError("seed rejected")
            width = TOKENS // len(sites)
            revision = 0
            for j, site in enumerate(sites):
                size = width - (j == len(sites) - 1)
                if size:
                    pos = site + j * width
                    revision = attempt.replace_steps(pos, pos, (HELPER,) * size, revision=revision)
                    if attempt.check().status != "accepted_locally":
                        raise ValueError("setup rejected")
            print("ready", flush=True)
            # Only the final one-label insertion and its response are timed.
            pos, stop, tokens = json.loads(sys.stdin.buffer.readline())
            attempt.replace_steps(pos, stop, tuple(tokens), revision=revision)
            result = attempt.check()
            print(
                json.dumps([result.status, result.checked_steps, result.reused_steps]), flush=True
            )
            if sys.stdin.buffer.readline() != b"inspect\n":
                raise ValueError("expected inspection request")
            if args.arm == ARMS[1]:
                parts = attempt.segments
                if [(s.start, s.stop, s.steps) for s in parts] != [
                    (s, s, (HELPER,) * width) for s in sites
                ]:
                    raise ValueError("unexpected segmented payload")
            edit = attempt.edit
            if (edit.start, edit.stop, len(edit.steps)) != (
                sites[0],
                sites[-1],
                TOKENS + sites[-1] - sites[0],
            ):
                raise ValueError("unexpected contiguous payload")
            print(digest(" ".join(edit.materialize()).encode()), flush=True)
            attempt.rollback()


def sample(
    args: argparse.Namespace,
    fixture: Path,
    target: str,
    image: tuple[int, str],
    grid: dict[str, list[int]],
    hashes: dict[str, str],
) -> dict[str, Any]:
    fd, sha = image
    measurements: dict[str, list[dict[str, list[int]]]] = {k: [] for k in grid}
    counts: dict[str, tuple[int, int]] = {}
    for pair in range(PAIRS):
        order = ARMS if pair % 2 == 0 else ARMS[::-1]
        keys = list(grid)
        random.Random(pair).shuffle(keys)
        with ExitStack() as cleanup:
            workers = {}
            for arm in order:
                cmd = [
                    sys.executable,
                    __file__,
                    str(fixture),
                    str(args.adapter),
                    str(args.extension),
                    str(args.knife),
                    "--arm",
                    arm,
                    "--target",
                    target,
                    "--fd",
                    str(fd),
                    "--sha",
                    sha,
                ]
                proc = cleanup.enter_context(
                    subprocess.Popen(
                        cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, pass_fds=(fd,)
                    )
                )
                cleanup.callback(proc.kill)
                if not proc.stdout or proc.stdout.readline() != b"ready\n":
                    raise ValueError("worker startup failed")
                workers[arm] = proc
            for key in keys:
                sites = grid[key]
                prep = encode(sites) + b"\n"
                pos = sites[-1] + TOKENS - 1
                edit = encode([pos, pos, [HELPER]]) + b"\n"
                series: dict[str, list[int]] = {arm: [] for arm in ARMS}
                for _ in range(REPEATS):
                    for arm in order:
                        proc = workers[arm]
                        if exchange(proc, prep) != b"ready\n":
                            raise ValueError("worker setup failed")
                        start = perf_counter_ns()
                        reply = exchange(proc, edit)
                        series[arm].append(perf_counter_ns() - start)
                        status, checked, reused = json.loads(reply)
                        work = checked, reused
                        if status != "accepted_locally" or counts.setdefault(key, work) != work:
                            raise ValueError("verdict or replay work differs")
                        if exchange(proc, b"inspect\n").decode().strip() != hashes[key]:
                            raise ValueError("candidate differs from cold Python proof")
                measurements[key].append(series)
            for proc in workers.values():
                assert proc.stdin
                proc.stdin.close()
                if proc.wait(timeout=30):
                    raise ValueError("worker failed")
    result = {}
    for k, rounds in measurements.items():
        medians = {a: [median(r[a]) for r in rounds] for a in ARMS}
        dense, sparse = (medians[a] for a in ARMS)
        result[k] = {
            "seed_sites": grid[k],
            "proof_sha256": hashes[k],
            "checked_reused": list(counts[k]),
            "median_ns": {a: median(values) for a, values in medians.items()},
            "paired_saving_ns": median(x - y for x, y in zip(dense, sparse, strict=True)),
            "segmented_pair_wins": sum(y < x for x, y in zip(dense, sparse, strict=True)),
            "pairs_ns": rounds,
        }
    return result


def run(args: argparse.Namespace, root: Path) -> dict[str, Any]:
    adapter = importlib.import_module("shared_worker")
    if not adapter.__file__ or Path(adapter.__file__).resolve() != args.adapter.resolve():
        raise ValueError("unexpected adapter")
    manifest = json.loads((ARCHIVE / "task.json").read_bytes())
    original = args.seed.read_bytes()
    if digest(original) != manifest["base_sha256"]:
        raise ValueError("unexpected Task 06 seed")
    policies = {}
    audit = json.loads((ARCHIVE / "verification.json").read_bytes())["audit"]
    for key in ("approved_axioms", "expected_exports"):
        content = (args.seed.parent / manifest[key]).read_bytes()
        if digest(content) != audit[key + "_sha256"]:
            raise ValueError(f"unexpected {key}")
        policies[key] = content.decode()
    base = controlled_seed(original)
    fixture = root / "controlled.mm"
    fixture.write_bytes(base)
    names = list(manifest["targets"])
    oracle = workspace(base, names)
    record = root / "verification.json"
    options = {"knife": args.knife, "record_path": record, **policies}
    if oracle.verify_full(**options) != base:
        raise ValueError("controlled base changed")
    base_record = json.loads(record.read_bytes())
    gaps = (256, 384, 512) if args.refine else GAPS
    grids = {n: layouts(oracle.session(n).proof_tokens, gaps) for n in names}
    hashes: dict[str, dict[str, str]] = {n: {} for n in names}
    receipts = {}
    for key in grids[names[0]]:
        ws = workspace(base, names)
        for name in names:
            session = ws.session(name)
            seed_proof = session.proof_tokens
            proof = candidate(seed_proof, grids[name][key])
            if len(proof) != len(seed_proof) + TOKENS:
                raise ValueError("unequal change budget")
            cold = session.start_attempt(reuse_prefix=False)
            rev = cold.replace_steps(0, len(seed_proof), proof, revision=0)
            if cold.check().status != "accepted_locally":
                raise ValueError("cold reference rejected")
            cold.commit(revision=rev)
            hashes[name][key] = digest(" ".join(session.proof_tokens).encode())
        data = ws.verify_full(**options)
        receipt = json.loads(record.read_bytes())
        if receipt["audit"] != audit or digest(data) != receipt["cold_rebuild_sha256"]:
            raise ValueError("controlled release differs from policy or cold rebuild")
        receipts[key] = receipt
    targets = {}
    for name in names:
        with adapter.checkpoint_image(oracle.session(name)) as image:
            targets[name] = sample(args, fixture, name, image, grids[name], hashes[name])
    result = {
        "schema": "proof-lab.payload-crossover.v1",
        "task_seed_sha256": digest(original),
        "adapter_sha256": digest(args.adapter.read_bytes()),
        "extension_sha256": digest(args.extension.read_bytes()),
        "python": sys.version,
        "platform": platform.platform(),
        "affinity": sorted(os.sched_getaffinity(0)),
        "added_labels": TOKENS,
        "rounds": PAIRS,
        "repeats": REPEATS,
        "arms": ARMS,
        "layout_key": "segment_count/total_seed_gap_labels",
        "base_verification": base_record,
        "layout_verification": receipts,
        "targets": targets,
    }
    if args.refine:
        previous_bytes = args.refine.read_bytes()
        previous = json.loads(previous_bytes)
        for field in (
            "schema",
            "task_seed_sha256",
            "base_verification",
            "adapter_sha256",
            "extension_sha256",
        ):
            if previous[field] != result[field]:
                raise ValueError(f"refinement disagrees on {field}")
        for key in ("1/0", *(f"{count}/512" for count in COUNTS)):
            if receipts[key] != previous["layout_verification"][key]:
                raise ValueError("repeated layout differs from its verified artifact")
            for n in names:
                for field in ("seed_sites", "proof_sha256", "checked_reused"):
                    if targets[n][key][field] != previous["targets"][n][key][field]:
                        raise ValueError(f"repeated layout differs on {n} {key} {field}")
        result["initial_sweep_sha256"] = digest(previous_bytes)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("seed", "adapter", "extension", "knife"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("--arm", choices=ARMS)
    parser.add_argument("--target")
    parser.add_argument("--fd", type=int)
    parser.add_argument("--sha")
    parser.add_argument(
        "--refine",
        type=Path,
        help="test intermediate gaps and replicate the 512-label comparison against the supplied initial sweep",
    )
    args = parser.parse_args()
    sys.path.insert(0, str(args.adapter.resolve().parent))
    if args.arm:
        worker(args)
    else:
        with TemporaryDirectory() as temp:
            print(json.dumps(run(args, Path(temp)), indent=2))
