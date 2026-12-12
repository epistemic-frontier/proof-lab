# Review of cramertripp

Write the input rows as a, b, c and put u = b × c, v = c × a, w = a × b. The matrix of the Cramer-coordinate map has rows u, v, w. If D = w · c, the proof computes its determinant by the identities u × v = D c and (D c) · w = D².

The new lemma `cof3minor1` proves the first component of u × v = D c for nine arbitrary complex scalars. After expanding the two products in that minor, a pair of opposite quartic terms cancels. The six surviving terms are the first component of c times the six signed terms of D. The proof uses complex-number arithmetic throughout, including when D is zero.

In `cramertripp`, inspect `pascalbrlem10` at displayed step 40 with the map bound directly by j. It gives the determinant multiplier on the triple product. The proof transports real-field multiplication using `remulr` and regroups the signed Sarrus terms by the third cofactor row to obtain (u × v) · w. The three applications of `cof3minor1` are displayed steps 288, 298, and 309. They use the original coordinate order and its two cyclic shifts. After the shifts, reordering the three summands restores the displayed D. Right distributivity then collects D² as the multiplier.
