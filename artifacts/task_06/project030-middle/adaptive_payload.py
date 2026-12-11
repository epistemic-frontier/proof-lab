"""Time three resident Project 030 transports on identical cumulative edit streams."""

import argparse
import importlib
import json
import os
import platform
import sys
from itertools import permutations
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from typing import Any, Literal

from distinct_stream import ARCHIVE, digest, encode
from parallel_stream import archived_requests
from payload_crossover import HELPER, controlled_seed
from revision_replay import Edit, replay_options, trajectory, trial, verdict
from skfd.proof import session as session_module
from skfd.proof.agent_handoff import Handoff
from splice_cost import compare_workers, parity_control_trials, trace_tail_calls

ARMS = ("trim-both-8", "segments-8", "adaptive-8")
THRESHOLD = 512


def mixed_edits(seed: tuple[str, ...], sites: list[int]) -> tuple[list[Edit], list[int], list[str]]:
    # Retain 31 nearby insertions. The final site moves independently in the
    # unchanged seed. Each requested range uses the current proof coordinates.
    cluster = sites[:-1]
    anchor = cluster[0]
    if len(cluster) != 31 or sites[-1] != anchor + 32:
        raise ValueError("expected the archived 32-site dense layout")
    edits: list[Edit] = []
    gaps = []
    statuses = []

    def add(
        start: int, stop: int, labels: tuple[str, ...], gap: int, *, reject: bool = False
    ) -> None:
        edits.append((start, stop, labels))
        gaps.append(gap)
        statuses.append("rejected" if reject else "accepted_locally")

    for i, site in enumerate(cluster):
        add(site + i, site + i, (HELPER,), site - anchor)
    dense_gap = cluster[-1] - anchor
    for gap in (32, 8192, 128, 2048):
        pos = anchor + gap + len(cluster)
        add(pos, pos, (HELPER,), gap)
        add(pos, pos + 1, ("p030-missing",), gap, reject=True)
        add(pos, pos + 1, (HELPER,), gap)
        add(pos, pos + 1, (), dense_gap)
    # Move one identity across the same seed label and back. This changes the
    # saved width from 511 to 512 and back in single requests.
    pos = anchor + 511 + len(cluster)
    token = seed[anchor + 511]
    add(pos, pos, (HELPER,), 511)
    for _ in range(4):
        add(pos, pos + 2, (token, HELPER), 512)
        add(pos, pos + 2, (HELPER, token), 511)
    add(pos, pos + 1, (), dense_gap)
    last = sites[-1] + len(cluster)
    add(last, last, (HELPER,), 32)
    return edits, gaps, statuses


def profile_trials(
    args: argparse.Namespace,
    name: str,
    edits: list[Edit],
    image: tuple[int, str],
    task: Path,
    expected: list[dict[str, object]],
    proof_hash: str,
    counts: list[list[int]],
) -> list[dict[str, list[list[int]]]]:
    order: tuple[Literal["control", "phases"], ...] = ("control", "phases")
    rounds = []
    for index in range(12):
        samples: dict[str, list[list[int]]] = {}
        for sample in order if index % 2 == 0 else order[::-1]:
            observed = trial(
                args, "adaptive-8", name, edits, image, task, expected, proof_hash, sample
            )
            if [row[1:] for row in observed["edits"]] != counts:
                raise ValueError(f"{sample} {name}: profiling changed replay work")
            samples[sample] = [
                [row[0], *worker]
                for row, worker in zip(observed["edits"], observed["worker_ns"], strict=True)
            ]
        rounds.append(samples)
    return rounds


def compare(
    args: argparse.Namespace,
    task: Path,
    name: str,
    edits: list[Edit],
    gaps: list[int],
    statuses: list[str],
    integrated: Handoff,
    adapter: Any,
    *,
    measure_workers: bool = True,
) -> dict[str, Any]:
    session = Handoff.load(task).workspace.session(name)
    seed = session.proof_tokens
    proof = seed
    expected = []
    for revision, ((start, stop, tokens), status) in enumerate(
        zip(edits, statuses, strict=True), 1
    ):
        proof = proof[:start] + tokens + proof[stop:]
        cold = session.start_attempt(reuse_prefix=False)
        cold.replace_steps(0, len(seed), proof, revision=0)
        result = cold.check()
        if result.status != status:
            raise ValueError(f"{name} revision {revision}: unexpected cold verdict")
        expected.append(json.loads(encode(verdict(result) | {"revision": revision})))
        cold.rollback()

    final = integrated.workspace.session(name)
    counts = []
    widths = []
    routes = []
    with adapter.checkpoint_image(session) as image:
        with adapter.shared_replay(args.extension, {name: image}, **replay_options(ARMS[2])):
            attempt = final.start_attempt(reuse_suffix=True)
            if attempt.check().status != "accepted_locally":
                raise ValueError("seed warmup failed")
            current = seed
            revision = 0
            for edit, gap, reference in zip(edits, gaps, expected, strict=True):
                start, stop, tokens = edit
                current = current[:start] + tokens + current[stop:]
                revision = attempt.replace_steps(*edit, revision=revision)
                result = attempt.check()
                dense = len(attempt.edit.steps)
                compact = sum(len(p.steps) for p in attempt.segments)
                if dense - compact != gap or attempt.uses_segmented_payload != (gap >= THRESHOLD):
                    raise ValueError(f"{name} revision {revision}: unexpected payload selection")
                if (
                    attempt.edit.materialize() != current
                    or json.loads(encode(verdict(result))) != reference
                ):
                    raise ValueError(f"{name} revision {revision}: adaptive replay differs")
                counts.append([result.checked_steps, result.reused_steps])
                widths.append([dense, compact, len(attempt.segments)])
                routes.append("segmented" if attempt.uses_segmented_payload else "contiguous")
            attempt.commit(revision=revision)
            if final.proof_tokens != proof:
                raise ValueError("committed proof mismatch")

        if args.profile_transport or args.splice_baseline or args.parity_controls:
            data: dict[str, Any] = {
                "edits": edits,
                "expected": expected,
                "checked_reused": counts,
                "payload_widths": widths,
                "adaptive_routes": routes,
                "final_proof_hash": final.proof_hash,
            }
            if not measure_workers:
                return data
            if args.parity_controls:
                data["tail_calls"] = trace_tail_calls(seed, edits, adapter)
                data["control_rounds"] = parity_control_trials(
                    args, name, edits, image, task, expected, final.proof_hash, counts
                )
            elif args.splice_baseline:
                data.update(
                    compare_workers(
                        args, seed, name, edits, image, task, expected, final.proof_hash, counts
                    )
                )
            else:
                data["profile_rounds"] = profile_trials(
                    args, name, edits, image, task, expected, final.proof_hash, counts
                )
            return data

        rounds = []
        for order in list(permutations(ARMS)) * 2:
            samples = {}
            for arm in order:
                observed = trial(args, arm, name, edits, image, task, expected, final.proof_hash)
                rows = observed["edits"]
                if [row[1:] for row in rows] != counts:
                    raise ValueError(f"{arm} {name}: replay work changed")
                samples[arm] = [row[0] for row in rows]
            rounds.append(samples)
    totals = {arm: [sum(r[arm]) for r in rounds] for arm in ARMS}
    return {
        "edits": edits,
        "expected": expected,
        "checked_reused": counts,
        "payload_widths": widths,
        "adaptive_routes": routes,
        "final_proof_hash": final.proof_hash,
        "round_trip_ns": rounds,
        "median_stream_ns": {arm: median(times) for arm, times in totals.items()},
        "paired_adaptive_saving_ns": {
            arm: median(t - a for t, a in zip(totals[arm], totals[ARMS[2]], strict=True))
            for arm in ARMS[:2]
        },
        "adaptive_round_wins": {
            arm: sum(a < t for t, a in zip(totals[arm], totals[ARMS[2]], strict=True))
            for arm in ARMS[:2]
        },
    }


def run(args: argparse.Namespace, root: Path) -> dict[str, Any]:
    adapter = importlib.import_module("shared_worker")
    if not adapter.__file__ or Path(adapter.__file__).resolve() != args.adapter.resolve():
        raise ValueError("unexpected adapter")
    session_hashes = {}
    scalar_src = args.splice_baseline or args.parity_controls
    if scalar_src:
        session_hashes = {
            "scalar": digest((scalar_src / "skfd/proof/session.py").read_bytes()),
            "block": digest(Path(session_module.__file__).read_bytes()),
        }
        if (
            session_hashes["scalar"]
            != "ba28bc0995355d448c002424d650746ffe7e66bdc65705443a9778f91f50ae1f"
        ):
            raise ValueError("expected the scalar source from ProofScaffold 451a353")
        if session_hashes["block"] == session_hashes["scalar"]:
            raise ValueError("candidate still uses the baseline session module")
    original_task = root / "original.json"
    cases = {n: c for n, c, _ in archived_requests(args.seed, original_task)}
    old = json.loads((ARCHIVE / "segmented-payload.json").read_bytes())
    grid = json.loads((ARCHIVE / "payload-crossover.json").read_bytes())
    prior_adaptive = (
        json.loads((ARCHIVE / "adaptive-payload.json").read_bytes())
        if args.profile_transport or scalar_src
        else None
    )
    manifest = json.loads(original_task.read_bytes())
    fixture = root / "controlled.mm"
    fixture.write_bytes(controlled_seed(args.seed.read_bytes()))
    fixture_sha = digest(fixture.read_bytes())
    if fixture_sha != grid["base_verification"]["artifact_sha256"]:
        raise ValueError("controlled base differs from the verified crossover seed")
    manifest.update(
        base=str(fixture), base_sha256=fixture_sha, targets={n: [HELPER] for n in cases}
    )
    del manifest["proof_windows"]
    mixed_task = root / "mixed.json"
    mixed_task.write_bytes(encode(manifest))
    streams = {}
    workloads = [("mixed", mixed_task)]
    if not args.parity_controls:
        workloads.append(("archived", original_task))
    for kind, task in workloads:
        integrated = Handoff.load(task)
        targets = {}
        for name in cases:
            seed = integrated.workspace.session(name).proof_tokens
            prior = old["targets"][name]
            if kind == "mixed":
                edits, gaps, statuses = mixed_edits(
                    seed, grid["targets"][name]["32/32"]["seed_sites"]
                )
            else:
                edits = trajectory(name, cases[name], seed)
                gaps = prior["unchanged_labels_in_window"]
                statuses = [r["status"] for r in prior["expected"]]
            data = compare(
                args,
                task,
                name,
                edits,
                gaps,
                statuses,
                integrated,
                adapter,
                measure_workers=not args.parity_controls or name == "dc_parity_table",
            )
            if kind == "archived" and (
                data["expected"] != prior["expected"]
                or data["checked_reused"] != [e[1:] for e in prior["rounds"][0][ARMS[0]]["edits"]]
                or data["final_proof_hash"] != prior["final_proof_hash"]
            ):
                raise ValueError("archived trajectory diverged")
            if prior_adaptive is not None:
                baseline = prior_adaptive["streams"][kind]["targets"][name]
                for field in (
                    "edits",
                    "expected",
                    "checked_reused",
                    "payload_widths",
                    "adaptive_routes",
                    "final_proof_hash",
                ):
                    if encode(data[field]) != encode(baseline[field]):
                        raise ValueError(f"{kind} {name}: archived {field} differs")
            targets[name] = data
        record = root / "verification.json"
        artifact = integrated.verify(args.knife, record, final=True)
        receipt = json.loads(record.read_bytes())
        ref = grid["layout_verification"]["32/32"] if kind == "mixed" else old["release"]
        for field in (
            "artifact_sha256",
            "cold_rebuild_sha256",
            "committed_edits_sha256",
            "base_sha256",
            "audit",
        ):
            if receipt[field] != ref[field]:
                raise ValueError(f"{kind} release differs on {field}")
        if digest(artifact) != ref["artifact_sha256"] or {
            k: v["returncode"] for k, v in receipt["verifiers"].items()
        } != {"mmverify": 0, "knife": 0}:
            raise ValueError("release gate failed")
        streams[kind] = {"targets": targets, "verification": receipt}
    metadata: dict[str, Any]
    if args.parity_controls:
        prior_files = ["splice-cost.json", "splice-cost-repeat.json"]
        prior_extensions = set()
        for filename in prior_files:
            old_splice = json.loads((ARCHIVE / filename).read_bytes())
            prior_extensions.add(old_splice["extension_sha256"])
            if (
                old_splice["session_sha256"] != session_hashes
                or old_splice["adapter_sha256"] != digest(args.adapter.read_bytes())
                or old_splice["reference_sha256"]
                != digest((ARCHIVE / "adaptive-payload.json").read_bytes())
            ):
                raise ValueError(f"comparison inputs differ from {filename}")
        metadata = {
            "schema": "proof-lab.parity-splice-controls.v1",
            "target": "dc_parity_table",
            "session_sha256": session_hashes,
            "extension_matches_prior": prior_extensions == {digest(args.extension.read_bytes())},
            "tail_call_columns": ["comparable_labels", "restored_labels"],
            "prior_cohort_sha256": {f: digest((ARCHIVE / f).read_bytes()) for f in prior_files},
            "phase_columns_ns": [
                "round_trip",
                "worker",
                "splice",
                "index",
                "select",
                "encode",
                "kernel",
            ],
        }
    elif args.splice_baseline:
        metadata = {
            "schema": "proof-lab.splice-cost.v1",
            "first_arm_by_round": ["scalar", "block"] * 6,
            "session_sha256": session_hashes,
        }
    elif args.profile_transport:
        metadata = {
            "schema": "proof-lab.adaptive-transport-profile.v1",
            "arms": ["adaptive-8"],
            "first_arm_by_round": ["control", "phases"] * 6,
            "sample_columns": [
                "round_trip_ns",
                "worker_ns",
                "splice_ns",
                "index_ns",
                "select_ns",
                "encode_ns",
                "kernel_ns",
            ],
        }
    else:
        metadata = {
            "schema": "proof-lab.adaptive-payload.v1",
            "arms": ARMS,
            "round_orders": list(permutations(ARMS)) * 2,
        }
    if prior_adaptive is not None:
        metadata["reference_sha256"] = digest((ARCHIVE / "adaptive-payload.json").read_bytes())
    return {
        **metadata,
        "threshold": THRESHOLD,
        "width_columns": ["contiguous_labels", "segment_literals", "segments"],
        "streams": streams,
        "python": sys.version,
        "platform": platform.platform(),
        "affinity": sorted(os.sched_getaffinity(0)),
        "adapter_sha256": digest(args.adapter.read_bytes()),
        "extension_sha256": digest(args.extension.read_bytes()),
        "inputs_sha256": {
            f: digest((ARCHIVE / f).read_bytes())
            for f in ("payload-crossover.json", "segmented-payload.json")
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("seed", "adapter", "extension", "knife"):
        parser.add_argument(arg, type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--parity-controls",
        type=Path,
        metavar="SCALAR_SRC",
        help="replay controlled parity with scalar and two identical block workers",
    )
    group.add_argument(
        "--splice-baseline", type=Path, help="compare against the 451a353 src directory"
    )
    group.add_argument(
        "--profile-transport",
        action="store_true",
        help="pair the adaptive worker with and without internal phase clocks",
    )
    args = parser.parse_args()
    sys.path.insert(0, str(args.adapter.resolve().parent))
    with TemporaryDirectory() as temp:
        print(json.dumps(run(args, Path(temp)), indent=2))
