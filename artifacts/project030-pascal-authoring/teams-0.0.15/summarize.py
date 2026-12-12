"""Compute observed elapsed times, staffing and handoff delays from the trial receipts."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any


def summarize(trial: dict[str, Any]) -> dict[str, Any]:
    release = trial["release_ns"]
    deadline = trial["deadline_ns"]
    accepted = next(
        (s for s in trial["submissions"] if s["accepted"] and s["finished_ns"] <= deadline),
        None,
    )
    endpoint = accepted["finished_ns"] if accepted else deadline
    intervals: list[tuple[int, int]] = []
    for worker in trial["workers"].values():
        start = worker["first_command_ns"]
        if start is not None and start < endpoint:
            stop = min(worker["completion_event_ns"] or endpoint, endpoint)
            if stop < start:
                raise ValueError("worker ended before starting")
            intervals.append((start, stop))
    transitions = [(start, 1) for start, _ in intervals] + [(end, -1) for _, end in intervals]
    active = peak = 0
    for _, change in sorted(transitions):
        active += change
        peak = max(active, peak)

    handoffs = []
    sends: dict[str, list[dict[str, Any]]] = {}
    for event in sorted(trial["events"], key=lambda e: e["time_ns"]):
        if event["kind"] not in ("send", "receive") or event["time_ns"] > endpoint:
            continue
        item = event["detail"].split()[0]
        if event["kind"] == "send":
            sends.setdefault(item, []).append(event)
        else:
            sender = next(
                (e for e in reversed(sends.get(item, [])) if e["worker"] != event["worker"]),
                None,
            )
            if sender is not None:
                handoffs.append(
                    {
                        "item": item,
                        "sender": sender["worker"],
                        "receiver": event["worker"],
                        "seconds": (event["time_ns"] - sender["time_ns"]) / 1e9,
                    }
                )
    return {
        "qualified": accepted is not None,
        "wall_s": (endpoint - release) / 1e9 if accepted else None,
        "seconds_from_first_command": (
            (endpoint - min(start for start, _ in intervals)) / 1e9 if accepted else None
        ),
        "judge_and_native_receipt_s": trial["seconds_to_persisted_native_and_judge"],
        "steps_including_helpers": accepted["total_steps"] if accepted else None,
        "at_least_half_shorter": accepted["total_steps"] <= 884 if accepted else None,
        "submissions": len(trial["submissions"]),
        "peak_started_authors": peak,
        "author_minutes_to_verdict_or_deadline": sum(end - start for start, end in intervals)
        / 60e9,
        "matched_handoffs": handoffs,
    }


def main(directory: Path) -> None:
    rows = {
        str(n): summarize(json.loads((directory / f"n{n}" / "trial.json").read_bytes()))
        for n in (1, 2, 3, 5)
    }
    single = rows["1"]["wall_s"]
    for data in rows.values():
        data["elapsed_speedup_vs_one"] = (
            single / data["wall_s"] if single and data["wall_s"] else None
        )
    print(json.dumps(rows, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent)
