# Exact-prefix reuse on recorded edits outside `wzel`

Four additional theorems tested whether comparing RPN labels before invalidating a private checkpoint saves work. The three recorded Task 04 traces saved **zero additional steps** under either checkpoint placement. In a controlled replay that resubmitted the complete `minimp-syllsimp` proof after each of the same seven edits, the three-quarter checkpoint saved **7,910 of 38,419 steps (20.6%)**. In the upstream `elpred` failure the error surfaced at the final conclusion check, but the repair changed the second label. Both late checkpoints were invalidated. These outcomes support keeping exact comparison opt-in. [Previous positive result on wzel](../project030-wzel/prefix-invalidation.md) · [Deterministic work and verification evidence](evidence.json)

## What was submitted

| Target | Source of revisions | Submissions and outcome |
| --- | --- | --- |
| `minimp-syllsimp` | Archived agent refactor | Seven accepted changes, from 5,117 to 6,045 labels. The original editing helper already omitted unchanged leading labels. We also delivered the exact same seven candidate proofs as full replacements. [Original trace](../task_04/project030-inline-replay/author-minimp.jsonl) |
| `mercolem6` | Archived agent rewrite | One accepted 96-label proof replacing 2,097 labels. The session ended before a later edit could use a checkpoint. [Original trace](../task_04/project030-inline-replay/merco-author.jsonl) |
| `syl5com` | Reconstruction of a historical source error, followed by a recorded agent repair | A rejected 41-label candidate followed by an accepted 11-label replacement from offset zero. Both fall below the native 64-label capture threshold. [Trace provenance](../task_04/project030-inline-replay/repair-provenance.json) |
| `elpred` | Adjacent 2018 set.mm commits by Scott Fenton | Two 230-label versions differ in 35 positions. Their smallest contiguous difference is `[1, 223)`. We tested that span and a full resubmission. The two edits are reconstructions from Git endpoints; the editor operations were not recorded. [Failed parent](https://github.com/metamath/set.mm/commit/8183e72a970ddf9317be49122d86c45ff80b2b5d) · [Upstream fix](https://github.com/metamath/set.mm/commit/24d12333dbe5a48c8c60a63d63e2ba007ee4d642) |

## Checked steps over each trajectory

Each cell gives total steps checked with submitted-range invalidation and with exact-prefix comparison, respectively. Placement is held fixed within each comparison. Repacking changes where new checkpoints may be captured, so comparisons between delivery formats include that effect.

| Target and delivery | Single three-quarter checkpoint | Rolling checkpoint every 64 labels |
| --- | ---: | ---: |
| `minimp-syllsimp`, recorded splices | 32,485 / 32,485 | 35,715 / 35,715 |
| `minimp-syllsimp`, full resubmissions | **38,419 / 30,509** | 38,419 / 38,419 |
| `mercolem6`, recorded | 96 / 96 | 96 / 96 |
| `syl5com`, recorded | 51 / 51 | 51 / 51 |
| `elpred`, smallest span | 460 / 460 | 460 / 460 |
| `elpred`, full resubmission | 460 / 460 | 460 / 460 |

On the full `minimp-syllsimp` submissions the three-quarter arm reused 3,846 additional steps at revision 2 and 4,064 at revision 5. Its six comparisons took a median total of 493 and 515 µs in the two cohorts. Including this cost, the median *paired* saving for all seven resident submissions was 0.289 and 1.029 ms. On the recorded splices the same policy attempted four comparisons, saved zero steps and spent 38 and 34 µs in those comparisons. Rolling capture compared on six full resubmissions and saved zero steps. A full submission alone is insufficient grounds for enabling exact comparison.

On `elpred`, the C verifier rejected the parent at compressed proof step 109. Cold Python and all native arms rejected at normal RPN offset 230 when the final stack formula differed from the conclusion. Only the first label survived the repair, so neither late stack could be reused. On the smallest span the three-quarter comparison took 6.4 and 6.5 µs; the paired median cost over failure plus repair increased by 9.4 and 7.4 µs. The shorter `mercolem6` and `syl5com` trajectories made zero prefix comparisons. [Raw timing blocks](timings.jsonl)

## Verification and measurement

For Task 04 the runner binds each recorded patch to the pinned seed, environment, statement, and parent/child proof hashes. Cold Python reproduces each recorded verdict and diagnostic. Every one of the ten Task 04 candidate revisions was emitted in its full dependency closure and checked by both mmverify and metamath-knife. All three final proofs were committed through a real workspace, audited, cold-rebuilt and dual-verified. The resulting artifact digests match their earlier independent receipts. [Task 04 refactor and release](../../tasks/task_04_hats/reports/project030-author-revisions.md) · [Source repair and rewrite](../../tasks/task_04_hats/reports/project030-diagnostic-repair.md)

For `elpred` the runner pins both upstream file hashes, verifies Git adjacency, checks the C verifier output and extracts both full closures. Replacing just the target proof makes the normalized closures identical. Both independent verifiers reject the original compressed parent on `elpred` and accept the repaired closure. A separately verified six-label seed calls an earlier, proved copy of the repair in the same scope, giving the initial target image no long proof prefix. The original failed and repaired candidates use the upstream labels. Both full closures were checked again with the seed helper present.

Each of two independent processes ran all 24 orders of four configurations for each of six workloads after a discarded warm-up block. The repeat reversed block order. All timed trials checked complete local diagnostics and committed the final proof tokens. Every measured block also reran the two exact arms with phase clocks and checked the resulting work against the ordinary trials. Timings cover resident `replace_steps` plus `check`. The paired metric subtracts the two complete trajectory durations within a block before taking the median. Image construction, model time, IPC and final verification lie outside that interval. Both cohorts produced identical non-timing evidence. The 288 blocks are repeated measurements of the listed revisions. [Runner](prefix_corpus.py) · [Per-revision work and receipts](evidence.json)

## Reproduce on Linux

Build the packed extension from ProofScaffold `ac7cf60b0a4ae34bec18adad82a09ffc38d85848` in its Python 3.12 environment. Supply the Task 06 pinned seed with its adjacent axiom and export policy files, a set.mm Git clone containing the two `elpred` commits, and both native verifier paths. Set the variables to absolute paths. Choose a logical CPU allowed on the host; these runs used CPU 1. [Seed preparation](../../tasks/task_04_hats/reports/project030-inline-replay.md#reproduction) · [Native build and tool revisions](../project030-wzel/README.md#reproduce-on-linux)

```sh
runner=artifacts/project030-prefix-corpus/prefix_corpus.py
adapter="$SCAFFOLD/benchmarks/project030/native/shared_worker.py"
run_cohort() {
    taskset -c 1 "$SCAFFOLD/.venv/bin/python" "$runner" "$SEED" "$SET_MM" "$METAMATH" "$KNIFE" "$adapter" "$SKFD_RPN_EXPERIMENT" "$@"
}
run_cohort > /tmp/prefix-corpus-first.json
run_cohort --reverse > /tmp/prefix-corpus-repeat.json
jq -S 'del(.targets[].cases[].rounds)' /tmp/prefix-corpus-first.json > /tmp/prefix-corpus-evidence.json
jq -S 'del(.targets[].cases[].rounds)' /tmp/prefix-corpus-repeat.json | diff - /tmp/prefix-corpus-evidence.json
```

The evidence file contains the common non-timing fields. The JSONL file contains one object per cohort, target, delivery format and timing block, with arrays in submission order. Tool hashes and machine metadata may differ across builds and hosts.
