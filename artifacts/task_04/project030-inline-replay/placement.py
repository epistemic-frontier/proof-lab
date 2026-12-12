"""Compare midpoint and last-step snapshots at three edit locations in real inline proofs."""

from __future__ import annotations

import argparse
import importlib
import json
import os
import platform
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from inline_replay import HERE, TARGETS, integrate, prepare, reference, trajectory
from distinct_stream import digest, encode
from revision_replay import EDITED_PREFIX_WORDS, Edit, replay_options, trial
from skfd.proof.agent_handoff import Handoff

POSITIONS = ("quarter", "three-quarters", "last")
MODES = {"off": "adaptive-8", "last": "edited-prefix", "middle": "middle-prefix"}
# Every worker occupies each slot once and follows every other worker once per cycle.
ORDERS = (
    ("off", "last", "middle_repeat", "middle"),
    ("last", "middle", "off", "middle_repeat"),
    ("middle", "middle_repeat", "last", "off"),
    ("middle_repeat", "off", "middle", "last"),
)


def move_fault(edits: list[Edit], position: str) -> tuple[list[Edit], list[dict[str, object]]]:
    result = edits.copy()
    sites = []
    for j in range(0, len(edits), 4):
        start, _, labels = edits[j]
        size = len(labels)
        offset = {"quarter": size // 4, "three-quarters": 3 * size // 4, "last": size - 1}[position]
        original = labels[offset]
        # Change a single visible label. The first failing consumer can be later.
        replacement = "wps" if original == "wph" else "wph"
        index = start + offset
        result[j + 1] = (index, index + 1, (replacement,))
        result[j + 2] = (index, index + 1, (original,))
        sites.append(
            {
                "inline_start": start,
                "inserted": size,
                "offset": offset,
                "original": original,
                "replacement": replacement,
            }
        )
    return result, sites


def measure(
    args: argparse.Namespace,
    task: Path,
    name: str,
    image: tuple[int, str],
    edits: list[Edit],
    expected: list[dict[str, object]],
    proof_hash: str,
    work: dict[str, list[list[int]]],
) -> list[dict[str, object]]:
    rounds: list[dict[str, object]] = []
    cycle = ORDERS[::-1] if args.reverse else ORDERS
    for order in cycle + cycle[::-1]:
        samples = {}
        for arm in order:
            route = arm.removesuffix("_repeat")
            result = trial(
                args, MODES[route], name, edits, image, task, expected, proof_hash, sample_rss=False
            )
            if [row[1:] for row in result["edits"]] != work[route]:
                raise ValueError(f"{name} {arm}: replay work differs from untimed integration")
            samples[arm] = [row[0] for row in result["edits"]]
        rounds.append({"order": order, "rtt_ns": samples})
    return rounds


def run(args: argparse.Namespace, root: Path) -> dict[str, Any]:
    sys.path.insert(0, str(args.adapter.resolve().parent))
    adapter = importlib.import_module("shared_worker")
    if Path(adapter.__file__ or "").resolve() != args.adapter.resolve():
        raise ValueError("unexpected shared worker")
    archive_path = HERE / "edited-prefix-first.json"
    archive = json.loads(archive_path.read_bytes())
    task, callees = prepare(args, root)
    seed_record = root / "seed-verification.json"
    if Handoff.load(task).verify(args.knife, seed_record, final=True) != args.seed.read_bytes():
        raise ValueError("seed changed during verification")

    streams = {}
    for position in POSITIONS[::-1] if args.reverse else POSITIONS:
        workspaces = {arm: Handoff.load(task) for arm in MODES}
        targets = {}
        for name, lemma in TARGETS.items():
            session = workspaces["off"].workspace.session(name)
            original, actions, _ = trajectory(session, callees.session(lemma), lemma)
            edits, sites = move_fault(original, position)
            expected, proof = reference(session, edits, actions)
            prior = archive["targets"][name]
            if position == "last" and (
                digest(encode(edits)) != prior["edits_sha256"] or expected != prior["expected"]
            ):
                raise ValueError(
                    "last-step control diverged from the archived edits or diagnostics"
                )
            work = {}
            traces = {}
            with adapter.checkpoint_image(session) as image:
                if image[1] != prior["image_sha256"]:
                    raise ValueError("seed checkpoint image changed")
                for arm, handoff in workspaces.items():
                    trace: list[list[int | None]] = []
                    with adapter.shared_replay(
                        args.extension, {name: image}, **replay_options(MODES[arm])
                    ):
                        work[arm] = integrate(
                            handoff.workspace.session(name),
                            edits,
                            expected,
                            proof,
                            None if arm == "off" else trace,
                        )
                    if arm != "off":
                        traces[arm] = trace
                if session.proof_hash != prior["final_proof_hash"]:
                    raise ValueError("final proof differs from the archive")
                if position == "last" and (
                    work["off"] != prior["checked_reused"]["mapped"]
                    or work["last"] != prior["checked_reused"]["prefix"]
                    or traces["last"] != prior["prefix_trace"]
                ):
                    raise ValueError("archived checkpoint work differs")
                # The hats proof is checked and integrated in each route; its tiny
                # insertion falls below the capture threshold at all three positions.
                rounds = (
                    []
                    if name == "five_hat_conclusion"
                    else measure(args, task, name, image, edits, expected, session.proof_hash, work)
                )
            targets[name] = {
                "sites": sites,
                "actions": actions,
                "edits_sha256": digest(encode(edits)),
                "expected": expected,
                "checked_reused": work,
                "prefix_trace": traces,
                "image_sha256": image[1],
                "final_proof_hash": session.proof_hash,
                "rounds": rounds,
            }

        receipts = {}
        for arm, handoff in workspaces.items():
            path = root / f"{position}-{arm}.json"
            artifact = handoff.verify(args.knife, path, final=True)
            receipts[arm] = json.loads(path.read_bytes())
            archived_receipt = archive["verification"]["mapped"]
            if digest(artifact) != archived_receipt["artifact_sha256"] or any(
                receipts[arm][k] != archived_receipt[k]
                for k in ("base_sha256", "cold_rebuild_sha256", "committed_edits_sha256", "audit")
            ):
                raise ValueError(f"{position} {arm}: release differs from the archive")
        streams[position] = {"targets": targets, "verification": receipts}
    return {
        "schema": "proof-lab.checkpoint-placement.v1",
        "streams": streams,
        "reverse": args.reverse,
        "prefix_word_budget": EDITED_PREFIX_WORDS,
        "prefix_trace_columns": archive["prefix_trace_columns"],
        "archive_sha256": digest(archive_path.read_bytes()),
        "seed_verification": json.loads(seed_record.read_bytes()),
        "python": sys.version,
        "platform": platform.platform(),
        "affinity": sorted(os.sched_getaffinity(0)),
        "adapter_sha256": digest(args.adapter.read_bytes()),
        "extension_sha256": digest(args.extension.read_bytes()),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("seed", "adapter", "extension", "knife"):
        parser.add_argument(field, type=Path)
    parser.add_argument(
        "--reverse", action="store_true", help="reverse position and block order in a fresh cohort"
    )
    with TemporaryDirectory() as temp:
        print(json.dumps(run(parser.parse_args(), Path(temp)), indent=2))
