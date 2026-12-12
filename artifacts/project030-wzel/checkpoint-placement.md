# How far into a failed proof should a checkpoint go?

On the historical two-label repair of `wzel`, a single checkpoint at three quarters of the failed proof preserved 845 steps. Verifying the correction took 282 further steps. Rolling the checkpoint forward every 64 steps preserved 832, at the cost of 13 stack encodings. When the *same* correction was submitted as a wider patch, the midpoint was the only saved stack the checker could reuse. [Upstream repair and seed construction](README.md) · [Deterministic results and full verification records](placement-evidence.json)

## The two-label repair

The short-seed session receives the failed 1,127-label candidate, then replaces `[876, 878)`. Every configuration checks 884 steps to diagnose the initial failure at zero-based offset 883. Cold Python agrees on the error code, rule and both formulas. All four accept and commit exactly the original repaired proof.

| Placement | Steps reused on repair | Steps checked on repair | Successful stack saves before failure | Encoded bytes written | Buffer capacity in bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Off | 0 | 1,127 | 0 | 0 | 0 |
| Midpoint | 563 | 564 | 1 | 2,372 | 2,372 |
| Three quarters | 845 | 282 | 1 | 3,032 | 3,032 |
| Every 64 steps | 832 | 295 | 13 | 23,840 | 3,232 |

The word budget was 16,384 per attempt. Each encoding includes a length word per stack entry and all of its token IDs. The table distinguishes cumulative encoded writes from retained capacity. Both quantities cover the private encoded buffer. Whole-process memory, allocator overhead and kernel-to-CPU memory traffic are outside these counters.

| Placement | Repair median, first / repeat (µs) | Failure plus repair median, first / repeat (µs) |
| --- | ---: | ---: |
| Off | 515.1 / 383.6 | 966.7 / 851.1 |
| Midpoint | 329.3 / 313.7 | 850.9 / 766.7 |
| Three quarters | 258.0 / 256.6 | 695.2 / 777.8 |
| Every 64 steps | 256.7 / 316.4 | 807.5 / 876.1 |

Each fresh process discarded one warm-up block, then ran all 24 permutations of four configurations on one logical CPU. The second process reversed their order. Each timed interval covers a resident `replace_steps` and `check`. The last column takes the median of each trial's two durations added together. It excludes session startup, image creation, external verification and worker IPC. Midpoint and three-quarters exchanged rank on the combined median across cohorts. The count of steps saved is reproducible. A general latency ranking would require a broader set of repairs. [All 192 measured blocks](placement-times.jsonl)

## Controls that change the outcome

- **Wider patch, identical proof.** We deliberately resubmitted 172 unchanged leading labels, moving the start of the correction from 876 to 704. This is a controlled change in the submission, separate from the upstream author's recorded proof versions. Both late stacks fell inside the submitted range and were invalidated. Rolling and three quarters each rechecked 1,127 steps. The midpoint at 563 survived and rechecked 564. The current implementation uses the supplied edit boundary to invalidate private checkpoints.
- **Successful first submission.** Submitting only the correct proof against the short seed checked all 1,127 steps in every configuration. Rolling saved 17 stacks and wrote 32,800 encoded bytes. Three quarters wrote 3,032 bytes once. The trial ended without a subsequent repair to consume either stack.
- **Known repair already cached.** All four configurations reused the ordinary seed checkpoint at 832 to diagnose the failure, then reused the entire seed on correction. Three quarters saved an extra stack at 845 during the failed revision. It was never restored.

Each run also checked both versions on the full shared dependency closure with mmverify and metamath-knife. Both rejected the failed target and accepted the corrected closure with SHA-256 `879f0dd69d5a1f22199aed687c45b5655d669056ee41b1fc5529ca413dc8de99`. Both cohorts reproduced the previous digests, public contract and diagnostics. The extra placements are opt-in experiment options. [ProofScaffold implementation](https://github.com/epistemic-frontier/proof-scaffold/pull/95)

## Reproduction

Use the same source blobs and verifier inputs as the original experiment. Build the extension from ProofScaffold `2fdd03a67e9777059806cba58624e0a4b7871bca`. From Proof Lab, with the shell variables set as in the original instructions, run the two cohorts below. The default invocation still runs the original three configurations. [Build and environment instructions](README.md#reproduce-on-linux)

```sh
taskset -c 1 "$PYO3_PYTHON" "$runner" "$SET_MM" "$METAMATH" "$KNIFE" "$adapter" "$extension" --rolling > /tmp/placement-first.json
taskset -c 1 "$PYO3_PYTHON" "$runner" "$SET_MM" "$METAMATH" "$KNIFE" "$adapter" "$extension" --rolling --reverse > /tmp/placement-repeat.json
jq -S 'del(.sessions[].rounds)' /tmp/placement-first.json > /tmp/placement-evidence.json
jq -S 'del(.sessions[].rounds)' /tmp/placement-repeat.json | diff - /tmp/placement-evidence.json
```

The archived evidence contains the common non-timing fields, including each submitted range, every verdict and the tool digests. The timing file holds one JSON object per cohort, scenario and permutation. The values in each `patch_check_ns` array follow submission order. Independent builds and machines can have different executable digests and host metadata.

A follow-up checked the labels covered by wide submissions before discarding a saved stack. It recovered both late checkpoints on the historical repair and measured the cost of an unsuccessful comparison on a separate synthetic candidate. [Exact-prefix invalidation](prefix-invalidation.md)
