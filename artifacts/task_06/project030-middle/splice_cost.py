"""Isolate the largest restored tail and compare full resident workers on the same edits."""

from __future__ import annotations

import argparse
from pathlib import Path
from time import perf_counter_ns
from typing import Any

from revision_replay import Edit, trial
from skfd.proof import session
from skfd.proof.session import _ProofSplice


def compose(before: _ProofSplice, edit: Edit) -> _ProofSplice:
    start, stop, labels = edit
    if before.start == before.stop and not before.steps:
        return _ProofSplice(before.base, start, stop, labels)
    return before.replaced(start, stop, labels)


def scalar_ends(raw: _ProofSplice) -> tuple[int, int]:
    # The original 451a353 loop, with the final tuple construction timed separately.
    stop = raw.stop
    count = len(raw.steps)
    while stop > raw.start and count and raw.base[stop - 1] == raw.steps[count - 1]:
        stop -= 1
        count -= 1
    return stop, count


def measure_restoration(seed: tuple[str, ...], edits: list[Edit]) -> dict[str, Any]:
    state = _ProofSplice(seed, 0, 0, ())
    largest = 0
    for rev, edit in enumerate(edits, 1):
        raw = compose(state, edit)
        stop, count = scalar_ends(raw)
        trimmed = raw.trim_seed_tail()
        if (trimmed.stop, trimmed.steps) != (stop, raw.steps[:count]):
            raise ValueError(f"tail boundary differs at revision {rev}")
        restored = raw.stop - stop
        if restored > largest:
            largest = restored
            selected = (rev, state, edit)
        state = trimmed.trim_seed_prefix()
    if not largest:
        raise ValueError("expected a restored tail in this stream")

    revision, before, patch = selected
    samples = []
    for _ in range(25):
        start = perf_counter_ns()
        raw = compose(before, patch)
        composed = perf_counter_ns()
        stop, count = scalar_ends(raw)
        scanned = perf_counter_ns()
        tail = _ProofSplice(raw.base, raw.start, stop, raw.steps[:count])
        copied = perf_counter_ns()
        tail.trim_seed_prefix()
        end = perf_counter_ns()
        samples.append([composed - start, scanned - composed, copied - scanned, end - copied])
        # Release temporaries outside the measured interval for the next warm sample.
        del raw, tail
    return {
        "revision": revision,
        "restored_labels": largest,
        "retained_labels_after_tail": count,
        "phase_columns_ns": ["compose", "scalar_tail_scan", "retained_tuple", "prefix_trim"],
        "phase_samples_ns": samples[1:],
    }


def compare_workers(
    args: argparse.Namespace,
    seed: tuple[str, ...],
    name: str,
    edits: list[Edit],
    image: tuple[int, str],
    task: Path,
    expected: list[dict[str, object]],
    proof_hash: str,
    counts: list[list[int]],
) -> dict[str, Any]:
    roots = {
        "scalar": args.splice_baseline.resolve(),
        "block": Path(session.__file__).resolve().parents[2],
    }
    rounds = []
    for index in range(12):
        samples = {}
        for arm in roots if index % 2 == 0 else reversed(roots):
            observed = trial(
                args,
                "adaptive-8",
                name,
                edits,
                image,
                task,
                expected,
                proof_hash,
                scaffold_src=roots[arm],
            )
            if [row[1:] for row in observed["edits"]] != counts:
                raise ValueError(f"{arm} {name}: replay work changed")
            samples[arm] = [row[0] for row in observed["edits"]]
        rounds.append(samples)
    return {"restoration": measure_restoration(seed, edits), "round_trip_ns": rounds}
