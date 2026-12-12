"""Replay the adjacent upstream wzel proofs against a fully verified dependency closure."""

from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import os
import platform
import re
import subprocess
import sys
from dataclasses import asdict, replace
from itertools import permutations
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from types import MappingProxyType, ModuleType
from typing import Any

from skfd.proof.integration import _statements
from skfd.proof.session import LocalResult, ProofSession
from skfd.proof.slice import Contract, TheoremSlice
from skfd.verifier import mmverify

PINS = {
    "failed": (
        "db092f41a763d0f1122000cc998b19a04825980c",
        "62b4292641a0d23b604aedf4ed4d85f5d730b500cdd143e7386c1737ceec60d0",
    ),
    "repair": (
        "80906944e4b04e2500f045e8476257b57d828fd2",
        "68dbfc4c51aaac4a34a269c3f78c28ec343752a834378078eaf530de1d18165d",
    ),
    "base": (
        "24d12333dbe5a48c8c60a63d63e2ba007ee4d642",
        "1d951bcbff437106ddee2acfbfc0bae0f211bd5c054397dea87641bf16448377",
    ),
}
TARGET = "wzel"
ALIAS = "wzel.replay-seed"
BUDGET = 16384
Proof = tuple[str, ...]


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def extract(
    repo: Path, metamath: Path, directory: Path, name: str
) -> tuple[bytes, Proof, dict[str, Any]]:
    failure = 'The hypotheses of statement "ax-mp" at proof step 223 cannot be unified.'
    return extract_at(
        repo, metamath, directory, TARGET, *PINS[name], failure if name == "failed" else None
    )


def extract_at(
    repo: Path,
    metamath: Path,
    directory: Path,
    target: str,
    commit: str,
    pinned: str,
    failure: str | None,
) -> tuple[bytes, Proof, dict[str, Any]]:
    directory.mkdir()
    data = subprocess.check_output(["git", "-C", repo, "show", f"{commit}:set.mm"])
    if sha(data) != pinned:
        raise ValueError(f"{target}@{commit}: unexpected set.mm bytes")
    (directory / "input.mm").write_bytes(data)
    log = subprocess.check_output(
        [
            metamath,
            "set scroll continuous",
            "read input.mm",
            f"verify proof {target}",
            f"show proof {target} /normal",
            f"write source closure.mm /extract {target}",
            "exit",
        ],
        cwd=directory,
        stdin=subprocess.DEVNULL,
        timeout=180,
    ).decode()
    check = log.split(f"MM> verify proof {target}\n", 1)[1].split("MM> ", 1)[0].strip()
    if (failure is not None and failure not in check) or (failure is None and check != target):
        raise ValueError(f"{target}@{commit}: unexpected C verifier diagnostic: {check}")
    match = re.search(r"put it in the source file:\n(.*?)\s*\$\.\s*\n-", log, re.S)
    if not match:
        raise ValueError(f"{target}@{commit}: missing normal proof")
    proof = tuple(match[1].split())
    # Strip extractor comments (including dates and file names) and retain every MM token.
    rows = _statements((directory / "closure.mm").read_text(encoding="utf-8"))
    data = "".join(" ".join(row) + "\n" for row in rows).encode()
    return (
        data,
        proof,
        {
            "commit": commit,
            "set_mm_sha256": pinned,
            "closure_sha256": sha(data),
            "normal_sha256": sha(" ".join(proof).encode()),
            "normal_labels": len(proof),
            "c_verify_target": failure or "accepted",
        },
    )


def emit(data: bytes, proof: Proof, alias_proof: Proof = (), *, target: str = TARGET) -> bytes:
    alias = target + ".replay-seed"
    output = []
    count = 0
    for row in data.decode().splitlines():
        if row.startswith(f"{alias} "):
            raise ValueError("seed alias already exists")
        if row.startswith(target + " $p "):
            count += 1
            label, _, frame = row.partition(" ")
            header = frame.split(" $= ", 1)[0] + " $= "
            if alias_proof:
                output.append(alias + " " + header + " ".join(alias_proof) + " $.")
            row = label + " " + header + " ".join(proof) + " $."
        output.append(row)
    if count != 1:
        raise ValueError("expected exactly one target")
    return ("\n".join(output) + "\n").encode()


def dual(path: Path, data: bytes, knife: Path, failure: str | None = None) -> dict[str, Any]:
    path.write_bytes(data)
    result: dict[str, Any] = {"bytes": len(data), "sha256": sha(data)}
    for tool, command in (
        ("mmverify", [sys.executable, "-m", "skfd.verifier.mmverify", str(path)]),
        ("knife", [str(knife), "--verify", str(path)]),
    ):
        child = subprocess.run(
            command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=180, check=False
        )
        message = child.stdout.decode(errors="replace")
        if failure is None:
            ok = child.returncode == 0
        elif tool == "mmverify":
            ok = child.returncode == 1 and re.findall(r"^verifying (\S+)$", message, re.M)[-1:] == [
                failure
            ]
        else:
            ok = child.returncode == 1 and f"{failure} $p " in message
        if not ok:
            raise ValueError(f"{path.name}: unexpected {tool} verdict: {message[-2600:]}")
        result[tool] = {"returncode": child.returncode, "failed_target": failure}
    return result


def verdict(result: LocalResult) -> dict[str, Any]:
    return {
        "status": result.status,
        "diagnostic": asdict(result.diagnostic) if result.diagnostic else None,
    }


def trial(
    session: ProofSession,
    fixed: Proof,
    edits: list[tuple[int, int, Proof]],
    references: list[dict[str, Any]],
    adapter: ModuleType,
    extension: Path,
    image: tuple[int, str],
    mode: str,
    count_copies: bool,
    measure_compare: bool = False,
) -> tuple[list[dict[str, int | None]], list[int], list[int]]:
    placement = mode.removesuffix("_exact")
    options = {"compare_edited_prefix": True} if mode.endswith("_exact") else {}
    timings = adapter.ReplayTimings() if measure_compare else None
    with adapter.shared_replay(
        extension,
        {session.environment.target: image},
        revisions="resume",
        history_size=8,
        trim_restored_tail=True,
        trim_restored_prefix=True,
        segmented_payload="adaptive",
        edited_prefix_words=0 if mode == "off" else BUDGET,
        edited_prefix_placement="last" if mode == "off" else placement,
        timings=timings,
        **options,
    ):
        attempt = session.start_attempt(reuse_suffix=True)
        if attempt.check().status != "accepted_locally":
            raise ValueError("verified seed rejected")
        elapsed = []
        phase = []
        rows = []
        for revision, edit in enumerate(edits):
            before_compare = timings.prefix_compare_ns if timings is not None else 0
            begin = perf_counter_ns()
            attempt.replace_steps(*edit, revision=revision)
            result = attempt.check()
            elapsed.append(perf_counter_ns() - begin)
            if timings is not None:
                phase.append(timings.prefix_compare_ns - before_compare)
            if verdict(result) != references[revision]:
                raise ValueError(f"{mode}: diagnostic differs at revision {revision + 1}")
            cache = getattr(attempt, "edited_prefix", None)
            rows.append(
                {
                    "checked": result.checked_steps,
                    "reused": result.reused_steps,
                    "checkpoint_position": cache.position if cache else None,
                    "allocated_words": cache.allocated_words if cache else 0,
                    "restores": cache.restores if cache else 0,
                }
            )
            if count_copies:
                rows[-1].update(
                    saves=cache.saves if cache else 0,
                    copied_words=cache.copied_words if cache else 0,
                )
        attempt.commit(revision=len(edits))
        if session.proof_tokens != fixed:
            raise ValueError("committed proof differs from upstream repair")
    return rows, elapsed, phase


def compare(
    env: TheoremSlice,
    failed: Proof,
    fixed: Proof,
    start: int,
    end: int,
    adapter: ModuleType,
    extension: Path,
    reverse: bool,
    experiment: str,
    success_only: bool = False,
    intermediate: Proof = (),
) -> dict[str, Any]:
    references = []
    for proof in (failed, intermediate, fixed) if intermediate else (failed, fixed):
        cold = ProofSession(env).start_attempt(reuse_prefix=False)
        cold.replace_steps(0, len(env.proof), proof, revision=0)
        references.append(verdict(cold.check()))
        cold.rollback()
    diag = references[0]["diagnostic"]
    if (
        not diag
        or references[0]["status"] != "rejected"
        or diag["code"] != "essential_mismatch"
        or diag["rule"] != "ax-mp"
        or references[-1]["status"] != "accepted_locally"
        or (intermediate and references[1]["status"] != "rejected")
    ):
        raise ValueError("unexpected reference verdicts")

    edits = [(0, len(env.proof), failed), (start, end, fixed[start:end])]
    if intermediate:
        edits.insert(1, (0, len(failed), intermediate))
    if success_only:
        edits = [(0, len(env.proof), fixed)]
        references = references[1:]
    return measure(env, fixed, edits, references, adapter, extension, reverse, experiment)


def measure(
    env: TheoremSlice,
    fixed: Proof,
    edits: list[tuple[int, int, Proof]],
    references: list[dict[str, Any]],
    adapter: ModuleType,
    extension: Path,
    reverse: bool,
    experiment: str,
) -> dict[str, Any]:
    work: dict[str, list[dict[str, int | None]]] = {}
    with adapter.checkpoint_image(ProofSession(env)) as image:
        modes = {
            "original": ("off", "last", "middle"),
            "placement": ("off", "middle", "three_quarters", "rolling"),
            "invalidation": ("three_quarters", "three_quarters_exact", "rolling", "rolling_exact"),
        }[experiment]
        orders = list(permutations(modes))
        rounds = []
        # Discard one complete warm-up block, then counterbalance the arm positions.
        for block, order in enumerate([modes] + (orders[::-1] if reverse else orders)):
            samples = {}
            for mode in order:
                rows, elapsed, _ = trial(
                    ProofSession(env),
                    fixed,
                    edits,
                    references,
                    adapter,
                    extension,
                    image,
                    mode,
                    experiment != "original",
                )
                if mode in work and work[mode] != rows:
                    raise ValueError("work changed between trials")
                work[mode] = rows
                samples[mode] = elapsed
            if block:
                record: dict[str, Any] = {"order": order, "patch_check_ns": samples}
                if experiment == "invalidation":
                    phases = {}
                    for mode in order:
                        if mode.endswith("_exact"):
                            rows, _, phase = trial(
                                ProofSession(env),
                                fixed,
                                edits,
                                references,
                                adapter,
                                extension,
                                image,
                                mode,
                                True,
                                measure_compare=True,
                            )
                            if rows != work[mode]:
                                raise ValueError("instrumented work differs from normal trial")
                            phases[mode] = phase
                    record["prefix_compare_ns"] = phases
                rounds.append(record)
    return {
        "seed_labels": len(env.proof),
        "image_sha256": image[1],
        "statement_hash": env.anchors.statement_hash,
        "contract_digest": env.anchors.contract_digest,
        "verdicts": references,
        **(
            {"submitted_ranges": [(begin, stop, len(labels)) for begin, stop, labels in edits]}
            if experiment != "original"
            else {}
        ),
        "work": work,
        "rounds": rounds,
    }


def run(args: argparse.Namespace, root: Path) -> dict[str, Any]:
    repo, metamath, knife, adapter_path, extension = (
        getattr(args, field).resolve()
        for field in ("repo", "metamath", "knife", "adapter", "extension")
    )
    sys.path.insert(0, str(adapter_path.parent))
    adapter = importlib.import_module("shared_worker")
    if Path(adapter.__file__ or "").resolve() != adapter_path:
        raise ValueError("unexpected adapter")
    parent = (
        subprocess.check_output(["git", "-C", repo, "rev-parse", PINS["repair"][0] + "^"])
        .decode()
        .strip()
    )
    if parent != PINS["failed"][0]:
        raise ValueError("non-adjacent historical repair")
    subprocess.run(
        ["git", "-C", repo, "merge-base", "--is-ancestor", PINS["repair"][0], PINS["base"][0]],
        check=True,
    )
    sources = {name: extract(repo, metamath, root / name, name) for name in PINS}
    failed, fixed = sources["failed"][1], sources["repair"][1]
    base, base_proof, _ = sources["base"]
    if fixed != base_proof or len(failed) != len(fixed):
        raise ValueError("unexpected upstream expansion")
    changed = [i for i, pair in enumerate(zip(failed, fixed, strict=True)) if pair[0] != pair[1]]
    start, end = changed[0], changed[-1] + 1
    contexts = [
        TheoremSlice.for_compressed_replay(data, TARGET, proof)
        for data, proof, _ in sources.values()
    ]
    if len({env.environment_hash for env in contexts}) != 1:
        raise ValueError(
            "target context or direct contracts changed across the historical snapshots"
        )
    env = contexts[-1]
    mandatory = Contract.from_active(
        tuple(env.hypotheses.values()), env.conclusion, env.variables, env.disjoint
    )
    short = tuple(h.label for h in mandatory.hypotheses) + (ALIAS,)
    # A valid small seed models a session without the historical answer in its checkpoint image.
    canonical = emit(base, fixed)
    short_data = emit(base, short, fixed)
    verification = {
        "repair_commit_closure": dual(root / "repair.mm", sources["repair"][0], knife, "elpred"),
        "base_compressed": dual(root / "base.mm", base, knife),
        "historical_failure_on_base": dual(root / "bad.mm", emit(base, failed), knife, TARGET),
        "historical_repair_on_base": dual(root / "fixed.mm", canonical, knife),
        "short_seed": dual(root / "short.mm", short_data, knife),
        "failure_with_seed_alias": dual(
            root / "alias-bad.mm", emit(base, failed, fixed), knife, TARGET
        ),
        "repair_with_seed_alias": dual(root / "alias-fixed.mm", emit(base, fixed, fixed), knife),
    }
    known = TheoremSlice.from_verified(
        canonical, TARGET, verified_sha256=verification["historical_repair_on_base"]["sha256"]
    )
    fresh = TheoremSlice.from_verified(
        short_data, TARGET, verified_sha256=verification["short_seed"]["sha256"]
    )
    if fresh.anchors != env.anchors or known.environment_hash != env.environment_hash:
        raise ValueError("seed frame changed")
    # The full short database retains every previously verified direct rule at its original position.
    fresh = replace(fresh, imports=MappingProxyType(dict(known.imports) | dict(fresh.imports)))
    # The wide repair submits an identical result with more unchanged labels in the patch.
    scenarios = [("short", fresh, start, end, False), ("known_repair", known, start, end, False)]
    if args.experiment != "original":
        wide_start = len(failed) * 5 // 8
        if wide_start >= start:
            raise ValueError("wide repair must preserve the historical splice")
        scenarios.extend(
            [("short_wide", fresh, wide_start, end, False), ("short_success", fresh, 0, end, True)]
        )
    miss: Proof = ()
    if args.experiment == "invalidation":
        # Deliberately change one more visible rule before both saved stacks.
        if fixed[820] != "cA":
            raise ValueError("unexpected negative-control label")
        miss = fixed[:820] + ("wcel",) + fixed[821:]
        verification["synthetic_miss_with_seed_alias"] = dual(
            root / "alias-miss.mm", emit(base, miss, fixed), knife, TARGET
        )
        scenarios.extend(
            [
                ("short_full", fresh, 0, len(failed), False),
                ("short_full_miss", fresh, 0, len(failed), False),
            ]
        )
    return {
        "schema": {
            "original": "proof-lab.historical-wzel-repair.v1",
            "placement": "proof-lab.wzel-rolling-checkpoint.v1",
            "invalidation": "proof-lab.wzel-prefix-invalidation.v1",
        }[args.experiment],
        "upstream": {key: row[2] for key, row in sources.items()},
        "patch": {
            "start": start,
            "stop": end,
            "before": failed[start:end],
            "after": fixed[start:end],
            "common_suffix": len(fixed) - end,
        },
        "environment_hash": env.environment_hash,
        "direct_rules": len(env.imports),
        "direct_rules_with_dv": sum(bool(rule.disjoint) for rule in env.imports.values()),
        "tools_sha256": {
            name: sha(path.read_bytes())
            for name, path in {
                "metamath": metamath,
                "knife": knife,
                "mmverify": Path(mmverify.__file__),
                "adapter": adapter_path,
                "extension": extension,
            }.items()
        },
        "verification": verification,
        "checkpoint_budget_words": BUDGET,
        "machine": {
            "python": sys.version,
            "platform": platform.platform(),
            "affinity": sorted(os.sched_getaffinity(0)),
        },
        "short_seed_proof": short,
        "sessions": {
            name: compare(
                seed,
                failed,
                fixed,
                boundary,
                stop,
                adapter,
                extension,
                args.reverse,
                args.experiment,
                success_only,
                miss if name == "short_full_miss" else (),
            )
            for name, seed, boundary, stop, success_only in scenarios
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("repo", "metamath", "knife", "adapter", "extension"):
        parser.add_argument(field, type=Path)
    parser.set_defaults(experiment="original")
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--rolling",
        action="store_const",
        dest="experiment",
        const="placement",
        help="compare single and rolling checkpoints on narrow repairs, wide repairs and successful submissions",
    )
    group.add_argument(
        "--compare-prefix",
        action="store_const",
        dest="experiment",
        const="invalidation",
        help="compare submitted-range and exact-prefix checkpoint invalidation",
    )
    parser.add_argument("--reverse", action="store_true", help="reverse the order of timing blocks")
    with TemporaryDirectory() as temp:
        print(json.dumps(run(parser.parse_args(), Path(temp)), indent=2, sort_keys=True))
