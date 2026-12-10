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
from typing import Any, TypedDict

from distinct_stream import ARCHIVE, digest, encode
from parallel_stream import archived_requests, exchange
from skfd.proof.agent_handoff import Handoff
from skfd.proof.session import LocalResult
from suspended_memory import rss_window

Edit = tuple[int, int, tuple[str, ...]]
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


def worker(args: argparse.Namespace) -> None:
    shared_replay = importlib.import_module("shared_worker").shared_replay

    session = Handoff.load(args.task).workspace.session(args.target)
    limit = HISTORY_LIMITS.get(args.mode, 1)
    context = (
        nullcontext()
        if args.mode == "python"
        else shared_replay(
            args.extension,
            {args.target: (args.fd, args.sha)},
            revisions="resume" if args.mode in HISTORY_LIMITS else args.mode,
            **({"history_size": limit} if limit > 1 else {}),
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
            revision = attempt.replace_steps(start, stop, tuple(steps), revision=revision)
            result = attempt.check()
            print(
                json.dumps([verdict(result), result.checked_steps, result.reused_steps]), flush=True
            )
        attempt.commit(revision=revision)
        print(session.proof_hash, flush=True)


class Trial(TypedDict):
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
    memory: dict[str, dict[str, int]] = {}
    rows = []
    with subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        pass_fds=(fd,) if mode != "python" else (),
    ) as proc:
        try:
            assert proc.stdout and proc.stdin
            if proc.stdout.readline() != b"ready\n":
                raise ValueError("missing worker warmup")
            with rss_window(proc, memory, "edits"):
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
            if proc.stdout.readline().decode().strip() != final_hash or proc.wait(timeout=30):
                raise ValueError("committed proof mismatch")
        finally:
            if proc.poll() is None:
                proc.kill()
    return {"edits": rows, "rss_kib": memory["edits"]}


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
    modes = tuple(HISTORY_LIMITS) if args.compare_history else ("python", "seed", "resume")
    limits = tuple(HISTORY_LIMITS.values()) if args.compare_history else (1,)
    previous = (
        json.loads((ARCHIVE / "revision-replay.json").read_bytes())
        if args.compare_history
        else None
    )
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
            for limit in limits:
                options = {"history_size": limit} if args.compare_history else {}
                with adapter.shared_replay(args.extension, images, revisions="resume", **options):
                    attempt = final_session.start_attempt(reuse_suffix=True)
                    attempt.check()
                    rev = 0
                    samples = []
                    for edit, ref in zip(edits, expected, strict=True):
                        rev = attempt.replace_steps(*edit, revision=rev)
                        if args.compare_history:
                            samples.append(history_sample(attempt.verified_tails))
                        if json.loads(encode(verdict(attempt.check()))) != ref:
                            raise ValueError("release replay differs from reference")
                        if args.compare_history:
                            samples.append(history_sample(attempt.verified_tails))
                    if args.compare_history:
                        if max(count for count, _ in samples) > limit:
                            raise ValueError("retained history exceeded its configured limit")
                        profiles[str(limit)] = samples
                    if limit == limits[-1]:
                        attempt.commit(revision=rev)
                        if final_session.proof_tokens != proof:
                            raise ValueError("release proof content mismatch")
                    else:
                        attempt.rollback()
            rounds = []
            for order in permutations(modes):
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
                reference = previous["targets"][name]["rounds"][0]["resume"]["edits"]
                counts = [entry[1:] for entry in reference]
                if any([entry[1:] for entry in r["resume"]["edits"]] != counts for r in rounds):
                    raise ValueError("single-range control disagrees with archived step counts")
            records[name] = {
                **({"history_samples": profiles} if args.compare_history else {}),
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
                "release_history_size": limits[-1],
            }
            if args.compare_history
            else {}
        ),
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
    parser.add_argument(
        "--compare-history",
        action="store_true",
        help="compare one, four and eight retained checkpoint ranges",
    )
    parser.add_argument("--mode", choices=("python", "seed", *HISTORY_LIMITS))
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
