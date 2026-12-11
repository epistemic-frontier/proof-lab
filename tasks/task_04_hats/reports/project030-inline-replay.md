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
