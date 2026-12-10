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
