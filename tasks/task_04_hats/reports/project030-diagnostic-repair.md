# Where an author resumed after an antecedent mismatch

The failed `syl5com` inference was at RPN offset 39. The repair replaced the proof starting at offset 0. All three replay configurations checked 40 steps to diagnose the failure and 11 steps to verify the repair. This is one repair of a reproduced source defect. A separate live rewrite of `mercolem6` shortened its proof from 2,097 to 96 labels and passed on the first submission. The two cases have separate traces, release artifacts and provenance. [Trace origins and source digest](../../../artifacts/task_04/project030-inline-replay/repair-provenance.json)

## From the reported source failure to a checked repair

At metamath-logic revision `18eb9fd0b91cc5617443566868921c5af1b05bf4`, the unmodified `prove_syl5com` raises `PreludeShapeError` at line 471. The call `lb.mp("s4", s2, s3, ...)` supplies a proof of `χ → (φ → (ψ → θ))`. The A2 instance at `s3` needs a proof of `φ → (ψ → θ)` as its first premise. The extra antecedent changes the inference. The original Python run stopped before emitting a proof. [Issue 4](https://github.com/epistemic-frontier/metamath-logic/issues/4) · [Pinned source](https://github.com/epistemic-frontier/metamath-logic/blob/18eb9fd0b91cc5617443566868921c5af1b05bf4/src/logic/propositional/hilbert/implication.py#L439)

For Project 030 we reconstructed that inference against the pinned normal database. The reconstruction derives the formula claimed at `s2` by composing the second hypothesis with A1 using `syl`. The original source referenced `syl5` at that point. The resulting 41-label candidate reaches the reported mismatch. The resident checker returns `essential_mismatch` at `ax-mp`, offset 39, with the two formulas above. Cold Python reproduces the full diagnostic. Both external verifiers also rejected the reconstructed monolith and identified the target. Its SHA-256 is `905705441539ca0b37f31ce69e2d321648de1953360b13445ce3253ade654b9b`.

After observing the diagnostic, the agent replaced the complete derivation. Applying `syl5` to the two hypotheses proves `χ → (φ → θ)`. Applying `com12` gives the required `φ → (χ → θ)`. The new 11-label proof passed local and full verification. Upstream's historical fix used `com12` on the second hypothesis followed by `syl`. The recorded repair is a new submission against the reconstructed failure. [Exact submissions and return values](../../../artifacts/task_04/project030-inline-replay/syl5com-repair.jsonl) · [Upstream fix](https://github.com/epistemic-frontier/metamath-logic/commit/b54658de311cd42d5a9fcbaaf04b9f367aab097d)

## First-pass live rewrite

The agent independently rewrote `mercolem6` with its original public frame and a restricted set of implication rules. Exchange (`pm2.04`) moves `ψ` to the front. Contraction (`pm2.43`) removes the repeated `φ`. A1, A2 and modus ponens lift contraction through the `ψ` antecedent, and `syl` composes the implications. This task changes the theorem's derivation and direct dependencies. Any claims about the original Meredith axiom basis require their own dependency check. The single submitted proof passed. [Exact live submission](../../../artifacts/task_04/project030-inline-replay/merco-author.jsonl)

## Checkpoint use and release results

| Case and revision | Submitted replacement | Feedback | Checked steps, off / last / middle | Restores, last / middle |
| --- | --- | --- | ---: | ---: |
| Live rewrite | [0, 2097) → 96 labels | Accepted | 96 / 96 / 96 | 0 / 0 |
| Historical inference reconstructed in RPN | [0, 11) → 41 labels | Rejected at 39 | 40 / 40 / 40 | 0 / 0 |
| Agent repair on the rejected revision | [0, 41) → 11 labels | Accepted | 11 / 11 / 11 | 0 / 0 |

The 41-label submission is below the native experiment's 64-label capture threshold. Its repair starts at the first label, so even an interior checkpoint on that candidate would have lost its prefix. On the 96-label rewrite, the last-step and midpoint configurations saved stacks at offsets 95 and 48, reserving 396 and 484 bytes respectively. There was no subsequent edit to consume either stack. Evidence for choosing a placement still requires a longer failed candidate with a partly preserved prefix. In particular, a late diagnostic alone does not predict how much of the proof the author will retain. A subsequent set.mm case preserved 876 labels between the published failure and repair. [Historical `wzel` replay](../../../artifacts/project030-wzel/README.md)

Each case ran in two cohorts, each with eight balanced rounds and four workers. Every one of the 192 timed replies matched its cold reference. All 12 edited release builds passed mmverify, metamath-knife, cold rebuild and policy audits. Each checked all 58 axiom frames and the Task 04 forbidden dependencies. The `mercolem6` runs checked eight export frames. The `syl5com` runs also checked its two hypotheses and conclusion as a ninth export. Reopening each artifact recovered the exact submitted proof.

| Edited theorem | Release bytes | SHA-256 of release and cold rebuild | Cohorts |
| --- | ---: | --- | --- |
| `mercolem6` | 985,956 | `2b821f89e8d0bd1aabdf9d64946f0d7822c16045df2c34d96eeb267f36804044` | [First](../../../artifacts/task_04/project030-inline-replay/merco-first.json) · [Reversed](../../../artifacts/task_04/project030-inline-replay/merco-repeat.json) |
| `syl5com` | 993,148 | `2a9b65695ae8dbfa6b5a22d4b2230405a19f0063e9426e70568abba67baa1e6e` | [First](../../../artifacts/task_04/project030-inline-replay/syl5com-first.json) · [Reversed](../../../artifacts/task_04/project030-inline-replay/syl5com-repeat.json) |

## Reproduction

From the pinned metamath-logic checkout, use its locked environment to reproduce the source failure. The failing invocation reports `mp: antecedent mismatch (token-level)`.

```sh
uv sync --locked --python 3.12
.venv/bin/python - <<'PY'
from logic.propositional.hilbert import make
from logic.propositional.hilbert.implication import prove_syl5com
from skfd.core.symbols import SymbolInterner
prove_syl5com(make(interner=SymbolInterner()))
PY
```

From Proof Lab, use the same seed, policies, and native extension as the placement experiment. The runs used ProofScaffold `90ddf95f6fd7820fcdf74b259847ac519713e4bc`. Run each command again with `--reverse` to reverse the worker blocks. The default target continues to replay the seven-revision `minimp-syllsimp` refactor. [Seed preparation and native build](project030-checkpoint-placement.md#verification-and-reproduction) · [Previous author trace](project030-author-revisions.md)

```sh
D=artifacts/task_04/project030-inline-replay
PYTHONHASHSEED=7 "$SCAFFOLD/.venv/bin/python" "$D/author_trace.py" replay "$SEED" \
  "$D/syl5com-repair.jsonl" "$SCAFFOLD/benchmarks/project030/native/shared_worker.py" \
  "$SKFD_RPN_EXPERIMENT" "$KNIFE" --target syl5com
PYTHONHASHSEED=7 "$SCAFFOLD/.venv/bin/python" "$D/author_trace.py" replay "$SEED" \
  "$D/merco-author.jsonl" "$SCAFFOLD/benchmarks/project030/native/shared_worker.py" \
  "$SKFD_RPN_EXPERIMENT" "$KNIFE" --target mercolem6
```
