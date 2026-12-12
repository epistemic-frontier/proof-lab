# Resident replay on the hats proof and two library theorems

This experiment tests whether the mapped-checkpoint PyO3 worker gives shorter feedback than the resident Python checker on proofs outside the two Task 06 truth tables. It uses the admitted 25-step Task 04 theorem and two existing library proofs in the same pinned package. The library targets have 2,097 and 5,117 normal RPN steps and different direct rules. All three targets and the expanded helpers have DV-free imports within the prototype's supported domain.

At every occurrence of the selected lemma, the runner identifies its argument subproofs on the RPN stack and substitutes them into the lemma's own verified proof in mandatory-hypothesis order. It sends the expansion as a patch, replaces the final inference with the active floating hypothesis `wph`, restores that inference, then folds the call back. It leaves the final expansion in each theorem for release verification. A cold Python attempt checks every intermediate proof from the first step. Both resident routes must reproduce the verdict and the complete diagnostic including its RPN offset.

| Caller | Inlined lemma | Seed steps | Call sites (zero-based) | Revisions |
| --- | --- | ---: | --- | ---: |
| `five_hat_conclusion` | `con3` | 25 | 22 | 3 |
| `mercolem6` | `merco2` | 2,097 | 38, 97, 176, 357, 959 | 19 |
| `minimp-syllsimp` | `mp2` | 5,117 | 2626, 4440, 5114 | 11 |

Each round launches three fresh workers, warms their seeds and submits precisely the same edit stream to each. The arms are resident Python, mapped PyO3 with eight retained ranges and adaptive payloads, and an independent second worker with the identical mapped implementation. Both mapped processes attach to the same sealed seed image and run sequentially. Each cohort exercises all six worker orders twice. Round-trip time starts when the parent has encoded a request and ends when it receives the verdict. Stream time sums those round trips. Snapshot construction, worker startup, image preparation, commit and release verification occur outside that interval.

## Measured feedback

Entries give the first cohort and independent repeat. Stream medians are milliseconds. Saving is the median of the per-round percentage reductions relative to Python. The identical-worker column takes the absolute RTT difference relative to the second mapped worker in each round, then the median. A preliminary run used to validate the harness overlapped a local test run and is excluded from the tables.

| Caller | Python (ms) | Mapped (ms) | Paired saving | Mapped wins out of 12 | Identical mapped workers, absolute difference |
| --- | ---: | ---: | ---: | ---: | ---: |
| `five_hat_conclusion` | 0.617 / 0.670 | 0.605 / 0.609 | 1.6 / 11.8% | 8 / 11 | 8.6 / 6.5% |
| `mercolem6` | 35.029 / 35.701 | 5.754 / 5.854 | 83.7 / 83.5% | 12 / 12 | 16.2 / 27.2% |
| `minimp-syllsimp` | 22.379 / 22.239 | 7.408 / 8.730 | 65.2 / 60.6% | 12 / 12 | 5.7 / 13.3% |

The two implementations can check different numbers of steps on the same request. Counts below sum the RPN steps actually checked over one full stream. Image preparation ran once per target per cohort and includes checking the seed and constructing the sealed file. The byte count is the exact image size. Per-worker private memory is outside this measurement.

| Caller | Python checked | Mapped checked | Image bytes | Image preparation (ms) |
| --- | ---: | ---: | ---: | ---: |
| `five_hat_conclusion` | 95 | 95 | 264 | 0.59 / 0.53 |
| `mercolem6` | 17,959 | 10,217 | 26,088 | 9.69 / 5.30 |
| `minimp-syllsimp` | 10,084 | 11,562 | 71,880 | 13.96 / 14.00 |

The following breakdown groups revisions by edit type. Each timing change uses the sum of those revisions in the same paired round. Positive savings favor the mapped worker.

| Caller | Edit | Checked, Python / mapped | Paired saving, first / repeat |
| --- | --- | ---: | ---: |
| `mercolem6` | inline | 915 / 915 | 47.3% / 48.4% |
| `mercolem6` | break | 7,747 / 8,387 | 85.0% / 85.2% |
| `mercolem6` | repair | 9,032 / 915 | 91.4% / 91.8% |
| `mercolem6` | fold | 265 / 0 | 60.0% / 57.5% |
| `minimp-syllsimp` | inline | 3,915 / 3,887 | 62.9% / 58.2% |
| `minimp-syllsimp` | break | 140 / 3,788 | -42.0% / -42.0% |
| `minimp-syllsimp` | repair | 3,305 / 3,887 | 76.5% / 75.9% |
| `minimp-syllsimp` | fold | 2,724 / 0 | 73.7% / 69.4% |

For the three invalid `minimp-syllsimp` revisions, Python spent 1.060 / 1.085 ms in total and the mapped worker spent 1.451 / 1.517 ms (cohort medians). Python checked 140 steps against 3,788 in the mapped worker. Python retains valid checkpoints within a newly inlined proof prefix. The mapped worker resumes from its seed image and previously matched seed ranges. The difference matters when the next edit changes the last inference of an expanded subproof. Across the five `mercolem6` repairs, Python checked 9,032 steps and the mapped worker checked 915. [Python checkpoint handling](https://github.com/epistemic-frontier/proof-scaffold/blob/92dbf0e911d50dbd68ccca43400057bcb92a0029/src/skfd/proof/session.py) · [Mapped replay](https://github.com/epistemic-frontier/proof-scaffold/blob/92dbf0e911d50dbd68ccca43400057bcb92a0029/benchmarks/project030/native/shared_worker.py)

Both longer proofs favored mapped replay in all 24 paired whole-stream comparisons. The 25-step theorem showed a 1.6% saving in the first cohort and 11.8% in the repeat; identical mapped workers differed by median absolute 8.6% and 6.5%. Keep Python as the default and retain mapped replay as an experimental option for long resident edit streams. The invalid `minimp-syllsimp` edits identify a specific cost for a future prototype to address when restoring checkpoints from an edited prefix. This comparison changes both backend and checkpoint policy. It does not isolate the effect of sharing memory, and it does not measure a production dispatch threshold or concurrent throughput.

Across the two retained cohorts, 2,376 timed worker replies matched cold Python, including the first failing rule, offset and formula differences. Every worker committed its expected proof hash. Both backends integrated the three final expansions into byte-identical 994,016-byte artifacts with SHA-256 `61aed8b958950f35109259c70d02a7ee85cf06b15a647976f548395532dffdff`. Each release matched its cold rebuild, passed the 58-axiom and eight-export frame audit, preserved Task 04's forbidden-dependency policy, and passed mmverify and metamath-knife.

## Reproduction

Use the locked package built at Proof Lab `403310810b1d5b65e830fc91b22d62920e04cdd2` and ProofScaffold `92dbf0e911d50dbd68ccca43400057bcb92a0029` with its locked native extension. The seed and the adjacent package axiom and export policies are pinned by digest. The two supplemental frames in this experiment extend the export check to the imported targets; the Task 04 dependency check retains the six-axiom basis. The package axiom list is the archived regression policy. [Seed and policy preparation](../../task_06_dining_cryptographers/reports/project030-window.md#task-06-windowed-proof-edit-replay) · [Native build instructions](https://github.com/epistemic-frontier/proof-scaffold/blob/92dbf0e911d50dbd68ccca43400057bcb92a0029/benchmarks/project030/native/README.md) · [Task 04 basis audit](project030-source-repair.md#target-frame-and-dependency-audit)

Run from Proof Lab with absolute paths. Each invocation generates one cohort and both edited release receipts.

```sh
PYTHONHASHSEED=7 "$SCAFFOLD/.venv/bin/python" artifacts/task_04/project030-inline-replay/inline_replay.py \
  "$SEED" "$SCAFFOLD/benchmarks/project030/native/shared_worker.py" \
  "$SKFD_RPN_EXPERIMENT" "$KNIFE"
```

[Runner and supplemental frames](../../../artifacts/task_04/project030-inline-replay) · [First cohort](../../../artifacts/task_04/project030-inline-replay/first.json) · [Repeat](../../../artifacts/task_04/project030-inline-replay/repeat.json)

## Restoring the edited prefix

The three broken `minimp-syllsimp` calls in the preceding experiment took 3,788 mapped steps to diagnose. The break replaces the last inference of a newly expanded lemma with a visible floating hypothesis. Execution can accept that hypothesis and detect the wrong type at the next rule. The unchanged prefix leading up to the replacement is already checked.

The experimental worker can now save the live stack immediately before the final inserted step of a patch containing at least 64 labels. It keeps one private flat buffer per attempt, allowing up to 16,384 uint32 words including formula lengths. Every subsequent edit invalidates a saved position beyond its first changed coordinate. The native checker resumes there only when that stack advances further than the valid seed checkpoint. A step that is going to fail has not contributed to the saved stack. [Implementation and budget](https://github.com/epistemic-frontier/proof-scaffold/tree/257a26bff811f19d70c9eb115069586b1f87783e/benchmarks/project030/native)

Each of two fresh cohorts repeated all 33 revisions using the same native binary and sealed seed images. The three workers in each round run the option disabled, enabled, and enabled again in an independent process. Each cohort uses all six orders twice. The disabled arm must reproduce the work counts from the preceding archived run. Enabled workers must match the entire cold diagnostic and the committed proof hash. An untimed integration run records the saved coordinate, allocated words and cumulative restore count after each revision.

Stream times are median milliseconds. Savings are the median per-round reduction relative to the disabled worker. The control column gives the median absolute difference relative to the second enabled worker. Each pair of values gives the first cohort and the repeat.

| Caller | Disabled (ms) | Enabled (ms) | Paired saving | Enabled wins out of 12 | Identical enabled workers, absolute difference |
| --- | ---: | ---: | ---: | ---: | ---: |
| `five_hat_conclusion` | 0.620 / 0.620 | 0.617 / 0.616 | 3.1 / 0.2% | 7 / 6 | 9.5 / 6.1% |
| `mercolem6` | 6.227 / 5.806 | 5.653 / 6.436 | 4.0 / -10.4% | 8 / 4 | 23.0 / 21.6% |
| `minimp-syllsimp` | 7.842 / 7.595 | 7.028 / 6.295 | 7.9 / 17.5% | 8 / 9 | 13.5 / 10.2% |

Each row below covers one complete trajectory. The peak is the allocated private checkpoint buffer only. Transient working stacks, the Rust object and Python process memory are outside this count.

| Caller | Checked steps, disabled / enabled | Restores | Peak private buffer (bytes) |
| --- | ---: | ---: | ---: |
| `five_hat_conclusion` | 95 / 95 | 0 | 0 |
| `mercolem6` | 10,217 / 8,589 | 10 | 4,368 |
| `minimp-syllsimp` | 11,562 / 3,998 | 6 | 9,484 |

The next table sums each type of `minimp-syllsimp` revision within a paired round.

| Edit | Checked steps, disabled / enabled | Disabled (ms) | Enabled (ms) | Paired saving |
| --- | ---: | ---: | ---: | ---: |
| inline | 3,887 / 3,887 | 3.051 / 3.037 | 3.297 / 2.905 | -4.5 / 3.0% |
| break | 3,788 / 6 | 1.511 / 1.425 | 1.007 / 0.926 | 30.9 / 36.2% |
| repair | 3,887 / 105 | 1.389 / 1.339 | 0.877 / 0.858 | 34.7 / 35.4% |
| fold | 0 / 0 | 1.629 / 1.604 | 1.906 / 1.628 | -7.1 / 0.6% |

For the three targeted error-and-repair cycles, the peak buffer was 9,484 bytes. Each of the three errors was detected in two checked steps. The paired median RTT savings for errors were 30.9% and 36.2%; for repairs they were 34.7% and 35.4%. The complete `minimp-syllsimp` stream improved in both cohorts. The short hats proof never allocated a checkpoint. On `mercolem6`, the complete stream improved by 4.0% in the first cohort and slowed by 10.4% in the repeat despite identical reductions in RPN work. The two identical enabled workers differed by median absolute 23.0% and 21.6% on that stream. Retain the opt-in experiment for edits near the end of newly expanded subproofs. These three trajectories support a targeted improvement and leave the general workload crossover unresolved.

Across both cohorts, all 2,376 timed replies matched cold Python, including diagnostic contents and offsets. Both implementations produced the archived proof hashes and the same 994,016-byte artifact with SHA-256 `61aed8b958950f35109259c70d02a7ee85cf06b15a647976f548395532dffdff`. Each artifact matched its cold rebuild and passed the 58-axiom, eight-export and Task 04 dependency audits, mmverify and metamath-knife.

Use the same inputs as above with the extension built at ProofScaffold `257a26bff811f19d70c9eb115069586b1f87783e`. The switch below selects the checkpoint experiment. The raw records include per-revision timings, checked and reused steps, checkpoint occupancy, both release receipts and binary digests.

```sh
PYTHONHASHSEED=7 "$SCAFFOLD/.venv/bin/python" artifacts/task_04/project030-inline-replay/inline_replay.py \
  "$SEED" "$SCAFFOLD/benchmarks/project030/native/shared_worker.py" \
  "$SKFD_RPN_EXPERIMENT" "$KNIFE" --edited-prefix
```

[First checkpoint cohort](../../../artifacts/task_04/project030-inline-replay/edited-prefix-first.json) · [Repeat](../../../artifacts/task_04/project030-inline-replay/edited-prefix-repeat.json)

A follow-up measures both checkpoint placements with errors at one-quarter, three-quarters and the final step of each expanded proof fragment. [Checkpoint placement on interior edits](project030-checkpoint-placement.md)
