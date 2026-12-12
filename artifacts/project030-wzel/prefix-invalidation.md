# Keeping a checkpoint across a wider submission

The historical `wzel` repair changes two of 1,127 RPN labels, at offsets 876 and 877. With a checkpoint at 845, submitting that repair as a 174-label patch used to recheck all 1,127 steps. Checking that the saved prefix still contains the same labels reduced this to 282 steps. Both fresh-process cohorts spent about 13 µs on the comparison. The complete resident repair took 260 and 271 µs, including the comparison. [Historical proof and verifier provenance](README.md) · [Implementation](https://github.com/epistemic-frontier/proof-scaffold/pull/96)

## Work and timing

Each configuration starts with the verified three-label seed and receives the same historical failed proof. All check 884 steps before returning the same `ax-mp` mismatch. The table compares invalidation at the submitted start with exact label comparison at the same checkpoint placement. Each time pair gives the first and repeat cohort medians in microseconds.

| Repair submission | Saved position | Rechecked, submitted / exact | Resident repair, submitted (µs) | Resident repair, exact (µs) | Comparison only (µs) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Two labels, [876, 878) | 845 | 282 / 282 | 225 / 242 | 223 / 248 | 0 / 0 |
| Wide, [704, 878) | 845 | 1,127 / 282 | 399 / 384 | 260 / 271 | 13.0 / 13.3 |
| Entire proof, [0, 1127) | 845 | 1,127 / 282 | 385 / 399 | 330 / 338 | 43.7 / 44.4 |
| Wide, [704, 878) | 832 | 1,127 / 295 | 370 / 367 | 274 / 319 | 9.4 / 10.2 |
| Entire proof, [0, 1127) | 832 | 1,127 / 295 | 390 / 405 | 331 / 342 | 43.6 / 44.3 |

Position 845 comes from the single three-quarter snapshot. Position 832 is the last rolling snapshot reached before the failure. The wide submission repeats 172 unchanged labels before the actual correction. With exact comparison, both checkpoints survive. Whole-proof submission preserves exactly the same stacks, but the checker compares from offset zero. The two-label edit starts after both stacks and incurs no prefix comparison. The known-repair seed and the first-pass success control also reproduced the original work counts. [Verdicts, submitted ranges, work and receipts](invalidation-evidence.json)

## When the comparison costs time

As a negative control we submitted a synthetic intermediate proof made from the historical correction with `cA` replaced by `wcel` at offset 820. Both placements then have a real difference *before* the saved stack. All four arms reject the intermediate candidate at 820 with `floating_type` and restore zero stacks on this revision. The full closure containing this candidate and the seed helper also fails in mmverify and metamath-knife on `wzel`.

For the three-quarter placement the failed comparison took 44.7 / 44.1 µs. The paired median penalty for the complete intermediate submission was 44.2 / 53.7 µs. A later submission of the correct proof rechecked 1,127 steps in both three-quarter arms. Rolling capture established a new valid checkpoint at 768 while diagnosing the intermediate proof. Exact comparison could reuse that earlier checkpoint on the final correction, checking 359 steps. Reusing a private stack pays off when the relevant prefix actually survives and the avoided replay covers the cost of comparing labels.

## Measurement and reproduction

Two independent processes each discarded a warm-up block and ran all 24 orders of four configurations in each of six scenarios. The second process reversed the block order. Each trial used a new session attached to the same sealed checkpoint image for its seed. Ordinary trials time the complete resident `replace_steps` plus `check` call. Each measured block also repeated the two exact-comparison arms with phase clocks, checking that the work counters matched the ordinary trial. The last column reports those separate phase samples. It is already accounted for in the ordinary trial's wall time. Construction, IPC, commit, external verification and model generation are outside the timed interval. The two cohorts matched on all non-timing evidence. Both independent verifiers accepted the same 219,451-byte repaired closure with SHA-256 `879f0dd69d5a1f22199aed687c45b5655d669056ee41b1fc5529ca413dc8de99`. [All 288 measured blocks](invalidation-times.jsonl)

Use ProofScaffold revision `ac7cf60b0a4ae34bec18adad82a09ffc38d85848` and rebuild the native extension. Set the path variables as in the original replay instructions. Run from Proof Lab on an available isolated logical CPU. The archived runs used CPU 1. [Build and input instructions](README.md#reproduce-on-linux)

```sh
taskset -c 1 "$PYO3_PYTHON" "$runner" "$SET_MM" "$METAMATH" "$KNIFE" "$adapter" "$extension" --compare-prefix > /tmp/invalidation-first.json
taskset -c 1 "$PYO3_PYTHON" "$runner" "$SET_MM" "$METAMATH" "$KNIFE" "$adapter" "$extension" --compare-prefix --reverse > /tmp/invalidation-repeat.json
jq -S 'del(.sessions[].rounds)' /tmp/invalidation-first.json > /tmp/invalidation-evidence.json
jq -S 'del(.sessions[].rounds)' /tmp/invalidation-repeat.json | diff - /tmp/invalidation-evidence.json
```

The next comparison used the same checker on three recorded Task 04 trajectories and a second historical set.mm repair. [Exact-prefix reuse on other targets](../project030-prefix-corpus/README.md)
