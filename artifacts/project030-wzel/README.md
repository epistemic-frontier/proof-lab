# Replaying the historical `wzel` repair

Scott Fenton's June 2018 set.mm repair exchanged two labels after an unchanged prefix of 876 steps. Both versions of `wzel` expand to 1,127 normal RPN labels. The splice at zero-based offsets `[876, 878)` changes `cR cvv` to `cvv cR` and preserves the final 249 labels. This splice is the smallest contiguous difference between two published proofs. Git provides the two endpoints. The replay supplies the session boundaries. [Upstream failure](https://github.com/metamath/set.mm/commit/db092f41a763d0f1122000cc998b19a04825980c) · [Adjacent repair](https://github.com/metamath/set.mm/commit/80906944e4b04e2500f045e8476257b57d828fd2)

## Verification and provenance

The C Metamath verifier rejects the original target at compressed proof step 223 on `ax-mp` and accepts the repaired target. Checking the entire extracted closure at the repair commit still fails on `elpred`. We therefore used a descendant in which that upstream lemma is also repaired. We verified its entire compressed closure with both mmverify and metamath-knife. Across all three commits the target's checking environment has the same hash, including its local hypotheses, active distinct-variable pairs and 58 direct rule contracts. Six imported rules have mandatory distinct-variable constraints. The descendant's expanded `wzel` proof is identical to the immediate repair. [Upstream dependency repair](https://github.com/metamath/set.mm/commit/24d12333dbe5a48c8c60a63d63e2ba007ee4d642) · [Packed checker supporting these constraints](https://github.com/epistemic-frontier/proof-scaffold/pull/94)

On that base we replaced just the target proof. Both verifiers reject the failed version on `wzel` and accept the repair. The accepted 219,451-byte normalized closure has SHA-256 `879f0dd69d5a1f22199aed687c45b5655d669056ee41b1fc5529ca413dc8de99`. Cold Python and all three native configurations return the same full local diagnostic, an essential hypothesis mismatch at `ax-mp`, normal RPN offset 883. The compressed step and normal offset refer to different representations. [Artifact digests, exact diagnostic and tool return codes](first.json)

## Where checkpoints saved work

We used two verified starting proofs for the same public frame. The **short seed** is `cA cR wzel.replay-seed`. The helper is an earlier, proved copy of the repaired theorem in the same scope. This gives the checker a valid three-label seed whose checkpoint image contains no long target prefix. Both historical candidates use the original rule labels. We also verified the complete closures with the helper present. The **known-repair seed** starts with the original repaired 1,127-label proof already cached. Each session first receives the full failed proof and then the same two-label correction.

| Starting proof | Edited-prefix checkpoint | Steps checked to diagnose | Steps checked on repair | Steps reused on repair |
| --- | --- | ---: | ---: | ---: |
| Short seed | Off | 884 | 1,127 | 0 |
| Short seed | Last step | 884 | 1,127 | 0 |
| Short seed | Midpoint | 884 | 564 | 563 |
| Known repair | Each of the three | 52 | 0 | 1,127 |

With the short seed, verification reached the midpoint before the error. Its 593-word buffer (2,372 bytes) was restored once because the repair preserved the first 563 labels. The verifier stopped before it could save the last-step checkpoint. In the known-repair control all routes reused an ordinary seed checkpoint at 832 for the failure, then recognized the full repaired seed. The value of an additional checkpoint depends on both the edit and what the session already knows.

## Timings

| Short seed | Failure, first / repeat (µs) | Repair, first / repeat (µs) |
| --- | ---: | ---: |
| Off | 347.2 / 463.3 | 341.1 / 367.9 |
| Last step | 344.9 / 385.5 | 341.0 / 355.7 |
| Midpoint | 373.4 / 392.0 | 290.2 / 296.8 |

Each entry is the median duration in microseconds for `replace_steps` plus `check` in a resident process. Each cohort used one pinned logical CPU, a discarded warm-up block and all six permutations of the three configurations. The second process reversed the block order. Each trial starts with a new session attached to the same sealed image for that seed. The measurement excludes image construction, attach and warm-up, worker transport, commit and external verification. Both independent extractions reproduced the same digests, diagnostics, work and restore counts. This single historical repair measures one checkpoint opportunity. The shorter `syl5com` repair restarted at zero. [First cohort](first.json) · [Repeat cohort](repeat.json) · [Earlier short repair](../../tasks/task_04_hats/reports/project030-diagnostic-repair.md)

## Reproduce on Linux

Use a set.mm Git clone containing the three historical commits, a C Metamath executable and metamath-knife. Set `SET_MM`, `METAMATH`, `KNIFE`, `SCAFFOLD` and `LAB` to absolute paths. The archived runs used the following ProofScaffold revision, Python 3.12 and logical CPU 1. Choose an available CPU for your host. Each run uses a fresh temporary directory and reads the pinned historical blobs directly from Git. [C verifier source revision](https://github.com/metamath/metamath-exe/commit/7e73c63c8827dc233e3e73148ff58a3fab864836) · [Knife source revision](https://github.com/metamath/metamath-knife/commit/76fc9f7f39f46f4c43499a0c2bd1402eb8b1cf9a)

```sh
cd "$SCAFFOLD"  # checkout d505663397ad94017e1f3e030c7d2983469fac7b
uv sync --locked --extra dev --python 3.12
export PYO3_PYTHON="$SCAFFOLD/.venv/bin/python"
export CARGO_TARGET_DIR="$SCAFFOLD/build/native-rpn"
cargo build --locked --release --manifest-path benchmarks/project030/native/Cargo.toml

cd "$LAB"
runner=artifacts/project030-wzel/wzel_replay.py
adapter="$SCAFFOLD/benchmarks/project030/native/shared_worker.py"
extension="$CARGO_TARGET_DIR/release/libskfd_rpn_experiment.so"
taskset -c 1 "$PYO3_PYTHON" "$runner" "$SET_MM" "$METAMATH" "$KNIFE" "$adapter" "$extension" > /tmp/wzel-first.json
taskset -c 1 "$PYO3_PYTHON" "$runner" "$SET_MM" "$METAMATH" "$KNIFE" "$adapter" "$extension" --reverse > /tmp/wzel-repeat.json
```

A follow-up compared one later snapshot with rolling snapshots, using the same historical proof bytes, a wider submission and a first-pass success control. [Checkpoint placement and copying costs](checkpoint-placement.md)
