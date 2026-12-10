"""Replay Task 06 with private or shared read-only packed checkpoints on Linux."""

import argparse
import importlib
import json
import os
import platform
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from itertools import permutations
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from typing import Any

from distinct_stream import ARCHIVE, digest
from parallel_stream import archived_requests, exchange, validate
from skfd.proof.agent_handoff import Handoff


def resident(pid: int) -> dict[str, int]:
    root = Path(f"/proc/{pid}")
    total = (root / "smaps_rollup").read_text()
    areas = re.split(r"(?m)(?=^[0-9a-f]+-[0-9a-f]+ )", (root / "smaps").read_text())

    def pss(text: str) -> int:
        return int(re.findall(r"^Pss:\s+(\d+) kB$", text, re.M)[0])

    return {
        "pss_kib": pss(total),
        "image_pss_kib": sum(
            pss(area) for area in areas if "/memfd:skfd-030-checkpoints" in area.partition("\n")[0]
        ),
    }


def trial(
    cmd: list[str],
    fds: tuple[int, ...],
    count: int,
    target: str,
    cases: list[dict[str, Any]],
    requests: list[bytes],
) -> dict[str, object]:
    with ExitStack() as cleanup, ThreadPoolExecutor(max_workers=count) as pool:
        loading = perf_counter_ns()
        workers = [
            cleanup.enter_context(
                subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, pass_fds=fds)
            )
            for _ in range(count)
        ]
        try:
            for reply in pool.map(lambda p: exchange(p, b"{}\n"), workers):
                if json.loads(reply)["status"] != "invalid_response":
                    raise ValueError("warmup failed")
            warmup_ns = perf_counter_ns() - loading
            ready = [resident(p.pid) for p in workers]

            def shard(worker_index: int) -> list[tuple[int, int, bytes]]:
                rows = []
                for i, request in enumerate(requests):
                    if (i // 2) % count == worker_index:
                        start = perf_counter_ns()
                        reply = exchange(workers[worker_index], request)
                        rows.append((i, perf_counter_ns() - start, reply))
                return rows

            start = perf_counter_ns()
            rows = sorted(row for group in pool.map(shard, range(count)) for row in group)
            elapsed = perf_counter_ns() - start
            validate(target, cases, {i: reply for i, _, reply in rows})
            done = [resident(p.pid) for p in workers]
            for proc in workers:
                assert proc.stdin
                proc.stdin.close()
                if proc.wait(timeout=30):
                    raise ValueError("worker failed")
        finally:
            for proc in workers:
                if proc.poll() is None:
                    proc.kill()
    return {
        "warmup_ns": warmup_ns,
        "ready": ready,
        "done": done,
        "round_trip_ns": [ns for _, ns, _ in rows],
        "batch_ns": elapsed,
    }


def run(
    seed: Path, adapter: Path, extension: Path, knife: Path, root: Path, legacy: Path | None = None
) -> dict[str, object]:
    legacy_sha = digest(legacy.read_bytes()) if legacy is not None else None
    if (
        legacy is not None
        and legacy_sha != "8193ab90b4e6651085a34dbd5195790088e5eafaf383be191880168ff1563009"
    ):
        raise ValueError("expected the shared_worker.py adapter from ProofScaffold 68e20d7")
    sys.path.insert(0, str(adapter.parent))
    prepare = importlib.import_module("shared_worker").checkpoint_image
    task = root / "task.json"
    results = {}
    with ExitStack() as images:
        extra, descriptors = [], []
        for target, cases, requests in archived_requests(seed, task):
            start = perf_counter_ns()
            fd, sha = images.enter_context(prepare(Handoff.load(task).workspace.session(target)))
            prepare_ns = perf_counter_ns() - start
            size = os.fstat(fd).st_size
            image_args = ["--image", target, str(fd), sha]
            extra.extend(image_args)
            descriptors.append(fd)
            arms = {
                "python": [sys.executable, "-m", "skfd.proof.agent_handoff"],
                "private": [
                    sys.executable,
                    str(adapter),
                    "--extension",
                    str(extension),
                    "--private",
                    *image_args,
                ],
                "shared": [
                    sys.executable,
                    str(adapter),
                    "--extension",
                    str(extension),
                    *image_args,
                ],
            }
            if legacy is None:
                orders = list(permutations(arms))
            else:
                flags = ["--extension", str(extension), *image_args]
                arms = {
                    "python": arms["python"],
                    "v2": [sys.executable, str(legacy), *flags],
                    "eager": [sys.executable, str(adapter), "--eager", *flags],
                    "splice": arms["shared"],
                }
                # Four sequences balance position and each directed predecessor pair.
                names = list(arms)
                orders = [
                    tuple(names[(index + shift) % 4] for index in (0, 1, 3, 2))
                    for shift in range(4)
                ]
            counts = {}
            for count in (1, 4):
                rounds = []
                for run_order in orders:
                    row = {}
                    for mode in run_order:
                        cmd = arms[mode] + ["check-stream", str(task), target, "--reuse-suffix"]
                        row[mode] = trial(
                            cmd, () if mode == "python" else (fd,), count, target, cases, requests
                        )
                    rounds.append(row)
                counts[str(count)] = rounds
            results[target] = {
                "image_bytes": size,
                "image_sha256": sha,
                "prepare_ns": prepare_ns,
                "workers": counts,
            }

        # Integrate the original two archived responses with both snapshots attached.
        release = root / "release"
        release.mkdir()
        (release / "task.json").write_bytes((ARCHIVE / "task.json").read_bytes())
        for name, src in [
            ("seed.mm", seed),
            ("axioms.policy", seed.parent / "axioms.policy"),
            ("exports.policy", seed.parent / "exports.policy"),
        ]:
            (release / name).write_bytes(src.read_bytes())
        out = root / "final"
        subprocess.run(
            [
                sys.executable,
                str(adapter),
                "--extension",
                str(extension),
                *extra,
                "integrate",
                str(release / "task.json"),
                *map(str, sorted((ARCHIVE / "responses").glob("*.json"))),
                "--knife",
                str(knife),
                "--out",
                str(out),
            ],
            pass_fds=tuple(descriptors),
            check=True,
        )
        record = json.loads((out / "verification.json").read_bytes())
        archived = json.loads((ARCHIVE / "verification.json").read_bytes())
        for field in ("artifact_sha256", "cold_rebuild_sha256", "committed_edits_sha256", "audit"):
            if record[field] != archived[field]:
                raise ValueError(f"unexpected {field}")
        if digest((out / "artifact.mm").read_bytes()) != archived["artifact_sha256"] or {
            k: v["returncode"] for k, v in record["verifiers"].items()
        } != {"knife": 0, "mmverify": 0}:
            raise ValueError("release evidence mismatch")
    return {
        **(
            {"legacy_adapter_sha256": legacy_sha, "adapter_sha256": digest(adapter.read_bytes())}
            if legacy is not None
            else {}
        ),
        "seed_sha256": digest(seed.read_bytes()),
        "archive_sha256": digest((ARCHIVE / "distinct-stream.json").read_bytes()),
        "extension_sha256": digest(extension.read_bytes()),
        "platform": platform.platform(),
        "python": sys.version,
        "affinity": sorted(os.sched_getaffinity(0)),
        "targets": results,
        "release": record,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("seed", "adapter", "extension", "knife"):
        parser.add_argument(name, type=Path)
    parser.add_argument(
        "--compare-splice",
        type=Path,
        metavar="V2_ADAPTER",
        help="compare Python, the pinned v2 shared adapter, eager and splice-only replay",
    )
    args = parser.parse_args()
    with TemporaryDirectory() as temp:
        print(
            json.dumps(
                run(
                    args.seed,
                    args.adapter,
                    args.extension,
                    args.knife,
                    Path(temp),
                    args.compare_splice,
                ),
                indent=2,
            )
        )
