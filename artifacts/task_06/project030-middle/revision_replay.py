"""Replay cumulative Task 06 edits in one live Attempt per theorem on Linux."""

import argparse
import importlib
import json
import os
import platform
import subprocess
import sys
from contextlib import ExitStack, nullcontext
from dataclasses import asdict
from itertools import permutations
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from typing import Any, Literal, TypedDict

from distinct_stream import ARCHIVE, digest, encode
from parallel_stream import archived_requests, exchange
from skfd.proof.agent_handoff import Handoff
from skfd.proof.session import LocalResult
from suspended_memory import rss_window

Edit = tuple[int, int, tuple[str, ...]]
EDITED_PREFIX_WORDS = 16_384
HISTORY_LIMITS = {"resume": 1, "resume-4": 4, "resume-8": 8}


def trajectory(target: str, cases: list[dict[str, Any]], seed_proof: tuple[str, ...]) -> list[Edit]:
    designated = json.loads((ARCHIVE / "responses" / f"{target}.json").read_bytes())[
        "replace_steps"
    ]
    repairs = [case for case in cases if case["status"] == "accepted_locally"]
    offsets = [case["offset"] for case in repairs]
    if offsets != sorted(set(offsets)) or designated["start"] not in offsets:
        raise ValueError("unexpected archived sites")
    edits: list[Edit] = []
    for case in repairs:
        i = case["offset"]
        # Coordinates for the insertion refer to the shortened revision.
        edits.extend([(i, i + 1, ()), (i, i, tuple(case["steps"]))])
    for i in reversed(offsets):
        if i != designated["start"]:
            edits.append((i, i + 1, (seed_proof[i],)))
    return edits


def verdict(result: LocalResult) -> dict[str, object]:
    return {
        "revision": result.revision,
        "status": result.status,
        "diagnostic": asdict(result.diagnostic) if result.diagnostic else None,
    }


def replay_options(mode: str) -> dict[str, object]:
    if mode == "middle-prefix":
        return replay_options("edited-prefix") | {"edited_prefix_placement": "middle"}
    if mode == "edited-prefix":
        return replay_options("adaptive-8") | {"edited_prefix_words": EDITED_PREFIX_WORDS}
    if mode in ("trim-8", "trim-both-8", "segments-8", "adaptive-8"):
        trim_options: dict[str, object] = {
            "revisions": "resume",
            "history_size": 8,
            "trim_restored_tail": True,
        }
        if mode != "trim-8":
            trim_options["trim_restored_prefix"] = True
        if mode == "segments-8":
            trim_options["segmented_payload"] = True
        elif mode == "adaptive-8":
            trim_options["segmented_payload"] = "adaptive"
        return trim_options
    options: dict[str, object] = {"revisions": "seed" if mode == "seed" else "resume"}
    limit = HISTORY_LIMITS.get(mode, 1)
    if limit > 1:
        options["history_size"] = limit
    return options


def worker(args: argparse.Namespace) -> None:
    if args.scaffold_src:
        loaded = Path(sys.modules[LocalResult.__module__].__file__ or "").resolve()
        if loaded != args.scaffold_src / "skfd/proof/session.py":
            raise ValueError(f"unexpected session implementation: {loaded}")
    adapter = importlib.import_module("shared_worker")
    options = replay_options(args.mode)
    timers = adapter.ReplayTimings() if args.worker_sample == "phases" else None
    if timers is not None:
        options["timings"] = timers
    samples = []

    session = Handoff.load(args.task).workspace.session(args.target)
    context = (
        nullcontext()
        if args.mode == "python"
        else adapter.shared_replay(
            args.extension,
            {args.target: (args.fd, args.sha)},
            **options,
        )
    )
    with context:
        attempt = session.start_attempt(reuse_suffix=True)
        if attempt.check().status != "accepted_locally":
            raise ValueError("seed warmup failed")
        print("ready", flush=True)
        revision = 0
        for line in sys.stdin.buffer:
            start, stop, steps = json.loads(line)
            if args.worker_sample:
                begin = perf_counter_ns()
            revision = attempt.replace_steps(start, stop, tuple(steps), revision=revision)
            result = attempt.check()
            if args.worker_sample:
                elapsed = perf_counter_ns() - begin
                # Return cumulative counters after the stream. Replies during
                # timing have the same JSON fields and bytes in both arms.
                row = [elapsed]
                if timers is not None:
                    row.extend(
                        (
                            timers.splice_ns,
                            timers.index_ns,
                            timers.select_ns,
                            timers.encode_ns,
                            timers.kernel_ns,
                        )
                    )
                samples.append(row)
            print(
                json.dumps([verdict(result), result.checked_steps, result.reused_steps]), flush=True
            )
        attempt.commit(revision=revision)
        print(session.proof_hash, flush=True)
        if args.worker_sample:
            print(json.dumps(samples), flush=True)


class WorkerSamples(TypedDict, total=False):
    worker_ns: list[list[int]]


class Trial(WorkerSamples):
    edits: list[list[int]]
    rss_kib: dict[str, int]


def trial(
    args: argparse.Namespace,
    mode: str,
    target: str,
    edits: list[Edit],
    image: tuple[int, str],
    task: Path,
    expected: list[dict[str, object]],
    final_hash: str,
    worker_sample: Literal["control", "phases"] | None = None,
    *,
    scaffold_src: Path | None = None,
    sample_rss: bool = True,
) -> Trial:
    fd, sha = image
    cmd = [
        sys.executable,
        __file__,
        str(args.seed),
        str(args.adapter),
        str(args.extension),
        str(args.knife),
        "--mode",
        mode,
        "--task",
        str(task),
        "--target",
        target,
        "--fd",
        str(fd),
        "--sha",
        sha,
    ]
    if worker_sample:
        cmd.extend(("--worker-sample", worker_sample))
    env = None
    if scaffold_src is not None:
        cmd.extend(("--scaffold-src", str(scaffold_src)))
        paths = [
            str(scaffold_src),
            *filter(None, os.environ.get("PYTHONPATH", "").split(os.pathsep)),
        ]
        env = {**os.environ, "PYTHONPATH": os.pathsep.join(paths)}
    memory: dict[str, dict[str, int]] = {}
    worker_rows = []
    rows = []
    with subprocess.Popen(
        cmd,
        env=env,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        pass_fds=(fd,) if mode != "python" else (),
    ) as proc:
        try:
            assert proc.stdout and proc.stdin
            if proc.stdout.readline() != b"ready\n":
                raise ValueError("missing worker warmup")
            with rss_window(proc, memory if sample_rss else None, "edits"):
                for edit, reference in zip(edits, expected, strict=True):
                    request = encode(edit) + b"\n"
                    begin = perf_counter_ns()
                    reply = exchange(proc, request)
                    duration = perf_counter_ns() - begin
                    observed, checked, reused = json.loads(reply)
                    if observed != reference:
                        raise ValueError(f"{mode} {target} {edit}: {observed} != {reference}")
                    rows.append([duration, checked, reused])
            proc.stdin.close()
            if proc.stdout.readline().decode().strip() != final_hash:
                raise ValueError("committed proof mismatch")
            if worker_sample:
                samples = json.loads(proc.stdout.readline())
                previous = [0] * (5 if worker_sample == "phases" else 0)
                for sample, (round_trip, _, _) in zip(samples, rows, strict=True):
                    elapsed, *cumulative = sample
                    phases = [v - p for v, p in zip(cumulative, previous, strict=True)]
                    if min(phases, default=0) < 0 or not sum(phases) <= elapsed <= round_trip:
                        raise ValueError("phase durations exceed their enclosing request")
                    worker_rows.append([elapsed, *phases])
                    previous = cumulative
            if proc.wait(timeout=30):
                raise ValueError("worker failed after commit")
        finally:
            if proc.poll() is None:
                proc.kill()
    result: Trial = {"edits": rows, "rss_kib": memory["edits"] if sample_rss else {}}
    if worker_sample:
        result["worker_ns"] = worker_rows
    return result


def history_sample(tails: tuple[Any, ...]) -> list[int]:
    # Count objects once within the retained tuple. External owners can share
    # offsets as well. Mapped stacks and transient allocations are excluded.
    objects = {id(tails): tails}
    for tail in tails:
        for obj in (tail, tail.begin, tail.seed_begin, tail.end):
            objects[id(obj)] = obj
    return [len(tails), sum(sys.getsizeof(obj) for obj in objects.values())]


def run(args: argparse.Namespace, root: Path) -> dict[str, object]:
    adapter = importlib.import_module("shared_worker")
    if not adapter.__file__ or Path(adapter.__file__).resolve() != args.adapter.resolve():
        raise ValueError("unexpected shared checkpoint adapter")

    task = root / "task.json"
    workloads = list(archived_requests(args.seed, task))
    oracle = Handoff.load(task)
    integrated = Handoff.load(task)
    records = {}
    modes: tuple[str, ...]
    compare_trimming = args.compare_tail or args.compare_prefix or args.compare_segments
    if args.compare_segments:
        modes = ("trim-both-8", "segments-8")
        previous = json.loads((ARCHIVE / "restored-prefix.json").read_bytes())
    elif args.compare_prefix:
        modes = ("trim-8", "trim-both-8")
        previous = json.loads((ARCHIVE / "restored-tail.json").read_bytes())
    elif args.compare_tail:
        modes = ("resume-8", "trim-8")
        previous = json.loads((ARCHIVE / "bounded-history.json").read_bytes())
    elif args.compare_history:
        modes = tuple(HISTORY_LIMITS)
        previous = json.loads((ARCHIVE / "revision-replay.json").read_bytes())
    else:
        modes = ("python", "seed", "resume")
        previous = None
    profile_modes = modes if previous is not None else ("resume",)
    orders = list(permutations(modes))
    if compare_trimming:
        # Alternate arm order and retain twelve pairs for the prefix and
        # segmented comparisons so their per-revision samples are comparable.
        orders *= 6 if args.compare_prefix or args.compare_segments else 3
    with ExitStack() as stack:
        images = {
            name: stack.enter_context(adapter.checkpoint_image(oracle.workspace.session(name)))
            for name, _, _ in workloads
        }
        for name, cases, _ in workloads:
            session = oracle.workspace.session(name)
            edits = trajectory(name, cases, session.proof_tokens)
            # The reference constructs each cumulative RPN tuple from scratch and
            # replays from step zero, independently of native range composition.
            proof = session.proof_tokens
            expected = []
            for revision, (start, stop, labels) in enumerate(edits, 1):
                proof = proof[:start] + labels + proof[stop:]
                cold = session.start_attempt(reuse_prefix=False)
                cold.replace_steps(0, len(session.proof_tokens), proof, revision=0)
                result = cold.check()
                if result.status != ("rejected" if not labels else "accepted_locally"):
                    raise ValueError(f"unexpected cumulative reference outcome: {name} {revision}")
                expected.append(json.loads(encode(verdict(result) | {"revision": revision})))
                cold.rollback()
            profiles = {}
            final_session = integrated.workspace.session(name)
            encoded_labels = {}
            unchanged_in_window = []
            segment_ranges = []
            for mode in profile_modes:
                with adapter.shared_replay(args.extension, images, **replay_options(mode)):
                    attempt = final_session.start_attempt(reuse_suffix=True)
                    attempt.check()
                    rev = 0
                    samples = []
                    widths = []
                    current_proof = session.proof_tokens
                    for edit, ref in zip(edits, expected, strict=True):
                        rev = attempt.replace_steps(*edit, revision=rev)
                        if compare_trimming:
                            start, stop, labels = edit
                            current_proof = current_proof[:start] + labels + current_proof[stop:]
                            if attempt.edit.materialize() != current_proof:
                                raise ValueError("encoded splice differs from cumulative proof")
                            if mode == "segments-8":
                                parts = attempt.segments
                                restored = session.proof_tokens
                                for part in reversed(parts):
                                    restored = (
                                        restored[: part.start] + part.steps + restored[part.stop :]
                                    )
                                if restored != current_proof:
                                    raise ValueError("segmented payload differs from cold proof")
                                widths.append(sum(len(part.steps) for part in parts))
                                segment_ranges.append(
                                    [(p.start, p.stop, len(p.steps)) for p in parts]
                                )
                            else:
                                widths.append(len(attempt.edit.steps))
                            if args.compare_segments and mode == modes[0]:
                                # Each deletion in this trace is repaired by insertion at
                                # the same site on the next revision. Align the original
                                # seed by dropping the pending deletion, if any.
                                seed = session.proof_tokens
                                aligned = seed if labels else seed[:start] + seed[stop:]
                                if len(aligned) != len(current_proof):
                                    raise ValueError("unexpected edit trace length")
                                begin = attempt.edit.start
                                window = aligned[begin : begin + len(attempt.edit.steps)]
                                unchanged_in_window.append(
                                    sum(
                                        a == b
                                        for a, b in zip(window, attempt.edit.steps, strict=True)
                                    )
                                )

                        if args.compare_history:
                            samples.append(history_sample(attempt.verified_tails))
                        if json.loads(encode(verdict(attempt.check()))) != ref:
                            raise ValueError("release replay differs from reference")
                        if args.compare_history:
                            samples.append(history_sample(attempt.verified_tails))
                    if compare_trimming:
                        encoded_labels[mode] = widths
                    if args.compare_history:
                        limit = HISTORY_LIMITS[mode]
                        if max(count for count, _ in samples) > limit:
                            raise ValueError("retained history exceeded its configured limit")
                        profiles[str(limit)] = samples
                    if mode == profile_modes[-1]:
                        attempt.commit(revision=rev)
                        if final_session.proof_tokens != proof:
                            raise ValueError("release proof content mismatch")
                    else:
                        attempt.rollback()
            rounds = []
            for order in orders:
                rounds.append(
                    {
                        mode: trial(
                            args,
                            mode,
                            name,
                            edits,
                            images[name],
                            task,
                            expected,
                            final_session.proof_hash,
                        )
                        for mode in order
                    }
                )
            if previous is not None:
                control = modes[0]
                prior = previous["targets"][name]
                if (args.compare_prefix or args.compare_segments) and encoded_labels[
                    control
                ] != prior["encoded_labels"][control]:
                    raise ValueError(f"{control} payload widths differ from the archive")
                reference = prior["rounds"][0][control]["edits"]
                counts = [entry[1:] for entry in reference]
                if any([entry[1:] for entry in r[control]["edits"]] != counts for r in rounds):
                    raise ValueError(f"{control} control disagrees with archived step counts")
            if args.compare_segments:
                dense, segmented = modes
                for full, compact, unchanged in zip(
                    encoded_labels[dense],
                    encoded_labels[segmented],
                    unchanged_in_window,
                    strict=True,
                ):
                    if full - compact != unchanged:
                        raise ValueError(
                            "payload saving differs from independently counted seed labels"
                        )
                for pair in rounds:
                    if [row[1:] for row in pair[dense]["edits"]] != [
                        row[1:] for row in pair[segmented]["edits"]
                    ]:
                        raise ValueError("segmented replay changed work on the pinned trajectory")
            records[name] = {
                **(
                    {
                        "unchanged_labels_in_window": unchanged_in_window,
                        "segment_ranges": segment_ranges,
                    }
                    if args.compare_segments
                    else {}
                ),
                **({"history_samples": profiles} if args.compare_history else {}),
                **({"encoded_labels": encoded_labels} if compare_trimming else {}),
                "seed_steps": len(session.proof_tokens),
                "edits": edits,
                "expected": expected,
                "rounds": rounds,
                "final_proof_hash": final_session.proof_hash,
            }
        record = root / "verification.json"
        artifact = integrated.verify(args.knife, record, final=True)
        release = json.loads(record.read_bytes())
        archive = json.loads((ARCHIVE / "verification.json").read_bytes())
        for field in (
            "base_sha256",
            "artifact_sha256",
            "cold_rebuild_sha256",
            "audit",
            "committed_edits_sha256",
        ):
            if release[field] != archive[field]:
                raise ValueError(f"release mismatch at {field}")
        if digest(artifact) != archive["artifact_sha256"] or {
            k: v["returncode"] for k, v in release["verifiers"].items()
        } != {"mmverify": 0, "knife": 0}:
            raise ValueError("release gate failed")
    return {
        **(
            {
                "history_limits": HISTORY_LIMITS,
                "history_sample_columns": ["ranges", "retained_bytes"],
                "history_sample_order": ["after_replace", "after_check"],
                "release_history_size": HISTORY_LIMITS[profile_modes[-1]],
            }
            if args.compare_history
            else {}
        ),
        **({"history_size": 8, "release_mode": profile_modes[-1]} if compare_trimming else {}),
        "targets": records,
        "release": release,
        "seed_sha256": digest(args.seed.read_bytes()),
        "archive_sha256": digest((ARCHIVE / "distinct-stream.json").read_bytes()),
        "adapter_sha256": digest(args.adapter.read_bytes()),
        "extension_sha256": digest(args.extension.read_bytes()),
        "affinity": sorted(os.sched_getaffinity(0)),
        "python": sys.version,
        "platform": platform.platform(),
        "edit_columns": ["round_trip_ns", "checked_steps", "reused_steps"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("seed", "adapter", "extension", "knife"):
        parser.add_argument(arg, type=Path)
    comparisons = parser.add_mutually_exclusive_group()
    comparisons.add_argument(
        "--compare-history",
        action="store_true",
        help="compare one, four and eight retained checkpoint ranges",
    )
    comparisons.add_argument(
        "--compare-tail",
        action="store_true",
        help="compare eight ranges with and without restored-tail trimming",
    )
    comparisons.add_argument(
        "--compare-prefix",
        action="store_true",
        help="compare tail-only and tail-plus-prefix trimming with eight checkpoint ranges",
    )
    comparisons.add_argument(
        "--compare-segments",
        action="store_true",
        help="compare a trimmed interval with seed-coordinate segments at eight ranges",
    )
    parser.add_argument(
        "--mode",
        choices=(
            "python",
            "seed",
            *HISTORY_LIMITS,
            "trim-8",
            "trim-both-8",
            "segments-8",
            "adaptive-8",
            "edited-prefix",
            "middle-prefix",
        ),
    )
    parser.add_argument("--scaffold-src", type=Path)
    parser.add_argument("--worker-sample", choices=("control", "phases"))
    parser.add_argument("--task", type=Path)
    parser.add_argument("--target")
    parser.add_argument("--fd", type=int)
    parser.add_argument("--sha")
    args = parser.parse_args()
    sys.path.insert(0, str(args.adapter.resolve().parent))
    if args.mode:
        worker(args)
    else:
        with TemporaryDirectory() as tmp:
            print(json.dumps(run(args, Path(tmp)), indent=2))
