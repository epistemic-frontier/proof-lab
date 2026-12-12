# Task 06 windowed proof-edit replay

The locked Proof Lab source at `403310810b1d5b65e830fc91b22d62920e04cdd2`
emits a 996,874-byte normal monolith. Both table proofs end in `pm3.2i`.
Assign the final instruction of each theorem as its edit window and admit
the alternate helper `pm3.2i0`. Deleting the final rule produces
`final_stack_size`; replacing it with the admitted helper closes the original
statement. Each candidate is an independent edit of the same pinned proof.

Build the seed via `uv sync --locked --dev` and
`uv run --frozen skfd verify proof-lab --level 1 --coverage declared`.
From the indicated ProofScaffold checkout with its locked environment, run:

```sh
.venv/bin/python benchmarks/project030/task06_handoff.py "$LAB/target/proof-lab_full.mm" "$KNIFE" "$RUN"
```

Use absolute paths to the lab checkout and native verifier and a fresh output
directory. The script dispatches packets, runs one resident process per
target in sequence, and integrates both replies in reverse delivery order.
Each stream receives eleven alternating requests, including the first request
during startup. Ten warm requests contribute to its median. This is a
scripted transport and verification experiment on suffix edits.

| Target | Seed RPN steps | Compact reply bytes, full / patch | RPN steps checked for repair | Warm median |
| --- | ---: | ---: | ---: | ---: |
| dc_parity_table | 54,783 | 310,986 / 371 | 63 | 5.11 ms |
| dc_payer_bijection_table | 53,527 | 303,397 / 380 | 23 | 5.25 ms |

Both independent verifiers accepted the 993,150-byte integrated artifact.
Cold rebuild produced the same digest. The regression policies preserve the
58 axiom frames and six public exports of the pinned reference build. Their
digests are included in the verification record. Proof Lab's governance
approval of policies and its separate epistemic evidence retain their own
admission paths. Wall times and executable hashes are host-specific.

[Inputs, exact replies, measurements and verification records](../../../artifacts/task_06/project030-window) · [Pinned replay implementation](https://github.com/epistemic-frontier/proof-scaffold/blob/e05cec07d6648426ef84eafe91591268d9ba7a8a/benchmarks/project030/task06_handoff.py)

## Final proof review on Python 3.15

The release candidate preserves two finite-table theorems about the three-person
Dining Cryptographers protocol. Comparing the seed to the verified final bytes
gives the following changes. Both statement hashes and both contract digests
match the seed.

| Public theorem | Claim verified by the original proof | Change to the final proof (zero-based RPN offset) |
| --- | --- | --- |
| `dc_parity_table` | Transcript parity identifies whether a cryptographer paid in all 32 payer/coin cases. | At 54782, `pm3.2i` → `pm3.2i0`. |
| `dc_payer_bijection_table` | Moving the payer across a shared edge and flipping that coin preserves the public transcript in all 24 rows. | At 53526, `pm3.2i` → `pm3.2i0`. |

In each theorem this is the only RPN token change. Each gains one direct
helper, `pm3.2i0`. Both still use `pm3.2i` elsewhere. The two verifiers
accepted the same 993,150 bytes. The cold rebuild and the archived suffix
control match SHA-256
`a9c0b63ceae6254cd8a9106617b955d3ff604bc6a5730c8b4f4cf0c6c4d36f65`.
The final audit matched all 58 axiom frames and six public export frames in
the control policies. The task ledger records the scope of the finite theorems
and the separately evaluated computational claims.

[Mathematical claims](../claims/claims.yaml) · [Final verifier and audit record](../../../artifacts/task_06/project030-window/wheel-python315.json)

<details>
<summary>Agent edit and failure diagnostics</summary>

The two accepted replies occupy 371 and 380 bytes. The corresponding
pretty-printed packets occupy 40,496 and 52,274 bytes, including their
import contracts. For the first target, deleting the final rule returned
`rejected` and `diagnostic.code=final_stack_size` at offset 54782. Sending
the replacement to the same `check-stream` process returned `accepted_locally`
after 63 checked steps and 54,720 reused steps. The one-shot `check` also
rejected the deletion, with a nonzero exit and 14,801 bytes of text on stderr.
The full expected/actual formulas account for most of the diagnostic.

</details>

<details>
<summary>Reproduce the installed-wheel result and inspect provenance</summary>

A fresh environment built the pinned seed above using the Lab lock on CPython
3.12.13. A separate CPython 3.15.2 environment installed the candidate
ProofScaffold wheel from commit `3f0c499ed868359a80795a9166843708b3c867ef`.
The wheel used for this run had SHA-256
`abd1ffab53df27258338a2842398209eb33e31b437228e8123ec735e4cf02083`.
The two environments each passed `uv pip check`. The current Lab lock and
`metamath-logic==0.0.6` both require `proof-scaffold==0.0.9`.

For the worker provenance, join each packet's `proof_window` to the archived
response's `replace_steps`. The assignment in `handoff.json` binds the packet
and response digests. Its `verification_sha256` binds the verifier record.

To replay from the checked-out suffix control, set `CONTROL` to its seed,
task and policies, `REC` to the archived window evidence, and `RUN` to a
fresh directory. Set `WHEEL` and `KNIFE` to absolute paths.

```sh
uv venv --python 3.15 "$RUN/env"
uv pip install --python "$RUN/env/bin/python" "$WHEEL"
uv pip check --python "$RUN/env/bin/python"
"$RUN/env/bin/python" -I -m skfd.proof.agent_handoff integrate "$CONTROL/task.json" \
  "$REC/responses/dc_parity_table.json" "$REC/responses/dc_payer_bijection_table.json" \
  --knife "$KNIFE" --out "$RUN/final"
```

[Installed-wheel verification record](../../../artifacts/task_06/project030-window/wheel-python315.json) · [Worker responses and original receipt](../../../artifacts/task_06/project030-window) · [ProofScaffold wheel gate](https://github.com/epistemic-frontier/proof-scaffold/pull/97)

</details>

## Middle edit control

With the same seed and verifier versions, pass `--position middle` to the
updated replay implementation. Use a fresh output directory. Each worker
edits the single `pm3.2i` occurrence closest to the midpoint of its proof.

| Target | Edit offset | First error offset | Prefix steps replayed | Steps from deletion through error | Steps for successful replacement |
| --- | ---: | ---: | ---: | ---: | ---: |
| dc_parity_table | 27,577 | 28,652 | 57 | 1,076 | 27,263 |
| dc_payer_bijection_table | 26,900 | 28,429 | 20 | 1,530 | 26,647 |

Offsets are zero-based. In both cases the first failure occurred when a later
`pm3.2i` expected `wff` and received `|-`. A fresh full local check returned
the same diagnostic, and mmverify and knife each rejected the corresponding
deleted monolith. The successful replies remained 371 and 380 compact bytes.
They changed one instruction while the checker replayed the remainder of
each proof. Five warm samples per outcome gave median rejection times of
5.72 / 3.87 ms and acceptance times of 102.81 / 52.40 ms on this run.

Both tools verified the integrated replacements, and the cold rebuild produced
the same SHA-256, `25254758059b41ea591dd6e2b7b122b02f22440c3ee74eb114e3113abe18eb7b`.
This run uses scripted workers in sequence and the pinned control's regression
policies.

[Middle run evidence](../../../artifacts/task_06/project030-middle) · [Replay implementation](https://github.com/epistemic-frontier/proof-scaffold/blob/6d572e1ad4ac48e02ea608c7c85c424854afc8f5/benchmarks/project030/task06_handoff.py)

## Two live workers

Two host agent tasks worked on separate theorem windows of the same verified
seed. The coordinator selected the nearest middle occurrence of `mpbir` in
the parity proof and `id` in the bijection proof. Each packet admitted three
additional helpers. Each worker received only its own packet path, the task,
an interpreter and a separate destination. The assignment asked it to derive
a different single-label replacement from the contracts and test a deletion
before submitting its repair in the same resident checker.

| Worker | Target | Offset and accepted edit | Reused prefix | Checked for deletion / repair |
| --- | --- | --- | ---: | ---: |
| `/root/parity_worker` | dc_parity_table | 27,456: `mpbir` to `mpbir0` | 27,456 | 1 / 27,327 |
| `/root/bijection_worker` | dc_payer_bijection_table | 26,776: `id` to `id0` | 26,752 | 25 / 26,775 |

Both workers reported matching ordered hypothesis formulas, conclusions
and DV requirements for the old and replacement rules. Their reported UTC
work intervals overlapped from 05:13:07 to 05:13:24 on 2026-12-10. These are
host task intervals; checker CPU parallelism and throughput were not timed.

The coordinator matched each reported SHA-256 to the exact received bytes
and independently replayed each deletion/repair pair. Deletion first failed
at `notnoti` at each edited offset: a floating type mismatch in the first
theorem and an essential hypothesis mismatch in the second. Fresh checks
without prefix reuse reproduced the diagnostics. Both full verifiers also
rejected each deleted monolith and named its target.

Supplying the replies in reverse manifest order produced an accepted
993,150-byte artifact. Both the final digest and the cold-rebuild digest
were `6b131082c6a7a6a569ba9ffa5c47b4ee4d50ac0216992d3727cf217ef5968323`.
The host task log links workers to response hashes. The verification record
covers logical acceptance under the pinned seed's regression policies.
This run exercises independent assignments and one joint release.

### Replay the live submissions

Use the locked seed and the two policy files generated by the preceding
Task 06 control. Place them beside a copy of the archived live task in a fresh
working directory. From the pinned ProofScaffold checkout, set `LIVE` to
that directory and `REC` to the absolute live evidence directory:

```sh
.venv/bin/python -m skfd.proof.agent_handoff dispatch "$LIVE/task.json" --knife "$KNIFE" --out "$LIVE/packets"
.venv/bin/python -m skfd.proof.agent_handoff integrate "$LIVE/task.json" \
  "$REC/responses/dc_payer_bijection_table.json" "$REC/responses/dc_parity_table.json" \
  --knife "$KNIFE" --out "$LIVE/final"
```

Compare the artifact digest to the recorded value. Binary and Python
versions contribute to the verification record's own digest.
[Assignments, exact replies, host task references, and receipts](../../../artifacts/task_06/project030-live) · [Pinned handoff implementation](https://github.com/epistemic-frontier/proof-scaffold/blob/9219cc4952863fef44698cc73a5a2c5877b3ddc0/src/skfd/proof/agent_handoff.py)

## Concurrent helper and caller edits

Two workers shared the verified Task 06 seed and received separate packets.
The helper worker (`/root/helper_worker`) replaced the entire proof of
`id0` with a 40-step derivation of `|- ( ph -> ph )` using `ax-1`,
`ax-2` and two applications of `ax-mp`. The caller worker
(`/root/caller_worker`) used the pinned helper contract to change step
26,776 (zero-based) of `dc_payer_bijection_table` from `id` to `id0`.
Both reported local acceptance. The archived response hashes match their
respective worker reports.

As a negative control, the coordinator committed only the caller edit in
memory and invoked the final audit. It rejected the seed helper with
`forbidden dependency: id0 -> mpd` and produced no verification record.
With both edits committed, the final audit covered 58 axiom frames, six
public frames and one additional internal helper frame. Both mmverify and
knife accepted the same 993,248 bytes. Caller-first and helper-first reply
delivery produced byte-identical artifacts under the fixed helper-first
commit order. The cold rebuild matched SHA-256
`ac30a3baa1e6d8ed00a13d92d94cf95fe663731b4da25563f15c02ac5d3692a2`.

To replay, use the pinned ProofScaffold checkout and Task 06 control inputs
above. Set `REC` to the absolute dependent-experiment evidence directory,
`CONTROL` to the directory containing the original six-frame export policy
and seed, and `RUN` to a fresh directory. The supplemental frame applies
only to this experiment.

```sh
mkdir -p "$RUN"
cp "$CONTROL/seed.mm" "$CONTROL/axioms.policy" "$REC/task.json" "$RUN/"
cat "$CONTROL/exports.policy" "$REC/helper-export.policy" > "$RUN/exports.policy"
.venv/bin/python -m skfd.proof.agent_handoff integrate "$RUN/task.json" \
  "$REC/responses/dc_payer_bijection_table.json" "$REC/responses/id0.json" \
  --knife "$KNIFE" --out "$RUN/final"
```

[Dependent experiment inputs, worker responses and verification receipts](../../../artifacts/task_06/project030-dependent)

## Conflicting attempts on the same snapshot

This scripted workspace replay opens attempts for the two existing identity
theorems, `id` and `id0`. Each candidate proves its unchanged statement by
applying the other theorem to `wph`. The replay checks both candidates before
committing either. It runs each commit schedule from the same pinned seed.

| First commit | Cycle at second commit | Recovered normal artifact |
| --- | --- | ---: |
| `id` calls `id0` | `id0 → id → id0` | 4,488,122 bytes |
| `id0` calls `id` | `id → id0 → id` | 993,198 bytes |

In both runs, each attempt initially passed. The second commit rejected the
cycle and left the emitted bytes identical to the state immediately after the
first commit. Rechecking the open attempt returned the same cycle. Replacing
its two steps with the archived 40-step axiom derivation closed the obligation.
Both final artifacts passed mmverify, knife, the 58-axiom and eight-frame audit,
and a cold rebuild. Neither identity theorem reached `mpd`.

The two recoveries intentionally produce different final dependency graphs.
In the larger artifact the earlier declaration calls a later helper. The
pinned emitter defers affected theorems and restores their scope frames.
This run measures output size for these two graphs. The controlled schedules
exercise the commit boundary without measuring thread scheduling or throughput.

Use the pinned Project 030 interpreter from the dependent experiment, the
original six-export control directory, and a fresh output directory:

```sh
"$SCAFFOLD/.venv/bin/python" "$LAB/artifacts/task_06/project030-cycle/replay.py" \
  "$CONTROL" "$KNIFE" "$RUN"
```

[Replay and per-schedule verification receipts](../../../artifacts/task_06/project030-cycle)

### Where the forward-reference artifact grows

Replaying both recovered graphs reproduces the archived release digests. Each
normal artifact contains 1,863 theorems and 180,601 RPN label occurrences.
The earlier theorem calling the later helper adds 3,494,924 bytes in this
workload. The replay accounts for every emitted byte after dual verification.

| Component | Earlier calls later (bytes) | Later calls earlier (bytes) | Increase (bytes) |
| --- | ---: | ---: | ---: |
| Floating hypotheses (`$f`) | 2,356,297 | 1,588 | 2,354,709 |
| Variable declarations (`$v`) | 634,781 | 371 | 634,410 |
| RPN labels and their internal spaces | 1,198,129 | 769,582 | 428,547 |
| Essential hypotheses (`$e`) | 155,680 | 88,688 | 66,992 |
| Scope delimiters | 21,468 | 11,202 | 10,266 |
| Remaining bytes (constants, axioms and theorem statements outside the RPN payload) | 121,767 | 121,767 | 0 |
| **Total** | **4,488,122** | **993,198** | **3,494,924** |

Restoring a frame for each of 1,710 delayed theorems emits 90,885 extra
floating declarations. Floating and variable declarations together account for
85.5% of the increase. Longer proof text accounts for 12.3% with the same
number of steps. A frame-size optimization can be evaluated against this
baseline while retaining the original mandatory frame, proof-only hypotheses
and disjoint-variable checks.

The replay command above also writes `emission-profile.json`. Its `rpn`
bucket counts bytes between the space following `$=` and the space preceding
`$.`; the remaining theorem bytes belong to `$p`. All other statement and
scope counts include their complete lines and terminating newlines. These
counts describe the pinned emitter's normal text layout.

[Machine-readable byte counts and artifact hashes](../../../artifacts/task_06/project030-cycle/emission-profile.json)

### Projected delayed frames

The candidate emitter restores the variables needed by the conclusion, every
active essential premise and any floating hypothesis referenced by the edited
proof. It preserves the active disjointness pairs among these variables. A
ProofScaffold regression covers a proof-only dummy variable and its required
disjointness pair.

| Task 06 normal artifact | Original bytes | Projected bytes | RPN steps |
| --- | ---: | ---: | ---: |
| Earlier calls later | 4,488,122 | 1,560,078 | 180,601 |
| Later calls earlier | 993,198 | 993,198 | 180,601 |

For the forward reference, floating declarations fell from 90,951 to 5,699.
The artifact shrank by 2,928,044 bytes (65.2%). The reverse-direction
control reproduced its original SHA-256. In both cases the replay compared all
1,863 theorem frames and all 58 axiom frames with the verified seed, reproduced
the cold-build digest and verified the released bytes with mmverify and knife.

To reproduce, use the replay command above with ProofScaffold at
`cae810e297af6307f4f86252133b76df14ef7766`, a fresh output directory and
the additional flag `--projected`. The default replay still checks the
original emitter's archived digests.

[Emitter change](https://github.com/epistemic-frontier/proof-scaffold/pull/63) ·
[Projected byte counts and release receipts](../../../artifacts/task_06/project030-cycle/projected)

### Compressed release on the same committed edits

For each recovery schedule, the replay verifies the normal artifact and then
asks the same workspace to emit and verify a compressed release. Both use the
same committed edits, approved axioms, expected exports and forbidden dependency
policy. Each release reproduces its own digest on cold rebuild.

| Delayed frame emitter | Dependency direction | Normal bytes | Compressed bytes | Reduction from normal |
| --- | --- | ---: | ---: | ---: |
| Original | Earlier calls later | 4,488,122 | 3,395,174 | 24.4% |
| Projected | Earlier calls later | 1,560,078 | 554,210 | 64.5% |
| Original | Later calls earlier | 993,198 | 328,653 | 66.9% |
| Projected | Later calls earlier | 993,198 | 328,653 | 66.9% |

The codec compresses proof bodies. Repeated scope declarations in the original
forward-reference artifact still occupy bytes after encoding. Projection and
compression together reduce that artifact by 87.7% relative to the original
normal release. The reverse-direction control has the same compressed SHA-256
under both emitter revisions.

All 1,863 theorem bodies use Metamath compressed syntax. For each theorem the
replay decodes the used label references and compares the set of direct
assertion dependencies with its normal proof. All sets match. The 1,863 theorem
frames and 58 axiom frames match the seed. Both mmverify and metamath-knife
accepted each compressed artifact.

To reproduce the four rows, run the cycle replay command once per pinned
ProofScaffold checkout with a fresh output directory each time. Use
`--compressed` with the original revision
`9219cc4952863fef44698cc73a5a2c5877b3ddc0` and
`--projected --compressed` with
`cae810e297af6307f4f86252133b76df14ef7766`. The script checks the original
and compressed digests against the receipts for the selected revision.

[Original emitter receipts](../../../artifacts/task_06/project030-cycle) ·
[Projected emitter receipts](../../../artifacts/task_06/project030-cycle/projected)

### Failure replay on a long compressed proof

The positive control is the 554,210-byte projected forward-reference release.
The fault fixture appends compressed instruction `A` to the 53,527-step
`dc_payer_bijection_table` proof. This pushes its first mandatory hypothesis
onto an already finished stack. Both mmverify and knife rejected the resulting
monolith with exit code 1. Each verifier's actual rejection was passed to
the release diagnostic driver with two different normal proof inputs.

| Normal proof supplied for replay | Outcome with each verifier | Diagnostic |
| --- | --- | --- |
| Verified 53,527-step proof | `encoding` | The single-theorem normal replay passed. |
| Same proof with the matching hypothesis appended | `proof` | `final_stack_size` at end-of-proof offset 53,528. |

Offset 53,528 is the check after the last instruction. The appended label
itself occupies zero-based offset 53,527. In both cases the driver requested
only the named theorem. Each case preserved the exact rejected bytes and
produced a development slice containing one theorem. Under the same input,
the two verifiers produced identical normal replay file digests.

To reproduce, add `--diagnostics` to the `--projected --compressed` replay
above. The output directory retains the damaged monolith, both verifier logs,
and separate rejected and replay files for each verifier and input. The
archived summary pins the relevant digests and classifications. These are
controlled faults for testing the diagnostic driver.

[Diagnostic controls and digest record](../../../artifacts/task_06/project030-cycle/projected/diagnostics.json)

### Verifier resource budgets on the projected release

Each verifier checked each of the four receipt-pinned files five times in a
fresh process. The existing Project 030 per-invocation limits were 10 seconds,
96 MiB peak RSS and 512 MiB virtual address space. All 40 positive runs passed.
Both verifiers rejected the standard malformed proof control with exit code 1
and the expected diagnostic. Adding a newline to a copy of the first input
also exercised the receipt mismatch check before any verifier ran.

| Artifact | mmverify median seconds | mmverify max RSS (KiB) | knife median seconds | knife max RSS (KiB) |
| --- | ---: | ---: | ---: | ---: |
| Earlier calls later, normal | 0.61 | 26,404 | 0.06 | 20,376 |
| Earlier calls later, compressed | 0.39 | 24,268 | 0.03 | 13,584 |
| Later calls earlier, normal | 0.55 | 24,212 | 0.04 | 14,068 |
| Later calls earlier, compressed | 0.34 | 20,944 | 0.02 | 9,008 |

The timer includes process startup and verification. It records wall time
to 0.01 seconds. Trials ran serially with alternating order on a Linux host
with a populated filesystem cache. Package build time, proof encoding and
model generation are outside this measurement.

Reproduce the projected replay above with `--compressed --save-artifacts`.
Use the retained output directory as `RUN` and the archived projected
directory as `RECEIPTS`. Run the benchmark at the pinned revision:

```sh
"$SCAFFOLD/.venv/bin/python" "$SCAFFOLD/benchmarks/project030/task06_verifier_budget.py" \
  "$RUN" "$RECEIPTS" "$KNIFE" > verifier-budget.json
```

[All trials, limits and tool hashes](../../../artifacts/task_06/project030-cycle/projected/verifier-budget.json) ·
[Benchmark revision](https://github.com/epistemic-frontier/proof-scaffold/blob/1ddd554d8c14dd4a06b02f53cf1245c7fdfe1530/benchmarks/project030/task06_verifier_budget.py)

### Paired resident full recheck and prefix reuse

Replay the archived one-step edits on both long table proofs. B checks from
the first RPN instruction. C resumes at a valid checkpoint before the edit.
Both modes check the same starting proof before timing. Every candidate
forks that initial revision, so a preceding deletion or repair cannot warm
the next candidate's suffix. Each mode runs 20 trials per case, alternating
which mode goes first. The timer includes the fork, patch and local check.
Snapshot loading, the initial proof check, JSON transport and release
verification are outside the timer.

Both modes accepted all four replacements and rejected all four deletions.
For every pair, the complete diagnostic (code, offset, rule, expected and
actual formulas) and stopping point matched. Middle deletions first failed
at a later rule's floating-type check. Suffix deletions reached the final
stack-size check. The table reports median latency; the archive also includes
p95, every timing sample, and a digest of each full rejection diagnostic.

| Target | Edit | B steps | C steps | B p50 (ms) | C p50 (ms) |
| --- | --- | ---: | ---: | ---: | ---: |
| dc_parity_table | middle delete | 28,653 | 1,133 | 44.76 | 2.69 |
| dc_parity_table | middle replace | 54,783 | 27,263 | 88.56 | 52.42 |
| dc_payer_bijection_table | middle delete | 28,430 | 1,550 | 44.01 | 3.28 |
| dc_payer_bijection_table | middle replace | 53,527 | 26,647 | 84.87 | 49.25 |
| dc_parity_table | suffix delete | 54,782 | 62 | 81.30 | 0.74 |
| dc_parity_table | suffix replace | 54,783 | 63 | 88.23 | 5.72 |
| dc_payer_bijection_table | suffix delete | 53,526 | 22 | 79.06 | 0.73 |
| dc_payer_bijection_table | suffix replace | 53,527 | 23 | 84.25 | 5.54 |

Suffix replacement rechecks at most 63 instructions here. Middle replacement
still checks over 26,000 instructions in either target. The repeated candidates
measure local latency with a resident seed; these samples do not estimate
distinct-candidate search throughput.

To reproduce, use the pinned ProofScaffold interpreter at
`1ddd554d8c14dd4a06b02f53cf1245c7fdfe1530`,
the Task 06 control's `seed.mm`, and this Lab checkout:

```sh
"$SCAFFOLD/.venv/bin/python" "$LAB/artifacts/task_06/project030-prefix/compare.py" \
  "$CONTROL/seed.mm" > prefix-comparison.json
```

[Paired comparison script and raw results](../../../artifacts/task_06/project030-prefix)

### Cost of collecting dependencies after a successful edit

The workspace computes direct dependencies before testing for cycles. On 50
accepted payer-table suffix edits, cProfile attributed 0.887 s cumulative to
the baseline generator filtering repeated RPN labels, out of a 1.172 s profiled
batch. Only 0.023 s cumulative was spent checking the 23-instruction suffixes.
The candidate collects distinct proof labels before looking them up in the
import table. It still reads the full proof and checks the current dependency
graph on each acceptance.

Rerunning the paired benchmark without profiling gave the following warm
latencies. All eight edit cases matched the baseline's status, diagnostic
digest and checked/reused step counts in both modes.

| Successful suffix replacement | Previous p50 / p95 (ms) | Candidate p50 / p95 (ms) | Rechecked steps |
| --- | ---: | ---: | ---: |
| dc_parity_table | 5.72 / 14.35 | 2.07 / 3.13 | 63 |
| dc_payer_bijection_table | 5.54 / 8.00 | 1.99 / 2.56 | 23 |

These figures cover local edits on this warmed seed. Middle replacements
still replay over 26,000 steps. In the payer-table middle replacement, p50
improved but p95 was higher in this run. Deletion rejections skip dependency
collection. Re-integrating the two accepted suffix edits reproduced the
archived verifier receipt byte for byte, including the cold rebuild digest.

Use the preceding paired benchmark command for raw timings. For the separate
cProfile trace, run `profile_suffix.py` from the same directory with the same
seed and interpreter. Compare the baseline at
`949c05b75de8882f5107fe5b0a0cc64deec2e137` and the candidate at
`d416ff76f5ea00d6b9ca3f3bce22b1f86267fa4d`.
[Candidate samples](../../../artifacts/task_06/project030-prefix/distinct-labels.json) ·
[Implementation](https://github.com/epistemic-frontier/proof-scaffold/pull/66)

### Updating direct dependencies on a local patch

The next candidate carries an occurrence count for each directly referenced
import. Forks share the initial counts, and a short patch copies the index
and updates counts for the removed and inserted labels. Removing the last
occurrence drops the edge. A large rewrite discards the index and rebuilds
it on acceptance. Cycle checks at local acceptance and commit still consult
the current workspace graph.

Using the same seed and paired benchmark, all eight cases retained their
verdict, full diagnostic digest and B/C step counts from the distinct-label
baseline. Times below are for the warm prefix-reuse path.

| Accepted suffix replacement | Distinct-label scan p50 / p95 (ms) | Patch counts p50 / p95 (ms) |
| --- | ---: | ---: |
| dc_parity_table | 2.07 / 3.13 | 1.37 / 1.80 |
| dc_payer_bijection_table | 1.99 / 2.56 | 1.31 / 1.42 |

These times include the fork, immutable proof-tuple edit and local check.
Only dependency maintenance avoids revisiting the untouched proof tokens.
Middle replacements still rechecked 26,647 or 27,263 steps. Their candidate
p50 values were 44.01 and 45.89 ms respectively; payer-table middle p95 rose
from 80.19 to 87.94 ms in these 20 trials.

Reproduce with the paired benchmark command and ProofScaffold revision
`6d5f145f4f1cc6e606127fabbf07b966eb24670b`. The full suffix handoff also
reproduced the archived dual-verifier and cold-rebuild receipt byte for byte.
[All candidate samples](../../../artifacts/task_06/project030-prefix/patch-dependency-counts.json) ·
[Implementation and regression test](https://github.com/epistemic-frontier/proof-scaffold/pull/67)

### Where warm middle edits spend their time

On the same ProofScaffold revision `6d5f145f4f1cc6e606127fabbf07b966eb24670b`,
the paired benchmark timed three public operations separately. Each trial
forks the accepted parent, applies its one-token edit, and calls `check()`.
Rollback and destruction of the child occur outside the timed window. The
edit phase includes tuple construction, checkpoint invalidation and dependency
count updates. The check includes RPN replay and, on acceptance, the workspace
cycle check. The timer cannot attribute time within either operation.

| Accepted edit, warm mode C | Rechecked steps | Fork p50 (ms) | Edit p50 (ms) | Check p50 (ms) | Total p50 (ms) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Parity, middle | 27,263 | 0.031 | 0.827 | 44.330 | 45.155 |
| Payer, middle | 26,647 | 0.030 | 0.798 | 42.495 | 43.339 |
| Parity, suffix | 63 | 0.027 | 0.661 | 0.350 | 1.066 |
| Payer, suffix | 23 | 0.025 | 0.591 | 0.325 | 0.940 |

Across 20 repetitions per case and mode, the median within-trial share
spent in the check was 98.1% for both accepted middle edits. For middle
deletions the checker stopped early with the archived diagnostic after
1,133 and 1,550 steps respectively. All eight cases reproduced the previous
verdict, diagnostic digest and work counters in modes B and C.
Individual phase medians and total medians are computed independently.

For these two middle repairs, profile the replay loop or measure how soon
the edited stack reaches the original state on the unchanged suffix.
The short suffix repairs have a different cost distribution. This run
measures local feedback only and makes no new release-verification claim.
Repeat the paired benchmark command above with this revision of
`compare.py`. Raw samples list each trial's fork, edit and check times in
the order named by `phase_columns`.
[Phase timings](../../../artifacts/task_06/project030-prefix/edit-phases.json)

### Reusing a closed suffix after stack convergence

The optional S mode checks the edited proof from the last valid prefix.
For an equal-width edit it may stop replay at a checkpoint beyond the edit
when the complete stack and open-hole state match the closed parent proof.
The remaining tokens occupy the original offsets in the same session.

| Accepted middle edit | C checked steps | S checked steps | C p50 / p95 (ms) | S p50 / p95 (ms) |
| --- | ---: | ---: | ---: | ---: |
| Parity | 27,263 | 64 | 44.95 / 47.33 | 1.29 / 1.77 |
| Payer | 26,647 | 64 | 43.58 / 79.66 | 1.42 / 1.85 |

All three modes reached identical verdicts and diagnostics on the eight
cases. The four deletion controls and both successful final-token edits
checked the same number of steps in C and S. Time differences for these
controls include run variability. Each mode ran 20 trials per case with
rotating execution order. Timings cover warmed local feedback on one host.
Both S middle edits were also committed to a single workspace and verified
with mmverify and knife. The resulting receipt, including the cold rebuild
digest, was byte-identical to the archived middle run.

Use the paired benchmark command above with `--compare-suffix` and
ProofScaffold revision `8263e40` to run B (full check), C (prefix reuse)
and S (prefix plus suffix reuse).
[All samples](../../../artifacts/task_06/project030-prefix/converged-suffix.json) ·
[Release receipt](../../../artifacts/task_06/project030-middle/verification.json) ·
[ProofScaffold implementation](https://github.com/epistemic-frontier/proof-scaffold/pull/68)

### Length-changing edits in an unchanged suffix

For each long theorem, the benchmark finds the `wph id` nearest its archived
middle window, expands those two tokens to the seed's 14-token proof of
`id`, then measures the inverse edit on the checked expanded parent. Both
operations move the remaining proof by 12 positions. Mode S compares the
full stack and hole state at translated checkpoints. Mode C resumes from
the valid prefix and mode B rechecks the whole candidate.

| Warm middle edit | C checked | S checked | C p50 (ms) | S p50 (ms) |
| --- | ---: | ---: | ---: | ---: |
| Parity, expand | 27,339 | 76 | 44.53 | 1.25 |
| Parity, contract | 27,327 | 52 | 44.99 | 1.16 |
| Payer, expand | 26,723 | 76 | 43.44 | 1.24 |
| Payer, contract | 26,711 | 52 | 43.98 | 1.18 |

All three modes accepted all four edits over 20 trials per mode and case,
with rotating order on one host. Timings cover fork, edit and local check.
These candidates deliberately preserve the formula at the end of the edit.
For each theorem the expanded S candidate was committed to the same
workspace. Audit, mmverify and knife accepted the resulting artifact, and
the independent cold rebuild reproduced its digest.

With ProofScaffold at `8ffda4d98799638fe6ae16fac1fbabab59ddac2f`, run
`python artifacts/task_06/project030-prefix/shifted.py SEED --knife KNIFE --receipt OUT.json`
from Proof Lab. Use the Task 06 seed directory containing the axiom and export policies.
[Raw samples](../../../artifacts/task_06/project030-prefix/shifted.json) ·
[Verification receipt](../../../artifacts/task_06/project030-prefix/shifted-verification.json) ·
[Implementation](https://github.com/epistemic-frontier/proof-scaffold/pull/69)

### Resident worker feedback with optional suffix reuse

The same pinned middle responses were sent over stdin to the worker CLI.
Each mode started one process per target and alternated deletion and repair
for eleven requests. Round trips include pipe I/O, JSON handling, response
binding, policy checks, proof editing and checking. The first request
includes startup. The medians below use five warm requests per outcome on
one host. The default mode ran first and the opt-in mode second.

| Target | Repair checked steps, default / opt-in | Repair median (ms), default / opt-in | Deletion median (ms), default / opt-in |
| --- | ---: | ---: | ---: |
| dc_parity_table | 27,263 / 64 | 47.65 / 1.54 | 3.12 / 2.83 |
| dc_payer_bijection_table | 26,647 / 64 | 45.83 / 1.64 | 3.74 / 3.52 |

The deletion diagnostics matched the archived offsets and formulas. Both
native knife and bundled mmverify rejected the two deleted databases. The
integrated repairs reproduced the archived response bytes, handoff and
verification records, including the cold rebuild digest.

At ProofScaffold revision `0716983`, run the Task 06 replay command above
with `--position middle`, then repeat with `--position middle --reuse-suffix`
in a fresh output directory. These are scripted submissions to the worker
protocol. Model generation time is outside the measurements.
[Default stream samples](../../../artifacts/task_06/project030-middle/stream-prefix.json) ·
[Suffix reuse stream samples](../../../artifacts/task_06/project030-middle/stream-suffix.json) ·
[Integration receipt](../../../artifacts/task_06/project030-middle/verification.json)

### Throughput of distinct worker candidates

The Task 06 replay at ProofScaffold revision
`0716983a5ae1802209f87cd454a17ad603342ba4` selects twelve separate
`pm3.2i` sites near each archived middle window. Each widened window
admits one alternate helper. For each site the worker deletes the rule
and then replaces it with `pm3.2i0`, submitting each as an independent
edit against the seed. The resulting 48 normal proofs have distinct token
digests. Each candidate was checked on its own full monolith with both
mmverify and knife before timing the worker streams.

| Target, 24 candidates each | Candidates/s, prefix / suffix | Round-trip p95 (ms), prefix / suffix |
| --- | ---: | ---: |
| dc_parity_table | 41.7 / 436.0 | 53.06 / 3.49 |
| dc_payer_bijection_table | 42.1 / 498.9 | 51.38 / 3.44 |

Both stream modes agreed with both independent verifiers on all 24
accepted repairs and all 24 rejected deletions. Each repair checked 64
steps with suffix reuse. Every deletion reached the same error with the
same work counters and full diagnostic digest in the two modes.

The figures measure one serial batch per mode and target on one host.
An invalid warmup request completes startup before timing. Each case
includes writing the prepared response and reading one JSON line back.
Mode order is reversed for the second theorem. These scripted edits use a
50% acceptance mix and exclude model generation and final verification
from the throughput denominator.

Run `python artifacts/task_06/project030-middle/distinct_stream.py SEED KNIFE`
in the pinned ProofScaffold environment. Place the archived regression
policies beside the seed. The replay checks their digests before dispatching
the candidates.
[Candidate digests, diagnostics, timings and verifier outcomes](../../../artifacts/task_06/project030-middle/distinct-stream.json)

### One or two resident worker processes

Each trial replays the same 24 distinct candidates for one theorem. Both
configurations enable suffix reuse. The two-process variant assigns whole
deletion/repair pairs to alternating workers, keeping both work queues
balanced by verdict. The driver uses one I/O thread per worker and measures
wall time until all replies arrive. Six paired rounds alternate which
configuration starts first. Every trial starts fresh processes and warms
each with a request before timing the candidate batch.

| Target | Workers | Warm candidates/s | Workers' total PSS after batch (MiB) | Startup to ready (ms) | Startup + warm batch (ms) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Parity | 1 | 437.1 | 32.2 | 519 | 573 |
| Parity | 2 | 488.3 | 61.5 | 940 | 991 |
| Payer | 1 | 467.4 | 32.7 | 515 | 574 |
| Payer | 2 | 551.5 | 62.5 | 935 | 978 |

Values are medians over six trials per configuration. Startup plus warm
batch sums those two intervals within each trial, excluding memory sampling
and teardown. PSS is sampled from Linux smaps_rollup before and after each
batch and excludes the driver. The process affinity mask allowed two CPUs.

Across 576 replies, the target, verdict, diagnostic digest, checked steps
and reused steps matched the independently verified candidate archive.
On this host two processes improved warmed throughput by 12% and 18%
respectively. For a fresh batch of this size the extra startup time exceeded
the saved checking time. The measurements support retaining one process as
the initial configuration for these short runs. Longer-lived pools or other
CPU allocations need their own measurements.

Run `python artifacts/task_06/project030-middle/parallel_stream.py SEED` on
Linux with the same interpreter, seed, policies and ProofScaffold revision
as the distinct-candidate experiment above. The script reuses its per-proof
hashes and verifier verdicts. No new proofs are admitted by this replay.
[Timing and PSS samples](../../../artifacts/task_06/project030-middle/parallel-stream.json) ·
[Verified candidates](../../../artifacts/task_06/project030-middle/distinct-stream.json)

### Amortizing worker startup over a sustained run

Each process stays open for 96 batches of 24 requests. These are repeated
submissions of the same verified candidates. Each round starts fresh
one-worker and two-worker configurations on the same target and alternates
their order across six rounds. The clock starts before launching the worker
processes and stops at each batch's last reply. It includes the driver's
checks and memory sampling between batches. Teardown is outside the clock.

For each batch number, take the median of the six paired elapsed-time
differences (two workers minus one). The crossover is the first batch
after which that median stays negative through batch 96, including the
crossing batch. Individual rounds can cross later or never cross.

| Target | Sustained crossover (batch / requests) | Pairs faster with two at batch 96 | Median elapsed at batch 96 (s), one / two | Total worker PSS at batch 96 (MiB), one / two |
| --- | ---: | ---: | ---: | ---: |
| dc_parity_table | 85 / 2040 | 3/6 | 5.65 / 5.56 | 32.4 / 61.7 |
| dc_payer_bijection_table | 71 / 1704 | 4/6 | 5.22 / 5.06 | 32.9 / 62.7 |

At batch 96 the two-worker configuration won only seven of the twelve
individual pairs. The small elapsed-time advantage and nearly doubled
worker PSS favor keeping a single worker as the default on this host.
Median summed worker PSS increased by under 0.3 MiB from batch 1 to batch
96 for each target and configuration.

All 55,296 replies matched the archived target, verdict, diagnostic digest
and checked/reused step counts. Each theorem still contributes only 24
distinct candidate proofs. Aggregate worker PSS was sampled after warmup
and after batches 1, 8, 16 and every eighth batch thereafter. These samples
exclude driver memory and allocations between sample points.

Reproduce the experiment with the preceding Linux replay command and
`--batches 96`. The observations apply to the recorded two-CPU affinity
and candidate mix. They do not establish a general pool-size threshold.
[Per-round cumulative times and memory samples](../../../artifacts/task_06/project030-middle/sustained-stream.json)

### Step budgets at the resident worker interface

Both Task 06 targets replay their 24 distinct edits in suffix-reuse mode.
Each stream receives a fixed per-submission ceiling. For a candidate that
stops, the checker must return the exact count and the next zero-based
offset in the edited proof. The driver retries each incomplete submission
from the pinned seed in an uncapped process.

| RPN step ceiling | Accepted | Rejected with diagnostic | Incomplete and retried |
| ---: | ---: | ---: | ---: |
| 63 | 0 | 0 | 48 |
| 64 | 24 | 0 | 24 |
| 1,024 | 24 | 12 | 12 |

Every repair reached a matching suffix checkpoint on its 64th step.
Deletion errors surfaced later. Across the three ceilings, all 84 retries
and all 60 completed first attempts reproduced the previously verified
candidate verdicts, diagnostic digests and checked/reused counters. The
driver also checked each reported stopping offset against the archived
starting checkpoint plus the step allowance.

The limit bounds executed RPN steps. Parsing and validating a packet,
preparing its edit, and establishing the initial seed checkpoints still
take time outside the allowance. Retrying starts a new child and can repeat
work. A step-limit response carries no local verdict.

Run `python artifacts/task_06/project030-middle/stream_budget.py SEED`
with ProofScaffold revision `2c4b6a120d60e830abe78fe2d4d6cbbf0f776d75`
and the same pinned policies. [Counts and offsets](../../../artifacts/task_06/project030-middle/stream-budget.json) ·
[Independent verifier results for the candidate corpus](../../../artifacts/task_06/project030-middle/distinct-stream.json)

### Continuing checks across bounded requests

A resident worker with one retention slot checked the same 48 candidates
under each of the three budgets. The driver continued each incomplete
candidate to completion before sending the next one. Each resume used a
fresh token and the same step allowance. The driver checked every
suspension offset, every slice's executed count and each terminal verdict
and diagnostic against the audited candidate archive.

| Steps per slice | Additional resume requests | Total executed RPN steps | Repeated steps avoided versus an uncapped retry |
| ---: | ---: | ---: | ---: |
| 63 | 369 | 24,107 | 3,024 |
| 64 | 340 | 24,107 | 1,536 |
| 1,024 | 12 | 24,107 | 12,288 |

For each budget, the sum of executed steps matched one uninterrupted
check per candidate. The final column is the first slice's executed work
for each candidate that required resubmission in the preceding experiment.
Small slices increased protocol round trips. This experiment measures work
and protocol correctness; it does not measure elapsed-time savings.

Run `python artifacts/task_06/project030-middle/stream_resume.py SEED`
with ProofScaffold revision `688eb29e5d8089ce162ec25add6a67c458b12837`
and the pinned policies. [Per-candidate slice counts](../../../artifacts/task_06/project030-middle/stream-resume.json) ·
[Reference candidate verdicts](../../../artifacts/task_06/project030-middle/distinct-stream.json)

### Elapsed time for continuation and warm retry

Each route checks all 48 archived candidates with the same first-slice
budget and suffix reuse. Continuation uses one resident stream with a single
retained slot. Retry submits each incomplete candidate to a second, already
warm uncapped stream. The three processes are warmed before measurement.
Six paired rounds alternate route order within each target and budget.
The timer for a candidate starts just before sending its prepared response
and stops after decoding its terminal verdict. It includes control-message
construction, suspension checks and pipe round trips.

| First-slice budget | Requests for 48 candidates, retry / resume | Sum of terminal latencies (ms), retry / resume | Candidate terminal p95 (ms), retry / resume | Rounds with lower summed time for resume |
| ---: | ---: | ---: | ---: | ---: |
| 63 | 96 / 417 | 200.48 / 169.80 | 6.38 / 7.51 | 6/6 |
| 64 | 72 / 388 | 150.15 / 155.67 | 5.51 / 6.89 | 0/6 |
| 1,024 | 60 / 60 | 150.00 / 109.07 | 7.55 / 4.23 | 6/6 |

For each round the summed latency covers both separately timed theorem
runs. The table reports the median of those six sums. The nearest-rank p95
uses the 288 candidate latencies per route and budget. All 1,728 terminal
verdicts, diagnostic digests and normalized counters matched the archive.

At 63 steps every candidate needed a second request. Continuation reduced
the summed time, while slower candidates had a higher p95. At 64 steps all
24 repairs completed in one request on both routes. The remaining deletions
required many short continuations and the summed time favored warm retry.
At 1,024 steps the 12 incomplete candidates each needed one more request
on either route, and continuation reduced both metrics. Startup cost,
resident memory and model time are outside these measurements.

Run `python artifacts/task_06/project030-middle/continuation_latency.py SEED`
with the pinned ProofScaffold revision and policies from the continuation
experiment above. [Per-candidate first and terminal timings, requests and executed steps](../../../artifacts/task_06/project030-middle/continuation-latency.json)

### Separate allowances for first feedback and continuations

Each target ran the same 24 candidates through three warm suffix-reuse
streams with one retained slot each. The initial and continuation
allowances vary independently. Each of the six possible stream orders
ran once per target. The table reports the median of six sums of the 48
candidate completion times, and nearest-rank p95 over 288 candidate
observations per configuration. First feedback can be a provisional
step-limit response. Terminal feedback carries the verdict.

| First / resume step limit | Requests per 48 candidates | First feedback p95 (ms) | Terminal p95 (ms) | Summed terminal time (ms) |
| --- | ---: | ---: | ---: | ---: |
| 64 / 64 | 388 | 2.02 | 6.94 | 153.13 |
| 64 / 1,024 | 82 | 1.87 | 4.08 | 108.29 |
| 1,024 / 1,024 | 60 | 3.48 | 3.91 | 104.26 |

With the initial ceiling fixed at 64 steps, the larger continuation
allowance removed 306 requests and reduced summed time by 29%. The two
64-step configurations execute the same first slice; the small difference
between their first-feedback timings is subject to measurement variability.
The fixed 1,024-step stream gave the shortest completion time here, with a
higher p95 latency to first feedback than the mixed stream. These measurements
exclude startup and model generation. They cover one host and this candidate mix.

All 864 terminal replies matched the audited verdicts, diagnostic digests
and normalized work counters. Every configuration executed 24,107 RPN
steps per 48 candidates. Reproduce with
`python artifacts/task_06/project030-middle/resume_allowance.py SEED`
using ProofScaffold revision `792e5e00f2a95ec3bff47e789550627955203927`
and the archived regression policies.
[Paired timing samples and run order](../../../artifacts/task_06/project030-middle/resume-allowance.json)

### Memory cost and lifetime of suspended candidates

Each fresh CLI worker received the same 24 distinct Task 06 edits for its
target with an initial allowance of 63 steps. Every edit suspended.
One configuration discarded each child. The other retained up to 24,
then submitted one more request to exercise the capacity bound. Both used
suffix checkpoints. Six paired trials alternated configuration order.

| Worker PSS (MiB, median) | Parity | Payer |
| --- | ---: | ---: |
| Ready, retention enabled | 32.41 | 32.92 |
| 8 candidates retained | 35.84 | 36.28 |
| 16 candidates retained | 40.33 | 40.53 |
| 24 candidates retained | 44.73 | 45.75 |
| After cancelling all 24 | 34.74 | 34.29 |
| After refilling all 24 slots | 44.23 | 46.41 |
| After completing the refilled candidates | 37.93 | 34.95 |
| Control, after 24 discarded candidates | 32.42 | 32.93 |

Subtracting the control worker's ready-to-24 PSS growth from the retaining
worker's growth within each pair gave median differences of 12.30 and
12.81 MiB. These Linux smaps_rollup samples measure the worker process at
phase boundaries. Per-slot cost can vary with proof length, patch and stack.

At capacity, the extra request returned a step limit without a token.
After cancellation, resuming each of the 288 cancelled tokens across
the two targets and six rounds failed. All slots admitted a fresh candidate.
The driver resumed those candidates in reverse order with a 2,048-step
allowance. All 288 terminal replies matched their archived verdicts,
diagnostic digests and normalized counters. Cancelling or completing work
freed the slots, while the process retained some resident memory.

Run `python artifacts/task_06/project030-middle/suspended_memory.py SEED`
on Linux with the same policies and ProofScaffold revision
`792e5e00f2a95ec3bff47e789550627955203927`.
[Per-process PSS samples and trial order](../../../artifacts/task_06/project030-middle/suspended-memory.json)

### Allocation sites in the suspended worker

After the stream initialized the Task 06 seed and response template, a
tracemalloc replay compared live allocations with 0 and 24 retained
candidates at the same 63-step boundary. The in-process harness drives the
worker's normal JSON line handler. Snapshots follow a garbage collection
and include blocks whose allocation site is under `src/skfd`. Net sizes
are relative to each stream's ready snapshot. This attribution excludes
the existing seed, Python standard-library allocation sites and allocator
pages measured by the earlier process PSS experiment.

| Target | Net live bytes at 24 (MiB) | Edited RPN tuples (MiB) | Tuple share | Net after cancel (KiB) |
| --- | ---: | ---: | ---: | ---: |
| Parity | 11.32 | 10.03 | 88.6% | 2.57 |
| Payer | 11.08 | 9.80 | 88.4% | 2.57 |

For each target the tuple concatenation in `Attempt.replace_steps` accounts
for 24 live allocations, one per suspended edit. Each copies the sequence
of token references across the entire proof. The next three largest sites
are the retained prefix checkpoint dictionary, the fork's checkpoint copy
and the shifted suffix checkpoint index. Together they account for about
1.2 MiB per target. The zero-slot stream retained 1,064 traced bytes after
the same 24 submissions.

After all candidates were cancelled, the tuple-splice site disappeared
from the live allocation difference. Refilling the slots reproduced the
dominant allocation. Completing the refilled candidates in reverse order
returned all 48 verdicts, diagnostic digests and normalized work counters
recorded in the audited corpus. The next storage experiment can compare a
shared seed with a small patch against these full-tuple copies, measuring
both the memory held during suspension and the cost to resume checking.

Run `python artifacts/task_06/project030-middle/retained_allocations.py SEED`
using ProofScaffold revision `792e5e00f2a95ec3bff47e789550627955203927`.
[Allocation sites, source lines, block counts and phase snapshots](../../../artifacts/task_06/project030-middle/retained-allocations.json)

### Compact storage while waiting for continuation

Both arms retain all 24 candidates for a target at the 63-step boundary.
The default stores an edited RPN tuple for each child. The compact option
holds the immutable parent tuple and the edit bounds and replacement
tokens. It rebuilds the edited tuple on resume while preserving the saved
stack and checkpoint state. Each trial fills all slots, checks overflow,
cancels and refills them, then resumes the 24 candidates in reverse order.
Six fresh-process pairs alternate configuration order.

| Target | Worker PSS at 24 (MiB), default / compact | Resume p50 (ms), default / compact | Resume p95 (ms), default / compact |
| --- | ---: | ---: | ---: |
| dc_parity_table | 44.77 / 33.52 | 1.38 / 2.22 | 3.65 / 3.74 |
| dc_payer_bijection_table | 45.76 / 33.95 | 1.09 / 1.80 | 4.03 / 4.95 |

PSS is the median at the first full set of slots. Latencies cover one
resume request through its decoded terminal response with a 2,048-step
allowance. All 576 terminal replies matched the independently verified
archive, including diagnostics and normalized work counters. Compact
storage reduces memory while waiting at the cost of tuple reconstruction
on continuation. These phase samples exclude transient allocation peaks
during edits and resumes. The default remains suitable for latency-sensitive
workers.

Run `python artifacts/task_06/project030-middle/suspended_memory.py SEED --compare-compact`
with ProofScaffold revision `4662438ea634d6e9e86b6566efefc2772c66dee7`
on Linux with the pinned policies.
[Paired PSS and resume samples](../../../artifacts/task_06/project030-middle/compact-suspension.json)

### Worker RSS peaks during editing and resumption

Each of six pairs per target used fresh workers and alternated the arm order. The edit window starts after warmup and covers 24 edit-and-suspend requests. After cancellation and refill, the resume window covers the 24 continuations in reverse order. Each arm matched the archived verdicts, diagnostics and normalized step counts (576 terminal replies overall).

| Target | Edit and suspend (MiB), default / compact | Resume to completion (MiB), default / compact |
| --- | ---: | ---: |
| dc_parity_table | 51.52 / 40.07 | 51.54 / 40.17 |
| dc_payer_bijection_table | 52.30 / 40.51 | 52.97 / 40.53 |

Cells show medians of per-worker phase peaks. Immediately before each window the coordinator resets the Linux RSS high-water mark via `/proc/PID/clear_refs` (5). It takes the maximum of opening VmRSS, closing VmHWM and closing VmRSS. Raw counters are retained because Linux RSS accounting is approximate and the closing high-water reading can fall below the opening RSS. RSS counts resident shared pages in full. The earlier suspended-slot table reports PSS. These phase-level measurements exclude startup and cannot resolve the size or lifetime of an individual tuple allocation.

On these two retained queues, compact storage lowered the observed worker RSS peak in both windows. The earlier paired latency experiment quantifies the additional time spent resuming compact candidates.

Reproduce on Linux with ProofScaffold `30c42426e2448ab85be9e086c3c05636515b8a87` and the pinned seed and policies:

```sh
python artifacts/task_06/project030-middle/suspended_memory.py SEED --compare-compact --phase-peaks
```

[Raw paired phase measurements](../../../artifacts/task_06/project030-middle/phase-rss.json)

### RPN replay share of candidate feedback

At ProofScaffold `65050ee216d56a8f60a4820a6925cedfeb177f63`, six fresh-process
pairs per theorem replayed the 24 distinct middle edits with suffix reuse
enabled. Each pair alternated which arm started first. Both arms timed the
parent's write/flush through reading the complete response line. The instrumented
worker also timed one call to `Attempt._check_rpn` per candidate, including
stack advancement, checkpoints and suffix convergence. The seed check was
discarded. Receipt validation happened outside the timer. All 576 terminal
replies matched the archived verdicts, diagnostic hashes and work counters.

| Target | Candidate group | Control mean round trip (ms) | Instrumented mean round trip (ms) | RPN share of instrumented round trip |
| --- | --- | ---: | ---: | ---: |
| dc_parity_table | all | 2.970 | 3.100 | 44.9% |
| dc_parity_table | accepted_locally | 2.272 | 2.227 | 16.4% |
| dc_parity_table | rejected | 3.754 | 3.920 | 59.9% |
| dc_payer_bijection_table | all | 2.581 | 2.866 | 38.1% |
| dc_payer_bijection_table | accepted_locally | 1.976 | 2.129 | 14.9% |
| dc_payer_bijection_table | rejected | 3.225 | 3.473 | 53.3% |

Cells give medians across six rounds. Each round uses the mean latency and
the ratio of summed inner time to summed round-trip time for the indicated
group. The deletion/repair mix is fixed at 50/50. Longer replays on rejected
candidates account for much of the opportunity. With zero boundary cost, a
hypothetical 2× speedup of the entire RPN section would reduce mixed
round-trip time by roughly 19–22% at these measured shares. A native
prototype needs an uninstrumented Python/native comparison to establish any
actual gain. The control and instrumented timings above are both Python.
The timed path excludes model generation, process startup and full verification.

Run `python artifacts/task_06/project030-middle/replay_share.py replay SEED`
with the pinned seed and policies.
[Per-candidate timings](../../../artifacts/task_06/project030-middle/replay-share.json) ·
[Independent candidate receipts](../../../artifacts/task_06/project030-middle/distinct-stream.json)

### Python and PyO3 checkpoint-block replay

The first native prototype at ProofScaffold `6aa220e475a0a3ca4825cc105417fefb5a44d7e3`
retains the 20 imported rule frames per target in Rust. Each application of
the batch kernel takes labels and a string-valued formula stack through
PyO3 and returns its stack to Python. The Python worker retains the regular
and shifted checkpoints and tests suffix convergence. Both paths run the
same JSON protocol and workspace graph checks.

Each of six pairs used fresh processes, alternated arm order and ran the
same 24 distinct candidates per theorem with suffix reuse and no step
budget. Timing starts at request write and ends when the full reply is
read. Startup, the seed check and final release verification are excluded.
The table gives medians of per-round mean milliseconds, plus the median of
the six paired native/Python time ratios.

| Target | Candidate group | Python (ms) | PyO3 (ms) | Paired time ratio |
| --- | --- | ---: | ---: | ---: |
| dc_parity_table | mixed | 2.57 | 151.44 | 58.7× |
| dc_parity_table | accepted_locally | 1.86 | 10.35 | 5.7× |
| dc_parity_table | rejected | 3.31 | 292.47 | 88.2× |
| dc_payer_bijection_table | mixed | 2.38 | 126.31 | 54.6× |
| dc_payer_bijection_table | accepted_locally | 1.83 | 10.16 | 5.8× |
| dc_payer_bijection_table | rejected | 2.92 | 242.49 | 85.0× |

All 576 terminal results matched the independently verified candidate archive
on verdict, diagnostic digest and checked/reused steps. A separate integration
in each mode applied the two archived middle repairs under their original
manifest. Both artifacts and cold rebuilds matched the archived SHA-256
`25254758059b41ea591dd6e2b7b122b02f22440c3ee74eb114e3113abe18eb7b`.
Both mmverify and knife passed on the two releases.

The native arm took longer in every paired round on both the accepted and
rejected groups. Keep the Python worker for this workload and stop migration
at this prototype. The candidate boundary includes stack conversion, string
allocation, native replay and checkpoint handling. These measurements cannot
isolate their individual costs. The result applies to this checkpoint-block
design on these two theorems. A future design keeping interned formulas,
the proof stack and checkpoints together across the candidate would require
its own end-to-end comparison.

Build the locked release extension using the [prototype instructions](https://github.com/epistemic-frontier/proof-scaffold/blob/6aa220e475a0a3ca4825cc105417fefb5a44d7e3/benchmarks/project030/native/README.md).
Use the same Python environment for both arms. The recorded run used
PyO3 0.24.2, rustc 1.97.1 and `PYTHONHASHSEED=7`.

```sh
PYTHONHASHSEED=7 python artifacts/task_06/project030-middle/native_comparison.py \
  SEED /path/to/benchmarks/project030/native/worker.py "$SKFD_RPN_EXPERIMENT" KNIFE
```

[Individual candidate timings and dual-verifier records](../../../artifacts/task_06/project030-middle/native-comparison.json)

### Single-patch replay with shared integer checkpoints

At [ProofScaffold 68e20d7](https://github.com/epistemic-frontier/proof-scaffold/tree/68e20d70910d9680ef2bdc5adfefcab8e7d19e8a/benchmarks/project030/native), one PyO3 call restores a working stack, applies a closed patch and checks for suffix convergence. The coordinator checks the seed once and packs the proof, deduplicated formulas and stack references into a sealed Linux memfd. Each separately launched worker maps it read-only. Graph checks and candidate proof materialization still run in Python. The private control uses the same integer representation and native code, and forces a physical copy of every mapped page before timing.

For each theorem and worker count, six fresh-process rounds cover all six arm orders. Each round distributes the same 12 deletion/repair pairs among the workers. All 1,728 terminal responses match the independent archive on verdict, diagnostic hash and checked/reused counts. The release check integrates the two original accepted responses with both shared images attached. Its 993,150-byte artifact and cold rebuild reproduce the archived SHA-256 `25254758059b41ea591dd6e2b7b122b02f22440c3ee74eb114e3113abe18eb7b`; mmverify and knife both pass.

| Target | Workers | Implementation | Worker PSS (MiB) | Image PSS (MiB) | Round-trip p50 (ms) | Candidates/s |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| dc_parity_table | 1 | python | 32.49 | 0.00 | 2.97 | 335.75 |
| dc_parity_table | 1 | private | 35.35 | 0.72 | 1.43 | 641.93 |
| dc_parity_table | 1 | shared | 35.34 | 0.72 | 1.32 | 721.13 |
| dc_parity_table | 4 | python | 119.52 | 0.00 | 7.06 | 441.29 |
| dc_parity_table | 4 | private | 128.32 | 2.89 | 3.87 | 712.94 |
| dc_parity_table | 4 | shared | 126.13 | 0.72 | 4.21 | 773.16 |
| dc_payer_bijection_table | 1 | python | 32.98 | 0.00 | 2.02 | 423.47 |
| dc_payer_bijection_table | 1 | private | 35.29 | 0.69 | 1.31 | 715.47 |
| dc_payer_bijection_table | 1 | shared | 35.29 | 0.69 | 1.17 | 827.99 |
| dc_payer_bijection_table | 4 | python | 121.46 | 0.00 | 5.98 | 465.03 |
| dc_payer_bijection_table | 4 | private | 128.06 | 2.75 | 4.28 | 782.69 |
| dc_payer_bijection_table | 4 | shared | 126.00 | 0.69 | 4.97 | 701.97 |

Memory columns are medians of summed worker PSS after warmup. Image PSS is the subset charged to the checkpoint mappings in Linux smaps. The coordinator, unreferenced file-cache pages and peak memory during construction are outside these totals. Round-trip p50 is the median of the six within-round medians. Throughput is the median completed batch rate. Neither latency nor throughput includes snapshot construction, worker startup or release verification. The raw record includes single-run image preparation times and worker warmup times.

The private/shared comparison isolates page sharing. Four workers retain about one physical checkpoint image in shared mode, compared with four private copies. The resulting saving is a few MiB for the whole group. The Python comparison also changes stack representation, checkpoint ownership and the number of language-boundary crossings, so it cannot attribute a speed difference to mmap alone.

At four workers, page sharing cut checkpoint image PSS by about 75% and
total worker PSS by 2.19 MiB (parity) and 2.06 MiB (payer) relative to
the private packed arm. Both shared groups still consumed more total PSS
than the Python baseline. Single-worker shared p50 fell from 2.97 to
1.32 ms and from 2.02 to 1.17 ms versus Python. The private packed
arm also improved on Python. Sharing alone yielded no consistent throughput
advantage across the two targets. Keep this an opt-in experiment for the
closed, single-patch workload; process startup, per-worker environment
memory and broader rule coverage matter for deployment.

To reproduce on Linux, build the locked PyO3 extension at the revision above and use its Python environment with the pinned Task 06 seed and policies.

```sh
PYTHONHASHSEED=7 python artifacts/task_06/project030-middle/shared_checkpoints.py \
  SEED /path/to/benchmarks/project030/native/shared_worker.py "$SKFD_RPN_EXPERIMENT" KNIFE
```

[Per-worker memory, per-candidate times and release record](../../../artifacts/task_06/project030-middle/shared-checkpoints.json)

### Checking edits directly against the shared seed

Two changes can be measured independently on the same Linux checkpoint image. The new worker selects a context-local attempt implementation and keeps each candidate as an interval of the seed plus replacement labels. Rust consumes the same image format and replay code used in the previous experiment. Python checks graph policy before returning the verdict and materializes the accepted proof at commit. Enabling a complete-proof result cache can also request the tuple. [ProofScaffold implementation](https://github.com/epistemic-frontier/proof-scaffold/tree/ca6129e103cf28c0e5561ea1a26278912a493097/benchmarks/project030/native)

The four arms use the same current Python session and queue code. `python` runs the standard checker. `v2` loads the byte-pinned shared adapter from the previous experiment. `eager` uses the new adapter with ordinary Python edit preparation, including assembling the full proof. `splice` uses the same adapter and checks the edit directly. Each target and worker count ran four fresh-process rounds. The order balances position and preceding arm across rounds. The process affinity included two logical CPUs.

| Target | Workers | Arm | Ready worker PSS (MiB) | Round-trip p50 (ms) | Round-trip p95 (ms) | Candidates/s |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| dc_parity_table | 1 | python | 32.55 | 2.54 | 4.30 | 363 |
| dc_parity_table | 1 | v2 | 35.40 | 1.74 | 3.31 | 506 |
| dc_parity_table | 1 | eager | 31.75 | 1.39 | 2.40 | 641 |
| dc_parity_table | 1 | splice | 31.75 | 0.40 | 0.55 | 2298 |
| dc_parity_table | 4 | python | 119.60 | 8.29 | 16.43 | 406 |
| dc_parity_table | 4 | v2 | 126.28 | 4.22 | 8.06 | 751 |
| dc_parity_table | 4 | eager | 111.94 | 4.52 | 10.27 | 693 |
| dc_parity_table | 4 | splice | 111.97 | 1.48 | 3.16 | 2398 |
| dc_payer_bijection_table | 1 | python | 33.03 | 2.55 | 5.69 | 325 |
| dc_payer_bijection_table | 1 | v2 | 35.29 | 1.38 | 2.27 | 668 |
| dc_payer_bijection_table | 1 | eager | 31.72 | 1.36 | 2.20 | 669 |
| dc_payer_bijection_table | 1 | splice | 31.76 | 0.33 | 0.62 | 2369 |
| dc_payer_bijection_table | 4 | python | 121.64 | 6.42 | 13.57 | 472 |
| dc_payer_bijection_table | 4 | v2 | 126.14 | 3.64 | 7.71 | 793 |
| dc_payer_bijection_table | 4 | eager | 111.84 | 4.33 | 8.80 | 676 |
| dc_payer_bijection_table | 4 | splice | 111.85 | 0.77 | 2.23 | 2742 |

Each round submits the same 24 distinct archived candidates per target. PSS sums the workers after warmup. Each latency column gives the median of the four within-round percentiles (nearest rank for p95). Throughput is the median batch rate. Startup, image construction, the coordinator and final verification fall outside these measurements. The raw record also contains after-batch PSS. Neither memory sample measures peak allocations during an edit.

The change from `v2` to `eager` saved about 14.3 MiB of ready PSS at four workers for each target. Its speed varied by target and worker count. Moving from `eager` to `splice` made little difference to ready PSS and increased measured throughput by 3.46–4.06× across the four configurations. Single-worker splice p95 was 0.55 ms on parity and 0.62 ms on payer. The comparison measures the combined cost of full tuple assembly and ordinary Python edit/checkpoint preparation. It does not time tuple copying in isolation.

All 1,536 replies matched the archive on target, verdict, diagnostic digest and checked/reused steps. Integrating the two archived repairs with the splice adapter reproduced the archived edit digest, the policy audit and the 993,150-byte artifact. Its SHA-256 and the cold-rebuild SHA-256 were both `25254758059b41ea591dd6e2b7b122b02f22440c3ee74eb114e3113abe18eb7b`. Both mmverify and knife returned zero. The trace covers two closed, unbudgeted, single-edit targets with DV-free imports.

To reproduce, use the pinned Task 06 seed, its adjacent policies, the ProofScaffold checkout at the implementation revision above and the matching release-built extension. Run from the Proof Lab checkout.

```sh
git -C "$SCAFFOLD" show 68e20d70910d9680ef2bdc5adfefcab8e7d19e8a:benchmarks/project030/native/shared_worker.py > /tmp/shared-worker-v2.py
PYTHONHASHSEED=7 "$SCAFFOLD/.venv/bin/python" artifacts/task_06/project030-middle/shared_checkpoints.py \
  "$SEED" "$SCAFFOLD/benchmarks/project030/native/shared_worker.py" "$SKFD_RPN_EXPERIMENT" "$KNIFE" \
  --compare-splice /tmp/shared-worker-v2.py
```

[Per-worker memory samples, per-candidate times, binary digests and release record](../../../artifacts/task_06/project030-middle/splice-feedback.json)

### Consecutive edits on one resident attempt

Each Task 06 theorem starts with one warm attempt on its verified seed. At each of 12 archived sites in increasing offset order, the worker deletes a label, checks the shortened proof, inserts its replacement, and checks again. The next edit builds on all previous changes. The worker then visits 11 sites in decreasing offset order and restores their original labels, leaving the designated archived repair in place. Each trajectory contains 12 rejected and 23 accepted revisions. The final two commits come from those live attempts. [ProofScaffold revision experiment](https://github.com/epistemic-frontier/proof-scaffold/tree/fc51720de626bd528a34ec29ec37f001f495d05f/benchmarks/project030/native)

The Python arm uses normal prefix and suffix checkpoints. Both native arms compose the identical edit interval against the same sealed image. The seed arm checks it from the common seed prefix on every call. The resume arm also remembers the last suffix where the current stack matched the seed stack. It can restore a later mapped stack while the corresponding prefix remains valid. Editing earlier discards that range.

| Target | Arm | Forward checked steps (24 edits) | Backward checked steps (11 edits) | Forward p50 (ms) | Backward p50 (ms) | All edits p95 (ms) | 35 round trips (ms) | Peak RSS (MiB) | Peak above warm RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| dc_parity_table | python | 321,613 | 641 | 19.86 | 1.40 | 49.60 | 573.04 | 41.71 | 1.88 |
| dc_parity_table | seed | 138,136 | 116,672 | 1.52 | 3.11 | 3.33 | 73.42 | 39.48 | 0.00 |
| dc_parity_table | resume | 13,208 | 116,672 | 0.88 | 3.04 | 3.33 | 56.13 | 39.49 | 0.00 |
| dc_payer_bijection_table | python | 309,031 | 704 | 21.23 | 1.39 | 47.87 | 561.74 | 42.29 | 1.85 |
| dc_payer_bijection_table | seed | 87,955 | 71,744 | 1.11 | 1.98 | 2.47 | 51.72 | 39.42 | 0.00 |
| dc_payer_bijection_table | resume | 10,899 | 71,744 | 0.63 | 1.95 | 2.10 | 37.97 | 39.46 | 0.00 |

Six fresh-process rounds cover all six orders of the three arms. The table reports medians across rounds. Each round-trip timer covers the request and JSON response through the experiment’s resident worker API. The 35-round-trip column sums those durations per round. The edit window starts after seed warmup and ends before commit. Linux high-water RSS was reset at the opening boundary. The observed peak includes that high-water reading and the two boundary RSS readings. These process totals include resident shared mappings. A small change at this granularity cannot establish an allocation bound.

Carrying the last verified suffix forward cut native checked steps by 90.4% on parity and 87.6% on payer during the ascending phase. In the descending phase each early change invalidated the saved suffix and the two native arms replayed the same number of steps. Python retained more intermediate checkpoints and checked just 641 and 704 steps during the 11 backward edits. Editing direction and the survival of a verified prefix explain why one overall latency number would hide an important limitation. The native adapter also copies and encodes the cumulative interval spanning the modified sites.

Across 1,260 timed replies, revision numbers, verdicts and complete diagnostics agreed with an independent full Python replay of each cumulative proof from step zero. Every worker committed the expected proof hash. The two resume-mode commits were integrated, audited and independently checked by mmverify and knife. Both accepted the 993,150-byte artifact. Its SHA-256 and the cold-rebuild SHA-256 matched the archive at `25254758059b41ea591dd6e2b7b122b02f22440c3ee74eb114e3113abe18eb7b`. The workload covers two closed, unbudgeted normal-RPN targets with DV-free imports.

Build the locked extension at the revision above and run from the Proof Lab checkout on Linux with the pinned seed and its two policy files.

```sh
PYTHONHASHSEED=7 "$SCAFFOLD/.venv/bin/python" artifacts/task_06/project030-middle/revision_replay.py \
  "$SEED" "$SCAFFOLD/benchmarks/project030/native/shared_worker.py" "$SKFD_RPN_EXPERIMENT" "$KNIFE"
```

[Individual edits, reference verdicts, per-round measurements and release record](../../../artifacts/task_06/project030-middle/revision-replay.json)

### Retaining earlier checkpoints for backward edits

This run repeats the preceding 35-edit trajectories with history capacities of one, four and eight verified ranges per attempt. All three arms use the same Rust binary, shared seed image and Python adapter. Each range records a current offset, the corresponding seed offset and the end of the unchanged interval. After each edit the worker discards invalid ranges, clips the survivors and selects the furthest usable mapped checkpoint. The capacity bounds distinct retained ranges in insertion order. [ProofScaffold implementation](https://github.com/epistemic-frontier/proof-scaffold/tree/f9514ab37ddb3d010a4b8f6999f8776486fb2cd6/benchmarks/project030/native)

| Target | Range limit | Backward checked steps (11 edits) | Backward p50 (ms) | Backward p95 (ms) | All 35 round trips (ms) | Peak retained metadata (bytes) | Peak worker RSS (MiB) | Peak above warm RSS (KiB) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| dc_parity_table | 1 | 116,672 | 3.10 | 5.22 | 65.34 | 188 | 39.65 | 0 |
| dc_parity_table | 4 | 87,616 | 3.19 | 3.79 | 58.11 | 632 | 39.62 | 4 |
| dc_parity_table | 8 | 63,552 | 2.72 | 3.95 | 55.27 | 1,224 | 39.60 | 4 |
| dc_payer_bijection_table | 1 | 71,744 | 1.98 | 3.33 | 41.08 | 188 | 39.59 | 0 |
| dc_payer_bijection_table | 4 | 53,952 | 1.87 | 2.86 | 39.46 | 632 | 39.59 | 4 |
| dc_payer_bijection_table | 8 | 38,336 | 1.60 | 2.88 | 37.67 | 1,224 | 39.58 | 4 |

Checked steps are deterministic sums. Timing and RSS figures are medians across six fresh-worker rounds covering all arm orders. Each within-round p95 uses nearest rank on 11 backward edits. RSS is the Linux worker high-water reading over the edit loop with the opening and closing RSS included. Timing and RSS exclude seed preparation, commit and final verification. The metadata column comes from a separate untimed replay sampled after each edit and check. It sums CPython object sizes for the tuple, its slotted records and their distinct integer objects. Sharing with other owners, allocator overhead and transient allocations affect actual memory use.

Four ranges saved about 25% of backward replay steps on both theorems. Eight saved 45.5% on parity and 46.6% on payer. Moving from one to eight ranges added 1,036 bytes of retained metadata per attempt at the sampled maximum. The 24 forward edits took the same 13,208 and 10,899 checked steps at all three limits. For the first backward edit, eight ranges cut 10,944 and 6,656 replayed steps to 64 each. For the final four backward edits the eight-range and one-range step counts were identical. The worker still encodes the full interval spanning previous edits and waits until its end before checking suffix convergence. The timing data include that work. On this trace eight ranges gave the shortest median full trajectory on both targets. Four gave the lowest backward p95 on both.

The 1,260 timed responses agreed with cold Python replay on revision, verdict and complete diagnostic. Every worker committed the expected proof hash. Every single-range checked/reused count reproduced the previous archive. The two eight-range commits reproduced the archived edit digest, policy audit and cold-rebuild hash. Both mmverify and knife accepted the 993,150-byte artifact with SHA-256 `25254758059b41ea591dd6e2b7b122b02f22440c3ee74eb114e3113abe18eb7b`.

Build the locked extension at the implementation revision above. Run on Linux with the archived seed and adjacent policies.

```sh
PYTHONHASHSEED=7 "$SCAFFOLD/.venv/bin/python" artifacts/task_06/project030-middle/revision_replay.py \
  "$SEED" "$SCAFFOLD/benchmarks/project030/native/shared_worker.py" "$SKFD_RPN_EXPERIMENT" "$KNIFE" \
  --compare-history
```

[Per-edit work, timings, memory samples and verifier receipt](../../../artifacts/task_06/project030-middle/bounded-history.json)

### Trimming restored seed labels before replay

Both arms replay the same 35 cumulative edits with an eight-range history and the same Rust extension. With trimming enabled, the worker scans backward through the replacement labels and the seed interval until they differ or one side is exhausted. Exactly matching labels can return to the implicit original suffix, shortening the payload passed to Rust and allowing an earlier stack comparison. The submitted edit still invalidates the same checkpoints. The verifier requires the full stack to match before it reuses the suffix. [ProofScaffold implementation](https://github.com/epistemic-frontier/proof-scaffold/tree/214fe2804774d3afae8e5063697f9624cc683f31/benchmarks/project030/native)

| Target | Arm | Steps checked on 11 backward edits | Steps checked on final 4 | Labels encoded on final 4 | Final 4 round trips (ms) | Backward p95 (ms) | All 35 round trips (ms) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| dc_parity_table | control | 63,552 | 40,064 | 43,636 | 14.32 | 4.48 | 54.28 |
| dc_parity_table | trimmed | 11,840 | 11,392 | 15,020 | 4.99 | 2.48 | 40.10 |
| dc_payer_bijection_table | control | 38,336 | 25,152 | 26,236 | 9.28 | 3.13 | 38.12 |
| dc_payer_bijection_table | trimmed | 5,120 | 4,672 | 5,756 | 2.57 | 1.24 | 27.67 |

Six paired rounds alternate the two arm orders, launching fresh workers each round. Latency columns show the median across rounds. Each backward p95 uses nearest rank on eleven requests. Step and label columns are totals across the indicated edits in one trajectory. Payload lengths were collected in an untimed replay that compared every composed candidate token-for-token with a freshly assembled proof. Worker round trips include Python scanning, composition and encoding as well as Rust checking. Seed warmup and final verification occur outside the timer.

Trimming reduced rechecked steps over the final four reversals by 71.6% on parity and 81.4% on payer. The first 24 forward edits had identical payloads and checked-step counts in both arms. Median worker peak RSS above warm RSS was 4 KiB for both arms on both targets. On the very last edit both trimmed workers checked 64 steps. They still encoded 3,755 and 1,439 labels respectively for a final proof that differed from its seed at only one site. The remaining prefix of matching labels is visible in those payloads.

All 840 timed replies agreed with independent cold Python replay on revision, verdict and full diagnostic. The control reproduced every archived eight-range checked/reused count. Every worker committed the expected proof hash. The trimmed commits reproduced the archived edit digest, audit and cold rebuild. Both mmverify and knife accepted the 993,150-byte artifact with SHA-256 `25254758059b41ea591dd6e2b7b122b02f22440c3ee74eb114e3113abe18eb7b`.

To reproduce, build the pinned extension and run from the Proof Lab checkout on Linux with the Task 06 seed and its adjacent policies.

```sh
PYTHONHASHSEED=7 "$SCAFFOLD/.venv/bin/python" artifacts/task_06/project030-middle/revision_replay.py \
  "$SEED" "$SCAFFOLD/benchmarks/project030/native/shared_worker.py" "$SKFD_RPN_EXPERIMENT" "$KNIFE" \
  --compare-tail
```

[Per-edit encoded lengths, checked steps, timings, memory samples and verification record](../../../artifacts/task_06/project030-middle/restored-tail.json)

### Trimming a restored prefix before integer encoding

The last revision of each Task 06 trajectory restores the seed everywhere except at the designated repair. The prior tail-only worker still passed several thousand labels to Rust for this revision. Both arms in this comparison use tail trimming, the same eight-range history and the same Rust binary. The new arm also compares the leading replacement labels with the corresponding seed interval and advances the splice start over exact matches. The original edit coordinates still drive checkpoint invalidation. [ProofScaffold implementation](https://github.com/epistemic-frontier/proof-scaffold/tree/b5b25a204a9f401b42bd8085cd1593ad8bbde2b0/benchmarks/project030/native)

| Target | Trimming | Final encoded labels | Final checked steps | Final round trip (ms) | Encoded labels over 35 edits | All 35 round trips (ms) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| dc_parity_table | tail only | 3,755 | 64 | 0.705 | 186,800 | 37.48 |
| dc_parity_table | tail + prefix | 1 | 64 | 0.374 | 183,046 | 36.39 |
| dc_payer_bijection_table | tail only | 1,439 | 64 | 0.419 | 111,141 | 26.28 |
| dc_payer_bijection_table | tail + prefix | 1 | 64 | 0.313 | 109,703 | 27.51 |

Twelve fresh-worker pairs per target alternate which arm runs first. Each timing column reports the median across the twelve runs of that arm. The timer covers the JSON request and response, splice composition and scanning, Python-to-Rust encoding, replay and the graph check. Widths are the actual numbers of integer labels supplied to the kernel, collected from a separate untimed replay. That replay also materializes every cumulative proof and compares it with the cold reference. Startup, commit and release verification occur outside the timer.

Only revision 35 had a different payload width. The two arms checked and reused the same number of RPN steps on every revision. The final round trip was faster with prefix trimming in all twelve pairs on both theorems. The median within-pair saving was 0.325 ms on parity and 0.114 ms on payer. The complete trajectory was faster in seven of twelve pairs on parity and three of twelve on payer. These measurements support a local latency benefit when a long prefix has been restored. They give no consistent overall speedup on this workload. They include all effects of the adapter option, including the extra prefix comparison and smaller encoded list.

All 1,680 timed responses matched cold Python replay on revision, verdict and diagnostic. The tail-only control reproduced the archived widths and work counts. Every worker committed the expected proof hash. The two tail-plus-prefix commits reproduced the archived edit digest, audit and cold rebuild. Both mmverify and knife accepted the 993,150-byte artifact with SHA-256 `25254758059b41ea591dd6e2b7b122b02f22440c3ee74eb114e3113abe18eb7b`.

Build the locked extension at the implementation revision above. Run from the Proof Lab checkout on Linux with the pinned Task 06 seed and adjacent policies.

```sh
PYTHONHASHSEED=7 "$SCAFFOLD/.venv/bin/python" artifacts/task_06/project030-middle/revision_replay.py \
  "$SEED" "$SCAFFOLD/benchmarks/project030/native/shared_worker.py" "$SKFD_RPN_EXPERIMENT" "$KNIFE" \
  --compare-prefix
```

[Per-revision widths, counters, timings, RSS samples and release receipt](../../../artifacts/task_06/project030-middle/restored-prefix.json)

### Sending disjoint edits to the shared seed

The preceding experiment left a question about revisions 1–34. When several edits are far apart, trimming both ends still sends every label between the first and last change. On these two trajectories, over 99.8% of the labels in those intervals matched the seed. A worker that sent disjoint edits reduced the median total round-trip time for those 34 requests by 58.1% on parity and 49.2% on payer. [ProofScaffold implementation](https://github.com/epistemic-frontier/proof-scaffold/tree/16dbc1890dc801ce0e68385f55992113847881e0/benchmarks/project030/native)

| Target, revisions 1–34 | Contiguous labels | Of which unchanged | Segmented labels | Segment descriptors | Contiguous time (ms) | Segmented time (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| dc_parity_table | 183,045 | 182,836 | 209 | 221 | 38.95 | 16.31 |
| dc_payer_bijection_table | 109,702 | 109,493 | 209 | 221 | 25.63 | 13.03 |

Each segment carries two seed coordinates and a list of replacement labels. A deletion has an empty list and still incurs the coordinate cost. Each trajectory reached at most 12 segments per request. The table counts labels and descriptors separately. The Rust checker reads the intervening labels directly from the read-only checkpoint image. The Python worker still maintains the contiguous edit for other attempt operations, including diagnostics and commit. An untimed replay aligned the seed with each cumulative candidate, counted matching labels in the control interval, and reconstructed every segmented proof for comparison with the independently assembled candidate.

Each target had 12 fresh-worker pairs, alternating arm order. Both arms used the same binary, image, prefix and tail trimming, and eight-range checkpoint history. Times are medians of the summed worker round trips and include maintaining the edits, marshalling segments through PyO3, reading seed gaps and checking the proof. Worker startup and final verification are outside the timer. The segmented arm was faster on revisions 1–34 in all 12 pairs for each target. Per-request p95 on those revisions fell from 2.361 to 1.040 ms on parity and from 1.454 to 0.579 ms on payer (median of the 12 nearest-rank p95s). On revision 35 both arms sent one label. Its median round trip was 0.375 versus 0.357 ms on parity and 0.289 versus 0.299 ms on payer. Median observed peak RSS growth above warmup was 0 KiB for both arms on both targets. The timing evidence supports sparse edits on this workload. Dense edits and trajectories with more than 12 simultaneous ranges need their own comparison before selecting a default.

All 1,680 timed replies matched the independent cold Python replay on revision, verdict and diagnostic. The two representations checked and reused exactly the same number of steps on every revision. The control reproduced the archived widths and work counts. Each worker committed the expected proof hash. The segmented commits reproduced the archived audit, edit digest and cold rebuild. Both mmverify and metamath-knife accepted the 993,150-byte artifact with SHA-256 `25254758059b41ea591dd6e2b7b122b02f22440c3ee74eb114e3113abe18eb7b`.

Build the locked extension at the linked revision and run from Proof Lab with the pinned Task 06 seed and adjacent policies.

```sh
PYTHONHASHSEED=7 "$SCAFFOLD/.venv/bin/python" artifacts/task_06/project030-middle/revision_replay.py \
  "$SEED" "$SCAFFOLD/benchmarks/project030/native/shared_worker.py" "$SKFD_RPN_EXPERIMENT" "$KNIFE" \
  --compare-segments
```

[Per-revision unchanged labels, segment bounds, timings, checked steps and verification record](../../../artifacts/task_06/project030-middle/segmented-payload.json)

### Fixed edit budget across dense and sparse layouts

The previous trajectory varied both the number and spacing of edits. This experiment inserts exactly 32 proof labels into each table proof. It varies the number of disjoint insertion sites (2, 4, 8, 16 or 32) independently of the total number of unchanged seed labels between the first and last sites (32, 128, 512, 2,048 or 8,192). A single site with zero gap provides a dense control. For a fixed gap, the first and last seed positions are identical across segment counts. The contiguous payload therefore always contains 32 plus the gap in label IDs, while the segmented payload contains 32 IDs and one descriptor per site.

The repeatable edit is a call to a proved identity on well-formed formulas, `p030-wff-id $p wff ph $= wph $.`. The runner adds this helper to a temporary copy of the pinned seed, then inserts calls immediately after steps that produce a `wff`. Every call returns the formula already on top of the stack. Both theorems keep their original statements, and the same independently pinned policies cover the 58 axiom frames and six exports. These controlled edits make dense and sparse candidates possible on the same proofs. The previous section measures the archived repair trajectory.

Each worker opens a fresh attempt for a sample, warms the seed, inserts 31 labels from left to right and checks each group. The coordinator times the final one-label insertion from sending the JSON patch through receipt of the verdict and work counts. This time includes Python splice maintenance, PyO3 conversions, Rust replay and the workspace graph check. Setup, subsequent inspection and full verification are outside the timer. Each target has 12 fresh process pairs with alternating arm order and a deterministically shuffled layout order. Each pair repeats each layout three times per arm. Both workers use the same mapped seed, native binary, trimming options and eight-range history. [Native implementation](https://github.com/epistemic-frontier/proof-scaffold/tree/16dbc1890dc801ce0e68385f55992113847881e0/benchmarks/project030/native)

The table gives median within-pair savings per final edit in microseconds, rounded to the nearest microsecond. Each cell lists parity / payer. A positive value favors segmented transport. Within a process pair each arm contributes the median of its three samples before subtraction.

| Insertion sites | 32 gap labels | 128 gap labels | 512 gap labels | 2,048 gap labels | 8,192 gap labels |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 2 | −2 / −5 | +5 / 0 | +49 / +10 | +214 / +227 | +897 / +893 |
| 4 | +1 / −2 | −10 / −1 | +55 / +40 | +205 / +218 | +836 / +839 |
| 8 | −1 / +9 | −11 / 0 | +54 / +58 | +207 / +220 | +823 / +905 |
| 16 | −14 / −21 | +5 / −22 | +30 / +63 | +203 / +199 | +890 / +933 |
| 32 | −35 / −46 | −16 / −17 | +44 / +35 | +180 / +200 | +802 / +870 |

At a gap of 32 labels with 32 insertion sites, contiguous transport was faster in all 12 parity pairs and 11 of the 12 payer pairs. At 8,192 gap labels with the same 32 sites, median round trips fell from 1.213 to 0.370 ms on parity and from 1.263 to 0.393 ms on payer. Every combination at 2,048 or 8,192 gap labels favored segmented transport in at least 11 of 12 pairs. The single-site dense control had paired median savings of −7 µs on parity and −17 µs on payer.

After the initial sweep, a second cohort tested 256 and 384 gap labels, repeated the five 512-gap layouts, and repeated the single-site control. The original anchors, placements and proof hashes matched on every repeated layout. Values below are the paired median savings in microseconds for parity / payer.

| Insertion sites | 256 gap labels | 384 gap labels | 512 gap labels, repeat |
| ---: | ---: | ---: | ---: |
| 2 | +22 / +42 | +51 / +37 | +43 / +51 |
| 4 | +22 / +26 | +39 / +29 | +60 / +52 |
| 8 | +18 / +10 | +32 / +38 | +60 / +42 |
| 16 | +1 / +16 | +24 / +32 | +30 / +32 |
| 32 | +17 / −15 | +5 / −3 | +18 / +39 |

At 256 and 384 gap labels the 32-site payer candidate still favored a contiguous payload. With 512 gap labels, segmented transport had positive paired median savings at all five segment counts on both theorems in both cohorts. Each of those cells favored segments in at least 8 of 12 pairs. On this host, 512 skipped seed labels is the first tested gap with that repeatable result across the whole grid. The threshold applies to 32 inserted labels, successful checks, a warm worker and this final one-label request. An adaptive worker could use 512 as its first experimental cutoff. Choosing a production default also requires timing the cost of maintaining both representations and switching between them over mixed edit sequences.

Across the two sweeps, all 6,048 timed replies accepted the expected candidate. For every layout the arms replayed and reused identical step counts. Untimed inspection checked the actual segment descriptors, contiguous width and assembled proof hash. Cold Python replay independently checked both targets for each layout. The controlled seed and all 36 distinct edited monoliths passed the frame audit, deterministic cold rebuild, mmverify and metamath-knife. These receipts cover the experimental proofs. The admitted Task 06 package continues to use its pinned source.

To reproduce on Linux, build the locked native extension in the linked ProofScaffold revision. Start with the pinned Task 06 seed and its adjacent policies. Run both commands under the same Python environment and native verifier build. The refinement binds its record to the bytes of the first sweep and checks its repeated layouts against the earlier proof hashes, work counts and release receipts.

```sh
RUNNER=artifacts/task_06/project030-middle/payload_crossover.py
PYTHONHASHSEED=7 "$SCAFFOLD/.venv/bin/python" "$RUNNER" \
  "$SEED" "$SCAFFOLD/benchmarks/project030/native/shared_worker.py" "$SKFD_RPN_EXPERIMENT" "$KNIFE" \
  > initial.json
PYTHONHASHSEED=7 "$SCAFFOLD/.venv/bin/python" "$RUNNER" \
  "$SEED" "$SCAFFOLD/benchmarks/project030/native/shared_worker.py" "$SKFD_RPN_EXPERIMENT" "$KNIFE" \
  --refine initial.json > refinement.json
```

[Initial sweep and release receipts](../../../artifacts/task_06/project030-middle/payload-crossover.json) · [Intermediate gaps and independent repeat](../../../artifacts/task_06/project030-middle/payload-refinement.json) · [Benchmark runner](../../../artifacts/task_06/project030-middle/payload_crossover.py)

### Adaptive transport on complete mixed edit streams

The fixed-size experiment timed the last edit after preparing a candidate. Here every revision is timed in the same resident worker and attempt, including edits that build the initial cluster, cross the 512-label cutoff, fail and repair it. Three arms use the same PyO3 binary, read-only checkpoint image, prefix and suffix trimming, and eight checkpoint ranges. The contiguous arm maintains a single splice. The segmented and adaptive arms also maintain the disjoint seed edits. Before each check the adaptive worker compares the number of contiguous literal IDs with the number of segment literal IDs. A saving of at least 512 selects segmented transport. A smaller saving selects contiguous transport while retaining the segments for the next revision. [Benchmark adapter](https://github.com/epistemic-frontier/proof-scaffold/tree/531067f72c03d62c7f9a85ae9d998b0bab61b7ef/benchmarks/project030/native)

Each target has two streams. The controlled stream builds 31 nearby identity insertions in the same verified fixture as the fixed-size experiment, then adds, breaks, repairs and removes a helper call at different distances. Four one-step moves across the same seed token and back alternate savings of exactly 511 and 512 labels. The final proof is the independently verified 32-site, 32-gap candidate. The archived stream repeats the original 35-revision deletion, repair and restoration trajectory against the pinned Task 06 seed. Every arm receives the same requests in the same order within each stream.

There are 12 matched rounds per target and stream. Each of the six arm orders runs twice. Every arm starts a fresh worker for the round, warms its seed once and commits once at the end. The timer runs from sending each JSON patch to receiving the verdict, full diagnostic and work counts. It includes range maintenance, per-check selection, label encoding, PyO3, stack replay and the graph check. Seed warmup, commit and release verification occur outside the timer. Totals below are medians of the summed round trips within a round.

The first cohort showed small differences between adaptive and fixed segmented transport. A second cohort repeated the same command with newly started workers to check reproducibility. Timing cells give the median full-stream milliseconds for cohort 1 / cohort 2. The last two columns count rounds in which adaptive finished sooner on the same stream, across both cohorts (24 rounds per row).

| Stream | Target | Contiguous (ms) | Segmented (ms) | Adaptive (ms) | Adaptive wins vs contiguous | Adaptive wins vs segmented |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Controlled mixed | parity | 18.58 / 18.79 | 14.77 / 14.91 | 14.72 / 15.62 | 20/24 | 11/24 |
| Controlled mixed | payer | 16.64 / 18.43 | 15.43 / 16.09 | 14.52 / 16.37 | 20/24 | 14/24 |
| Archived repairs | parity | 39.18 / 39.30 | 16.98 / 16.07 | 17.01 / 15.91 | 24/24 | 12/24 |
| Archived repairs | payer | 28.87 / 25.66 | 14.38 / 12.86 | 14.55 / 13.02 | 24/24 | 12/24 |

On the 58-revision controlled streams the adaptive worker sent 48 contiguous and 10 segmented payloads per target, switching 12 times. On the 35-revision archived streams it selected segments 32 times on parity and 30 times on payer, switching twice on each target. In the controlled parity stream, the median paired saving against fixed segmentation changed from +0.161 ms to −1.572 ms between cohorts. Across all four target/stream combinations, adaptive beat fixed contiguous transport in 88 of 96 matched rounds and fixed segmented transport in 49 of 96. The measurements support keeping the adaptive mode experimental. The worker still pays for maintaining segments on dense revisions. These timings capture that cost together with encoding and replay and do not isolate any one component.

Both cohorts matched cold Python on the verdict and full diagnostic for every revision, including all four intentional failures per controlled stream and the twelve archived failures per target. The three transports checked and reused the same RPN step counts on each revision. Every worker committed the expected proof hash. The adaptive commits reproduced the audited 993,948-byte controlled artifact and the 993,150-byte archived artifact with warm and cold build digests in agreement. Both passed mmverify and metamath-knife against the 58 approved axiom frames and six expected exports.

Build the locked native extension at the linked ProofScaffold revision and run from the Proof Lab checkout with the pinned Task 06 seed and adjacent policies. Running the same command a second time starts a fresh cohort.

```sh
PYTHONHASHSEED=7 "$SCAFFOLD/.venv/bin/python" artifacts/task_06/project030-middle/adaptive_payload.py \
  "$SEED" "$SCAFFOLD/benchmarks/project030/native/shared_worker.py" "$SKFD_RPN_EXPERIMENT" "$KNIFE"
```

[First cohort and release records](../../../artifacts/task_06/project030-middle/adaptive-payload.json) · [Independent repeat](../../../artifacts/task_06/project030-middle/adaptive-repeat.json) · [Benchmark runner](../../../artifacts/task_06/project030-middle/adaptive_payload.py)

### Cost of maintaining segments during adaptive replay

The mixed-stream comparison left open how much time the worker could recover by delaying construction of its segment index. This profile measures the same 58-revision controlled stream and 35-revision archived stream on each Task 06 theorem. Every worker uses the 512-label adaptive cutoff and eight checkpoint ranges. The control times the whole edit and check. The instrumented worker also measures five disjoint intervals inside that operation. [Instrumented adapter](https://github.com/epistemic-frontier/proof-scaffold/tree/05c487f6eb255c40c4ff545fa35a9ddfc64a6044/benchmarks/project030/native)

| Interval | Work inside the clock |
| --- | --- |
| Splice | Compose the contiguous replacement and trim its restored seed edges |
| Index | Update the ordered seed-coordinate segments, including their local trimming |
| Selection | Decide which payload to send using the current widths |
| Encoding | Build the Python list of label IDs and any segment descriptors |
| Native call | Pass the payload through PyO3, execute the Rust checker and convert its return value |

Each round pairs fresh control and instrumented workers. Their order alternates over twelve rounds. Both measure wall time for the whole worker operation and the parent measures the request round trip. During replay the two arms return the same logical reply. Each worker sends its buffered timing series after commit. The worker clock excludes reply construction and IPC. Its residual after the five intervals includes checkpoint bookkeeping, dependency and graph checks, and error handling. The native-call interval includes marshalling in both directions. Subtracting phase durations from the worker total and then comparing with round-trip time keeps these boundaries explicit.

An independent second cohort repeated the same command with fresh workers. The following phase totals are medians across the twelve instrumented rounds of the first cohort, in milliseconds per complete stream. Columns are rounded independently. The raw samples include all five intervals and the enclosing worker and round-trip times for both cohorts.

| Stream | Target | Round trip | Worker | Splice | Index | Selection | Encoding | Native call |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Controlled mixed | parity | 14.30 | 9.60 | 2.53 | 0.57 | 0.10 | 0.63 | 3.44 |
| Controlled mixed | payer | 14.18 | 9.77 | 2.50 | 0.58 | 0.10 | 0.62 | 3.59 |
| Archived repairs | parity | 15.76 | 12.09 | 2.57 | 0.30 | 0.09 | 0.10 | 5.36 |
| Archived repairs | payer | 13.18 | 9.79 | 1.74 | 0.27 | 0.08 | 0.15 | 4.17 |

Two sums answer different implementation questions. A worker that waits until it first needs a segmented payload can potentially avoid the index updates in the initial contiguous prefix. A worker that can also discard the index later could potentially avoid index updates on all contiguous revisions. Summing the index interval on the corresponding revisions gives a ceiling on direct index work that could be saved in this implementation, assuming free reconstruction. The share uses the sum of all round trips in the same round as its denominator, then takes the median of the twelve ratios.

| Stream | Target | Initial / all contiguous revisions | Initial index work (ms), first / repeat | Initial share of stream RTT | All contiguous index work (ms), first / repeat | All contiguous share of stream RTT |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Controlled mixed | parity | 35 / 48 | 0.275 / 0.269 | 1.97% / 1.89% | 0.443 / 0.456 | 3.12% / 3.12% |
| Controlled mixed | payer | 35 / 48 | 0.274 / 0.269 | 1.89% / 1.94% | 0.442 / 0.437 | 3.06% / 3.08% |
| Archived repairs | parity | 2 / 3 | 0.018 / 0.017 | 0.12% / 0.12% | 0.025 / 0.025 | 0.17% / 0.17% |
| Archived repairs | payer | 4 / 5 | 0.031 / 0.031 | 0.25% / 0.25% | 0.040 / 0.038 | 0.31% / 0.31% |

Keep eager segment maintenance for this experimental worker. On these proofs the initial prefix accounts for at most 2.0% of stream round-trip time before paying to construct the index on first use. Even counting every contiguous revision puts the measured index share below 3.2%. The measurements include timer overhead. Across the eight target/stream/cohort combinations, median paired differences between instrumented and control round trips ranged from −1.1% to +7.4%. The table quantifies work in the instrumented path. A realized speedup requires a direct comparison of implementations.

The larger, reproducible splice cost occurs at controlled revision 39. Deleting the identity inserted 8,192 unchanged labels away shrinks the contiguous replacement from 8,224 literal IDs to 62. Composition and edge trimming for that single deletion took 1.224 / 1.223 ms on parity and 1.231 / 1.210 ms on payer (first / repeat). This makes the deletion a specific test case for separating the cost of copying the interval from scanning its restored tail. The five current intervals measure those two operations together.

Across both cohorts, all 8,928 replies matched cold Python and the independently archived revision, verdict, diagnostic and work counts. All workers committed the expected proof hashes. Each cohort reproduced the audited and cold-rebuilt controlled and archived artifacts (993,948 and 993,150 bytes). Both passed mmverify and metamath-knife with 58 approved axiom frames and six expected exports. The benchmark seed was rebuilt from the pinned Proof Lab source and checked against its recorded digest.

Run with the locked native extension and pinned Task 06 seed and policies. In each raw record, `profile_rounds` contains the paired samples in revision order. A control row contains round-trip and worker nanoseconds. An instrumented row appends the five phases in the order shown in the table. Running the command again starts fresh workers.

```sh
PYTHONHASHSEED=7 "$SCAFFOLD/.venv/bin/python" artifacts/task_06/project030-middle/adaptive_payload.py \
  "$SEED" "$SCAFFOLD/benchmarks/project030/native/shared_worker.py" "$SKFD_RPN_EXPERIMENT" "$KNIFE" \
  --profile-transport
```

[First cohort and release receipts](../../../artifacts/task_06/project030-middle/transport-profile.json) · [Repeat and release receipts](../../../artifacts/task_06/project030-middle/transport-profile-repeat.json)

### Restoring a long seed suffix

Controlled revision 39 removes the distant identity while retaining 31 nearby insertions. The contiguous window holds 8,224 labels before deletion. Composing the deletion leaves 8,223 labels, of which 8,161 match the seed suffix. Keeping the remaining 62 restores the original dense cluster.

The phase measurement selects the first revision with the longest restored tail in each stream. It replays the original scalar loop on the resulting splice, timing composition, the backwards scan, slicing and constructing the retained replacement, and trimming the prefix. Both scanners found the same boundary on every revision. The following medians use 24 warm samples after one discarded warmup. Temporary tuple disposal occurs outside these phase clocks. Absolute times describe this in-process probe.

All phase times are microseconds. Each pair gives the first cohort and its repeat.

| Stream | Target | Revision | Restored / retained labels | Compose | Scalar scan | Retained tuple | Prefix trim |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Controlled | parity | 39 | 8,161 / 62 | 17.4 / 16.5 | 1168.8 / 1148.0 | 2.2 / 2.1 | 0.9 / 0.8 |
| Controlled | payer | 39 | 8,161 / 62 | 16.0 / 15.8 | 1156.0 / 1151.4 | 1.9 / 1.6 | 0.7 / 0.6 |
| Archived | parity | 25 | 1,221 / 9,688 | 48.1 / 48.0 | 170.6 / 167.3 | 15.2 / 15.7 | 0.6 / 0.7 |
| Archived | payer | 26 | 973 / 5,080 | 47.6 / 27.5 | 197.5 / 133.7 | 12.1 / 8.1 | 1.0 / 0.5 |

The worker comparison measures the change from patch submission to receipt of the verdict. Each arm runs in a fresh process with the same adaptive adapter, native extension, mapped checkpoint image and eight-range history. Workers check the loaded session module path. Twelve pairs per target alternate execution order; the repeat starts another twelve pairs. There are no phase clocks inside either worker. Whole-stream time sums the request round trips and excludes worker setup, commit and L4. [Scalar implementation](https://github.com/epistemic-frontier/proof-scaffold/blob/451a353f818e6fbb2a56503eab13ba9c6dbd7cfa/src/skfd/proof/session.py) · [Block implementation](https://github.com/epistemic-frontier/proof-scaffold/blob/92dbf0e911d50dbd68ccca43400057bcb92a0029/src/skfd/proof/session.py)

Times below are median milliseconds. Saving is the median of the twelve paired whole-stream reductions relative to scalar time in that pair. Wins count pairs where the block worker completed the stream faster.

| Stream | Target | Selected edit, scalar | Selected edit, block | Whole stream, scalar | Whole stream, block | Paired saving | Wins / 12 in each cohort |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Controlled | parity | 1.519 / 1.411 | 0.352 / 0.338 | 14.10 / 12.54 | 12.41 / 13.42 | 9.9 / -7.6% | 9 / 4 |
| Controlled | payer | 1.436 / 1.430 | 0.354 / 0.350 | 14.43 / 13.14 | 12.20 / 11.80 | 15.4 / 10.8% | 10 / 11 |
| Archived | parity | 0.547 / 0.560 | 0.396 / 0.407 | 15.12 / 14.92 | 14.53 / 13.17 | 6.7 / 9.1% | 10 / 11 |
| Archived | payer | 0.544 / 0.476 | 0.351 / 0.349 | 13.90 / 12.11 | 13.48 / 11.56 | 2.8 / 5.1% | 9 / 9 |

Retain the block scan for restored tails. The controlled deletion spent about 1.15–1.17 ms scanning with the scalar loop, and at most 0.018 ms composing the window. The block implementation compares 128 labels at a time and uses scalar equality at the mismatching boundary. On this deletion its median round trip was 0.338–0.354 ms, down from 1.411–1.519 ms. It won all 48 paired measurements of revision 39. Both archived repair streams also saw lower whole-stream times in both cohorts.

The effect on a full controlled stream varied. For parity the paired median saving was 9.9% in the first cohort; the repeat was 7.6% slower despite improving revision 39 in every pair. This limits the speedup claim to the measured operation and workloads. Worker RTT also includes transport and proof checking. The read-only shared checkpoint image, eager segment index and payload cutoff were identical in both arms.

Each cohort checked 4,464 worker replies against cold Python and archived diagnostics, compared the checked and reused step counts at every revision, and checked each worker's committed proof hash. Both cohorts reproduced the recorded payload widths, routes and final artifact digests for the controlled and archived streams. The cold rebuild matched each artifact and both mmverify and metamath-knife accepted it.

Reproduce with the pinned Task 06 seed, its adjacent policies, the block implementation's Python environment and the same native extension. The baseline argument points to the scalar checkout's `src` directory. Run twice to obtain independent cohorts.

```sh
git -C "$SCAFFOLD" worktree add --detach "$SCALAR_CHECKOUT" 451a353f818e6fbb2a56503eab13ba9c6dbd7cfa
PYTHONHASHSEED=7 "$SCAFFOLD/.venv/bin/python" artifacts/task_06/project030-middle/adaptive_payload.py \
  "$SEED" "$SCAFFOLD/benchmarks/project030/native/shared_worker.py" "$SKFD_RPN_EXPERIMENT" "$KNIFE" \
  --splice-baseline "$SCALAR_CHECKOUT/src"
```

[First cohort and release receipts](../../../artifacts/task_06/project030-middle/splice-cost.json) · [Repeat and release receipts](../../../artifacts/task_06/project030-middle/splice-cost-repeat.json)

### Rechecking the controlled parity slowdown

The previous repeat recorded a 7.6% whole-stream slowdown on `dc_parity_table` even though revision 39 improved in every pair. The table splits those original 12-pair cohorts at the initial cluster (1–31) and the distant deletion (39). Each cell is the mean paired difference in milliseconds, block minus scalar. These differences add up across windows; the reported 7.6% was a median of per-pair percentages.

| Original cohort | 1–31 | 32–38 | 39 | 40–58 | Complete stream |
| --- | ---: | ---: | ---: | ---: | ---: |
| First | +0.579 | −0.119 | −1.342 | −0.112 | −0.994 |
| Repeat | +1.071 | +0.312 | −1.039 | +0.429 | +0.774 |

In the repeat, the first 31 nearby insertions alone offset the mean saving on revision 39. An untimed replay recorded the trim operands for both the contiguous splice and the segment update. Across those first 62 calls, the longest comparable interval was 31 labels and none restored a trailing label. Across the complete stream, eight calls reached the 128-label comparison loop. The input geometry rules out time spent inside that loop as the explanation for the early excess.

Two new cohorts used the same controlled stream, source revisions, adapter and native binary. Each round ran three independent workers: scalar, block and a second worker loading the identical block source. The two block workers provide an A/A control for variation under identical code. Each cohort included all six worker orders twice. Each round ran once with ordinary replies and once with the existing internal phase clocks, alternating which tier went first. The two comparisons share one block observation per round.

The ordinary worker tier measures the complete request round trip. Percentages are medians of per-round differences relative to the comparison worker. The A/A absolute column takes the absolute value in each round before computing the median.

| New cohort | Whole stream, scalar / block medians (ms) | Block vs scalar, paired change | Whole-stream block wins | Identical block workers, signed / absolute change | Revision 39, scalar / block medians (ms) |
| --- | ---: | ---: | ---: | ---: | ---: |
| First | 13.108 / 11.611 | −10.4% | 10/12 | +4.3% / 7.4% | 1.419 / 0.344 |
| Repeat | 13.555 / 11.580 | −12.7% | 10/12 | −4.7% / 6.5% | 1.458 / 0.340 |

The initial 31 revisions in the ordinary tier had paired median differences of +0.023 and +0.029 ms. Revision 39 improved in all 24 ordinary pairs. The historical whole-stream slowdown did not recur in either cohort. Identical-code workers showed variation of similar magnitude to the historical observation. The old RTT-only samples do not identify which operation occupied that extra time.

The instrumented tier measures the replace-and-check call inside the worker. The following mean paired differences partition each round trip. “Splice and index” includes both sites that call the modified suffix routine. “Other worker” includes encoding, the native call and remaining worker bookkeeping. “Outside worker” includes request and reply handling, pipes and time waiting outside the timed worker call. Each entry gives first / repeat in milliseconds; components are rounded independently.

| Revisions | Round trip | Splice and index | Other worker | Outside worker |
| --- | ---: | ---: | ---: | ---: |
| 1–31 | +0.252 / +0.568 | −0.004 / +0.062 | −0.037 / +0.300 | +0.293 / +0.206 |
| 39 | −1.137 / −1.199 | −1.126 / −1.144 | −0.007 / −0.010 | −0.005 / −0.045 |
| 1–58 | −0.460 / −0.421 | −1.415 / −1.269 | +0.071 / +0.654 | +0.884 / +0.194 |

Keep the block scan for long restored tails. The new phase measurements localize the revision 39 saving to splice and index work. Most of the early mean excess in both instrumented cohorts lies outside those two intervals. Use the identical-code control when interpreting whole-stream changes of a few percent on this fixture. These timings cover one Linux host and the controlled parity stream.

Each cohort compared 4,176 replies (72 workers × 58 revisions) with cold Python, checked the exact diagnostics and checked/reused step counts, and compared all 72 committed proof hashes with the archive. The payer target was replayed alongside parity for integration. Both cohorts cold-rebuilt the 993,948-byte controlled artifact with SHA-256 `18268e8f36a1115e6d3c2027a0d43da9d3f14a1fe43f664f8af6550461be31f8`. The frame audit, mmverify and metamath-knife all passed.

Run from Proof Lab with the same seed and tools as the preceding experiment. Each invocation creates fresh workers. The scalar argument is the `src` directory at ProofScaffold commit `451a353`; the block implementation is `92dbf0e`. The raw records include each round's order, per-revision timings and both source hashes.

```sh
PYTHONHASHSEED=7 "$SCAFFOLD/.venv/bin/python" artifacts/task_06/project030-middle/adaptive_payload.py \
  "$SEED" "$SCAFFOLD/benchmarks/project030/native/shared_worker.py" "$SKFD_RPN_EXPERIMENT" "$KNIFE" \
  --parity-controls "$SCALAR_CHECKOUT/src"
```

[First cohort and release receipt](../../../artifacts/task_06/project030-middle/parity-controls-first.json) · [Repeat and release receipt](../../../artifacts/task_06/project030-middle/parity-controls-repeat.json)
