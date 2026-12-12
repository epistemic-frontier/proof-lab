# Review of cramertripp

Write the input triples as a = (K,L,M), b = (N,O,P), and c = (Q,R,S). The Cramer map has rows u = b × c, v = c × a, and w = a × b. Put D = w · c. The central calculation is v × w = Da. Dotting with u gives D(u · a) = D². This calculation uses only polynomial identities, so it covers D = 0.

The two new helpers are coordinate identities for arbitrary triples of complex numbers. The dot product here is bilinear. The 97-step cof3dotcyc proves (a × b) · c = (b × c) · a by collecting positive and negative products separately. The 80-step cof3bac1 proves the first coordinate of v × (a × b) = (v · b)a − (v · a)b. It distributes the two minors and cancels a common term. Rotating the coordinate list gives the other two coordinates.

In the native Lemmon display for cramertripp, inspect the following steps.

- Step 40 applies pascalbrlem10 to the cofactor rows. Steps 54–56 use pascalbrlem9 and pascalbrmdet to express the resulting Sarrus factor as a determinant grouped by the first row.
- Steps 92, 159, and 203 apply cof3bac1 to the three coordinates. Step 93 proves v · b = D by cyclic invariance. Step 95 applies that same identity with a repeated row to prove v · a = (a × a) · c, which evaluates to zero.
- Steps 234–246 factor out D and use u · a = D. The final three steps substitute D² into the scalar triple product transformation.

The first submission passed Metamath C and metamath-knife with 249 displayed target steps and 177 helper steps. The authoring script in temp/author.py constructs each rule application against its parsed ProofScaffold contract. It fills and checks a ProofSession goal for each helper and the main theorem before emitting compressed proofs. The independent validators checked the resulting full set.mm artifact.
