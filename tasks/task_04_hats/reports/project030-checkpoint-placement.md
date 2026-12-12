# Where to place one private replay checkpoint

The preceding inline-repair experiment always broke the last inference of the replacement. This follow-up varies where the next edit occurs and compares two placements under the same 16,384-word (64 KiB) checkpoint budget. The disabled route, final-step route and midpoint route use the same sealed seed and native binary. Both enabled routes keep at most one private stack per attempt. [Previous result](project030-inline-replay.md#restoring-the-edited-prefix) · [Checkpoint implementation](https://github.com/epistemic-frontier/proof-scaffold/tree/bebd29b964569d20bd8052dec63de50c07e16fcb/benchmarks/project030/native)

For a submitted insertion of `n` RPN labels, the two candidate checkpoint offsets are `n - 1` and `n // 2`. Each of three independent trajectories changes a single token at `n // 4`, `(3*n) // 4` or `n - 1`, replaces it with the visible hypothesis `wph` (or `wps` when the original is `wph`), and restores the original token. The offsets start at the first submitted label, after the already-equal prefix is removed. The runner uses the original inlining sites, fold operations and final proofs. Cold Python checks every revision. Because a floating hypothesis can sit on the stack until a later rule consumes it, the first error offset can vary across trajectories. Timing comparisons pair implementations within the same trajectory.

Each placement and theorem starts in its own attempt. For each of the two long theorems, a round runs the same stream on four fresh resident workers. One disables the checkpoint, one saves the final step, and two independently run the midpoint code. Eight rounds per theorem and edit position balance worker order. Each worker occupies each ordinal slot twice. Every other worker precedes it equally often. The repeat reverses the position order and the order of the first four rounds. The 25-step hats theorem participates in the cold checks and all release builds. Its replacement is shorter than the 64-label capture threshold. Image creation, process startup, warmup and L4 are outside the round-trip clock.

## Replay work and latency

Counts sum all the broken or repaired revisions in a single theorem stream. The memory measurements cover the native buffer reserved for that attempt's private checkpoint. The identical traces in both cohorts give the same counts and buffer peaks.
| Theorem | Edit position | Broken steps, off / last / middle | Repair steps, off / last / middle | Peak bytes, last / middle |
| --- | --- | ---: | ---: | ---: |
| `mercolem6` | quarter | 809 / 809 / 809 | 915 / 915 / 915 | 4368 / 4640 |
| `mercolem6` | three-quarters | 684 / 684 / 175 | 915 / 915 / 406 | 4368 / 4640 |
| `mercolem6` | last | 8387 / 7573 / 7878 | 915 / 101 / 406 | 4368 / 4640 |
| `minimp-syllsimp` | quarter | 3782 / 3782 / 3782 | 3887 / 3887 / 3887 | 9484 / 11596 |
| `minimp-syllsimp` | three-quarters | 3782 / 3782 / 1861 | 3887 / 3887 / 1966 | 9484 / 11596 |
| `minimp-syllsimp` | last | 3788 / 6 / 1867 | 3887 / 105 / 1966 | 9484 / 11596 |

Each pair below gives the first cohort and independent repeat. For each round, correction time sums the round trips for all break and repair requests. Whole-stream time also includes inlining and folding. RTT columns give cohort medians. Percentage savings give the median of the per-round values of `100 * (last - middle) / last`. A positive saving favors the midpoint. The identical-code column is the median absolute difference between the two midpoint workers relative to the second one, over the complete stream.

| Theorem | Edit position | Whole stream off (ms) | Whole stream last (ms) | Whole stream middle (ms) | Midpoint saving on corrections | Midpoint saving on whole stream | Identical-code difference |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `mercolem6` | quarter | 5.44 / 5.59 | 5.00 / 4.93 | 5.16 / 5.46 | -1.0 / -5.3% | 2.5 / -3.9% | 23.3 / 23.9% |
| `mercolem6` | three-quarters | 4.71 / 5.05 | 4.78 / 4.69 | 4.53 / 4.42 | 7.0 / 8.0% | 2.7 / 7.0% | 14.7 / 5.2% |
| `mercolem6` | last | 7.57 / 6.33 | 6.38 / 6.06 | 7.29 / 5.85 | -29.7 / 0.3% | -22.3 / 2.3% | 19.2 / 9.5% |
| `minimp-syllsimp` | quarter | 8.31 / 10.35 | 8.59 / 9.60 | 9.85 / 10.55 | -19.2 / -7.7% | -15.5 / -14.7% | 17.4 / 14.1% |
| `minimp-syllsimp` | three-quarters | 8.96 / 8.78 | 8.99 / 8.68 | 7.93 / 8.44 | 15.1 / 14.6% | 11.8 / 1.5% | 17.5 / 13.1% |
| `minimp-syllsimp` | last | 8.35 / 7.81 | 6.50 / 6.66 | 7.98 / 7.10 | -39.8 / -24.0% | -18.0 / -8.3% | 16.3 / 17.0% |

## Placement decision

The three `minimp-syllsimp` corrections at the three-quarter position took 3,842 fewer checked steps in total with the midpoint checkpoint. The paired median time for error detection plus repair fell by 15.1% and 14.6% across the two cohorts. At the final position, the midpoint added 3,722 checked steps and correction time rose by 39.8% and 24.0%. At the quarter position, neither checkpoint could be restored. All three implementations checked the same number of steps there.

The shorter `mercolem6` stream also saved replay work at the three-quarter position. Its final-position whole-stream timing changed direction between cohorts. Even the two workers running identical midpoint code differed by 5.2–23.9% on this theorem, depending on the cohort and position. The buffer peaks across the two long theorems were 9,484 bytes for the final-step placement and 11,596 bytes for the midpoint, both within the same 64 KiB limit. The measurements cover private checkpoint storage only.

Retain the midpoint as an experimental option. Keep the private checkpoint disabled by default and the final-step placement as the default when the experiment is enabled. These injected errors establish which saved stacks survive an edit. Choosing a general default requires measuring the distribution of successive edit locations in agent-authored attempts.


## Verification and reproduction

The two cohorts compared 5,760 timed replies with cold Python, including the first failing rule, offset, expected formula and actual formula. Each worker committed the expected proof hash. The final-step trajectory also reproduces the previous experiment's edits, diagnostics, image digest, checked/reused counts and final-step checkpoint trace. Across all three trajectories, all three modes and both cohorts, the 18 edited release builds matched the archived 994,016-byte artifact (SHA-256 `61aed8b958950f35109259c70d02a7ee85cf06b15a647976f548395532dffdff`). Each matched its cold rebuild, passed the 58-axiom, eight-export and Task 04 dependency audits, and passed mmverify and metamath-knife.

Use the pinned package seed and adjacent policies from the inline experiment and the locked native extension built at ProofScaffold `bebd29b964569d20bd8052dec63de50c07e16fcb`. From Proof Lab, run the command once as shown and once with `--reverse`. The cohort JSON contains every timed round trip, cold verdict, work count, untimed checkpoint trace and release receipt. [Seed and native build instructions](project030-inline-replay.md#reproduction)

```sh
PYTHONHASHSEED=7 "$SCAFFOLD/.venv/bin/python" artifacts/task_04/project030-inline-replay/placement.py \
  "$SEED" "$SCAFFOLD/benchmarks/project030/native/shared_worker.py" \
  "$SKFD_RPN_EXPERIMENT" "$KNIFE"
```

[First cohort](../../../artifacts/task_04/project030-inline-replay/placement-first.json) · [Reverse-order repeat](../../../artifacts/task_04/project030-inline-replay/placement-repeat.json) · [Experiment runner](../../../artifacts/task_04/project030-inline-replay/placement.py)

The next experiment captures a live refactor with six successive edit locations and compares the two placements on its exact submissions. [Agent-authored proof revisions](project030-author-revisions.md)
