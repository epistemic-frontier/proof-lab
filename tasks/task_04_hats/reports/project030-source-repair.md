# Project 030 source repair baseline

At Proof Lab commit `403310810b1d5b65e830fc91b22d62920e04cdd2`, Task 04's
last MP call consumes Bob's announcement and the implication derived at
`s3`. This experiment tests what an author sees when the wrong antecedent
is passed and whether a repair restores the admitted theorem.

## Reproduce

Use a disposable Proof Lab checkout at the revision above, a ProofScaffold
checkout at `6a395b9908c0771fddea92aaa3f3213906f0ca39`, and a trusted
metamath-knife executable. Set `SCAFFOLD` to the absolute ProofScaffold
checkout path and `KNIFE` to the executable. From the Proof Lab checkout:

1. Run `uv sync --locked --dev`. Build the locked control with
   `.venv/bin/skfd verify proof-lab --level 1 --coverage declared`.
   Retain the normal monolith and check it with
   `"$KNIFE" --verify target/proof-lab_full.mm`.
2. In `src/proof_lab/tasks/task_04_hats/proofs/five_hat_conclusion.py`,
   replace only `bob_not_knows_white` with `alice_unknown` in the `s4` call.
   Keep the implication argument unchanged.
3. Run the following source build. The Project 030 checkout supplies the
   Python implementation; the logic and prelude packages come from the
   Proof Lab lockfile.

   ```sh
   PYTHONPATH="$SCAFFOLD/src" .venv/bin/skfd verify proof-lab --level 1 --coverage declared
   ```

4. Restore the original argument and run the same command in a fresh process.
   Verify the rebuilt bytes with `"$KNIFE" --verify target/proof-lab_full.mm`.
   Compare their SHA-256 with the locked control.

## Observed results

The edited build failed in ProofBuilder with
`PreludeShapeError: mp: antecedent mismatch (token-level)`. The traceback
identified `prove_five_hat_conclusion`, line 33 in the pinned source, at
the MP call labelled `s4`. The step label is visible in the source. The
exception text itself supplies the rule and mismatch class.

After repair, mmverify and knife both returned zero. The package reported
six declared, 279 emitted and zero declared-but-unemitted labels.
The locked control and repaired 996,874-byte monolith were byte-identical.
Extracting the target with Project 030 produced the same 25-step proof and
the following digests in both artifacts.

| Evidence | SHA-256 |
| --- | --- |
| Complete artifact | `c9b13c9a44c1b15219d3f79cccd949906652960363d72d0a420d69dd7b211756` |
| Statement anchor | `e83116f6359d8349f191174f6ac8f507a6c375a1965a96f87658b149de75425c` |
| Target contract | `d8ccb5cab27517585d985dfe03ca87fd382231c3207ed61ffbfd4efa5b470d75` |
| Target RPN proof | `6bda8ac9bab0d84e26344e21c7e9b039d0cf5612a108c004f0012e979265e7fa` |
| Project 030 mmverify script | `6a6512f3c0a043c9507510e13b87e517e431eab4f7c76587ce5efe5b35636911` |
| Native knife executable | `74c4b7dc2fa48ed34640217fab7224fbe9eb9f1239bfbf6609357bf24a67bc3a` |

This run covers Python source attribution, statement preservation and
independent verification of the repaired propositional theorem. A structured
author-step diagnostic and a Proof Lab release record with independently
approved axiom and export manifests remain separate acceptance items.
Task 04's existing epistemic bridge assumption applies throughout.

## Structured diagnostic at the author call

Repeating the same invalid edit with ProofScaffold
`a74fd10f3da31999c83e21ed1c4aa88b8a72c14a` produced the same JSON diagnostic
through the package and standalone script entry points. Both commands returned
failure. The diagnostic identifies proof `five_hat_conclusion`, step `s4`,
rule `mp`, and ordered operands `hats.1` and `s3`. The source location is line
33 of `five_hat_conclusion.py`, where the author calls `proof.mp`. The
underlying message reports an antecedent mismatch. These fields are available
before a Metamath proof is emitted.

Use the pinned Lab revision and the source mutation from the baseline above.
With the mutated checkout as the working directory, run both commands before
restoring the original operand:

```sh
export PYTHONPATH="$PWD/src:$SCAFFOLD/src"
.venv/bin/python -m skfd.cli verify proof-lab --level 1 --coverage declared
.venv/bin/python -m skfd.cli verify src/proof_lab/tasks/task_04_hats/proofs/five_hat_conclusion.py
```

Read the stderr JSON line with error code `E_PROOF_RULE_SHAPE`. The archived
record expresses its file path relative to the checkout. Restoring `hats.2`
as the first operand and running the package command again produced the
original 996,874 bytes. Both mmverify and knife accepted the repaired package.

[Diagnostic and repair record](../../../artifacts/task_04/project030-source-repair/diagnostic.json)

## Target frame and dependency audit

The audit reads the repaired bytes from the source experiment and the
package's 58-frame regression policy from the locked Task 06 control.
It pins both inputs by digest. The Task 04 export policy independently spells
out the three ordered essential premises and the conclusion from the claim
ledger. A separate proposed basis specifies the complete canonical frames of
the six permitted propositional assertions, including the two syntax
constructors. The audit compares these six frames with the package policy
and forbids the target from reaching any of the remaining 52 axioms.

The target directly calls `ax-mp`, `con3`, `wi` and `wn`. Its closure contains
27 theorems including the target. The only reachable axioms are `ax-1`,
`ax-2`, `ax-3`, `ax-mp`, `wi` and `wn`. The workspace verified the repaired
996,874 bytes with mmverify and knife and reproduced the artifact digest on
its no-edit cold path. The preceding source repair provides the separate
Python rebuild evidence.

| Control | Observed outcome |
| --- | --- |
| Add an unused fourth essential premise to the emitted target | Both verifiers accept the proof. The export audit rejects the changed theorem frame. |
| Exclude `ax-3` from the target basis | The dependency audit rejects the path `five_hat_conclusion → con3 → con3d → con1d → con4d → con4 → ax-3`. |

To replay, use the ProofScaffold interpreter pinned in the structured diagnostic
experiment. Set `LAB` to this report's checkout, `REPAIRED` to the rebuilt
package file, `CONTROL` to the Task 06 control directory containing
`axioms.policy`, and `RUN` to a fresh directory. The script retains the
negative-control file locally and compares the new closure with the archive.

```sh
"$SCAFFOLD/.venv/bin/python" "$LAB/artifacts/task_04/project030-source-repair/release_audit.py" \
  "$REPAIRED" "$CONTROL/axioms.policy" "$KNIFE" "$RUN"
```

The full package policy is a regression fixture derived from the pinned reference
build. Independent governance approval of the proposed manifests remains open.
The epistemic bridge remains an essential premise, with its semantic evidence in
Task 05.

[Target policies, verification receipt and closure](../../../artifacts/task_04/project030-source-repair)

## Upstream basis cross-check

The C Metamath executable verified the repaired package in its original bytes
and extracted the closure of `five_hat_conclusion`. A fresh C process read the
slice without syntax errors and verified all 27 extracted proofs. The replay
compared the complete reachable theorem graph, including direct assertion
references at every node, against the package. It checked the target frame
against the Task 04 claim-ledger policy.

Separately, the C extractor read upstream `set.mm` and extracted the six
named axioms. All six canonical frames matched the proposed Task 04 basis,
including the order of the two essential hypotheses of `ax-mp`. The axiom
frames in the extracted Task 04 slice also matched those upstream frames.
This comparison covers the six assertions used by Task 04. The remaining
52 package axioms have only the earlier regression-policy evidence in this
experiment. Independent approval of the proposed policy remains open.

Reproduce with the pinned ProofScaffold interpreter from the source repair
experiment. Set `SET_MM` to the upstream file, `MM` to the C executable,
and `RUN` to a fresh directory:

```sh
"$SCAFFOLD/.venv/bin/python" "$LAB/artifacts/task_04/project030-source-repair/upstream_basis.py" \
  "$SET_MM" "$REPAIRED" "$MM" "$RUN"
```

The C extractor adds a dated header. For the extraction copy, the replay
prepends one newline so the header and the first declaration have separate
tokens. The original package undergoes a separate full verification. The
archive fingerprints the slice's comment-free token sequence for replay
across dates. The output directory retains the extracts and raw tool logs.

[Upstream database revision](https://github.com/metamath/set.mm/blob/cf7f961faff0f17b72f05daf986daed963184da4/set.mm#L571) ·
[C implementation revision](https://github.com/metamath/metamath-exe/tree/7e73c63c8827dc233e3e73148ff58a3fab864836) ·
[Comparison record](../../../artifacts/task_04/project030-source-repair/upstream-basis.json)
