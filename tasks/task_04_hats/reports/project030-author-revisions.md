# Checkpoint reuse during an agent-authored proof refactor

One Codex agent refactored the existing 5,117-label proof of `minimp-syllsimp` in the pinned Task 04 package. The assignment was to preserve the exported statement, remove every direct use of `mp2` and `mp2b`, and introduce no new rule labels. The agent submitted seven cumulative edits. All seven passed when submitted. Four of the six subsequent edits began before the preceding replacement. The midpoint checkpoint saved 1,230 replayed steps over the final-step checkpoint across the complete refactor. The two timing cohorts give insufficient evidence of a feedback latency improvement.

## Provenance and work unit

The earlier Task 06 live worker archive records deletion and repair replies at assigned one-label windows. Both replies have revision 1 on the same base. The dependent helper and caller archive preserves one delivered reply per target. Neither archive supplies a pair of consecutive edits on one evolving proof. The preceding three-position experiment supplies cumulative edits with deliberately placed errors. The trace here was captured during a new maintenance task. [Live assignment and worker replies](../../../artifacts/task_06/project030-live/workers.json) · [Dependent handoff](../../../artifacts/task_06/project030-dependent) · [Controlled error locations](project030-checkpoint-placement.md)

The agent handled the four `mp2b` occurrences first and the three `mp2` occurrences next, working backward from the final application within each group. For each call it inspected the remaining sites and submitted a replacement using two applications of `ax-mp`. A small editing helper substituted the existing six RPN argument subproofs into the agent's rule template and omitted the unchanged leading labels. Numbering the arguments 0 through 5 in stack order, the templates were `1 2 0 1 3 4 ax-mp 5 ax-mp` for `mp2b` and `1 2 4 0 1 2 wi 3 5 ax-mp ax-mp` for `mp2`. The author saw local verdicts and remaining rule occurrences. Placement measurements ran after the trace closed.

Each trace row contains the exact splice in the current revision's coordinates, the parent and child proof hashes, and the observed verdict and diagnostic. The header binds the seed, proof, environment, statement and contract. The final proof has 6,045 labels. Independent cold replay checks every intermediate proof and the complete label set of the final proof. The recorder retained all seven submissions, giving one author, one task, six observed transitions and zero rejected candidates. Repeated benchmark rounds replay those same transitions. [Captured edits and feedback](../../../artifacts/task_04/project030-inline-replay/author-minimp.jsonl)

## Where the next edit landed

“Before”, “inside” and “after” compare the next edit's start with the preceding insertion's half-open interval in the same revision. All seven insertions exceeded the 64-label capture threshold. The restore columns count actual reads of a saved private stack during that revision.

| Revision | Replaced interval | Inserted labels | Start relative to previous insertion | Checked steps off / last / middle | Restores last / middle |
| ---: | --- | ---: | --- | ---: | ---: |
| 1 | [6, 5117) | 5,123 | Initial edit | 5,129 / 5,129 / 5,129 | 0 / 0 |
| 2 | [4462, 5128) | 718 | Inside at 4,456 / 5,123 (87%) | 5,181 / 5,181 / 2,614 | 0 / 1 |
| 3 | [2673, 4453) | 1,902 | Before | 5,303 / 5,303 / 5,303 | 0 / 0 |
| 4 | [80, 2639) | 2,675 | Before | 5,419 / 5,419 / 5,419 | 0 / 0 |
| 5 | [4980, 5417) | 547 | After | 5,529 / 2,775 / 4,112 | 1 / 1 |
| 6 | [3244, 4690) | 1,730 | Before | 5,813 / 5,813 / 5,813 | 0 / 0 |
| 7 | [1537, 2754) | 1,449 | Before | 6,045 / 6,045 / 6,045 | 0 / 0 |
| **Total** | | | | **38,419 / 35,665 / 34,435** | **1 / 2** |

Midpoint placement saved 2,567 steps at revision 2. Final-step placement recovered 1,337 of that advantage at revision 5 because it could resume further into the proof. At the four backward jumps, both placements lost their saved stack. Peak allocated private checkpoint storage reached 8,720 bytes for final-step placement and 15,352 bytes for midpoint placement. Each had a 65,536-byte budget. The seed image was shared across workers.

## Feedback and formal verification

Each cohort used eight balanced four-worker rounds with two independent workers running identical midpoint code. The repeat reversed the round order. Each cell gives the median of the eight sums of seven worker round trips in milliseconds. It includes the cost of creating the checkpoint and excludes startup, warmup, author time and release verification. The host was an Intel Xeon Platinum 8259CL with affinity to two logical CPUs and Python 3.12.13.

| Cohort | Disabled | Final step | Midpoint | Identical midpoint worker |
| --- | ---: | ---: | ---: | ---: |
| First | 18.55 | 19.25 | 18.90 | 18.18 |
| Reversed | 20.04 | 17.32 | 16.88 | 18.47 |

Pairing within each round before taking the median, midpoint took 1.6% and 0.4% longer than final-step placement. The two identical midpoint workers differed by median absolute 9.7% and 11.7% relative to the second worker. On this task the reduction in checked steps is reproducible. The wall-clock differences fall within the observed worker variability. This sample covers a successful refactor and leaves the distribution for failure-driven repairs open. Keep the existing experimental defaults.

All 448 timed replies matched the cold verdicts, and all timed workers committed the recorded final proof hash. Each of six edited release builds reproduced the same cold-rebuild SHA-256, `50273875d88cf5d839493d77d0e162f7fcd71107626d286184400bfdd59c66fd`, for the 996,427-byte artifact. Each passed the 58-axiom, eight-export and Task 04 dependency audits, mmverify and metamath-knife. Reopening each artifact recovered the exact final RPN proof. [First cohort and release receipts](../../../artifacts/task_04/project030-inline-replay/author-first.json) · [Reversed cohort and release receipts](../../../artifacts/task_04/project030-inline-replay/author-repeat.json)

## Reproduction

Use the same verified seed, adjacent policies, native extension and verifier as the placement experiment. Run from the Proof Lab checkout. Each invocation prints a cohort JSON. Add `--reverse` for the second cohort. [Input and build instructions](project030-checkpoint-placement.md#verification-and-reproduction) · [Recorder and replay implementation](../../../artifacts/task_04/project030-inline-replay/author_trace.py)

```sh
D=artifacts/task_04/project030-inline-replay
PYTHONHASHSEED=7 "$SCAFFOLD/.venv/bin/python" "$D/author_trace.py" replay \
  "$SEED" "$D/author-minimp.jsonl" "$SCAFFOLD/benchmarks/project030/native/shared_worker.py" \
  "$SKFD_RPN_EXPERIMENT" "$KNIFE"
```

To capture another attempt on this target, use `record "$SEED" "$NEW_TRACE"` and send one JSON array `[start, stop, labels]` per line on standard input. Read each verdict from standard output before choosing the next edit. The recorder exclusively creates the trace file, flushes each checked revision and releases the local attempt at EOF. Replay cold-checks the hash chain, compares each diagnostic, and enforces the two-rule refactor goal before release.

A follow-up reproduces a historical antecedent mismatch, records where the author restarted, and retains an independent 96-step first-pass rewrite. [Diagnostic and repair traces](project030-diagnostic-repair.md)

A later replay compared exact-prefix and submitted-range invalidation on these seven recorded splices and on full submissions of the same proof versions. [Cross-target checkpoint results](../../../artifacts/project030-prefix-corpus/README.md)
