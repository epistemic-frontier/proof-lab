# Route B review

Let the three input rows be `a`, `b` and `c`, and write `D = (a × b) · c`. The matrix taking a vector to its Cramer coordinates has rows `b × c`, `c × a` and `a × b`. The proof computes its determinant by expansion along the first row. The three signed minors in that expansion are the coordinates of `D a`, so the determinant is `D ((b × c) · a) = D²`. The calculation uses only ring identities and applies when `D = 0`.

## Sites to inspect

- Target step 40 applies `pascalbrlem10` with the public dummy index `j`. Steps 53 and 55 use `pascalbrlem9` and `pascalbrmdet` for the same matrix. This exchanges the six-term field-operation expression for the grouped ordinary-arithmetic determinant.
- Steps 119, 129 and 138 instantiate the new `cof3minor` under the three cyclic coordinate orders. The lemma proves the first signed minor of a cofactor matrix equals the corresponding entry times the determinant, for complex entries. Its step 64 uses `npncan` to cancel the repeated product in the two-by-two expansion.
- Step 158 uses the new `cof3cyc` to identify the two expansions of the original determinant. Its steps 54 and 56 rotate the positive and negative triples separately.

The first submission passed both full-database verifiers. The target uses 162 displayed steps and the two helpers use 101 and 73, for 336 total against 1,769 originally. The compressed proof and helpers are reproducible with `../direct-env/bin/python author.py` in this directory. The handwritten Python source reads the supplied proof tree and emits explicitly chosen Metamath inferences using the standard library.
