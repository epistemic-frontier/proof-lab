# Interpretation Decisions

## ID-001 — Use the five-hat version

- **Decision:** Formalize the standard puzzle with three white hats and two black hats.
- **Reason:** “Six Thinking Hats” normally names Edward de Bono's thinking method, not a uniquely
  specified logic puzzle. The five-hat puzzle has a short, determinate argument.

## ID-002 — Compile, do not conceal, the epistemic step

- **Decision:** Use `φ → (ψ → χ)` as an explicit hypothesis, where `φ` means Alice does not know,
  `ψ` means Carol wears black, and `χ` means Bob knows he wears white.
- **Reason:** Proof Lab 0.0.1 exposes classical propositional and first-order foundations but no
  native knowledge modality or possible-world semantics.
- **Consequence:** The verifier certifies the propositional consequence of the bridge, not the
  bridge's modal semantics. Task 5 now checks the bridge exhaustively in the seven-world finite
  model, while keeping that computational evidence outside the Metamath trust boundary.

## ID-003 — Weaken Bob's announcement visibly

- **Decision:** Map Bob's “I do not know my color” to `¬χ`, “Bob does not know that he wears
  white.”
- **Reason:** The source statement entails this weaker proposition, and it is exactly what the
  final inference needs.
- **Consequence:** No unneeded claim about whether Bob knows he wears black enters the proof.

## ID-004 — Verify “not black”; elaborate “white” at the domain boundary

- **Decision:** The formal theorem concludes `¬ψ`. The natural-language result “Carol wears white”
  additionally uses the source's exhaustive two-color inventory.
- **Reason:** This keeps the proof's propositional vocabulary minimal and the domain assumption
  visible.

### Announcement timing control for the three hypotheses

Evaluate `hats.1` (Alice's ignorance) in the initial seven worlds. Six worlds
satisfy it. In those six, evaluate the consequent of `hats.3` using Bob's
knowledge **after Alice speaks and before Bob speaks**. In each Carol-black
world left at that point, Bob knows he wears white.

Holding those same six worlds fixed but evaluating Bob's knowledge before
Alice speaks produces exactly two counterexamples to that consequent. The
actual colors, in Alice–Bob–Carol order, are white–white–black and
black–white–black. Before Alice speaks, Bob can also consider
white–black–black possible. Alice would know her own hat is white in that
world, so her announcement removes it. This explains why the timing matters
even when the actual hats stay the same.

Bob's announcement of ignorance holds in four of the six surviving worlds
and supplies the weaker premise `hats.2` in all four. Throughout the six-world
model, whenever this weaker premise holds, Carol wears no black hat.
This check uses Task 05's finite model. The Task 04 Metamath theorem continues
to take the bridge as an essential hypothesis.

Reproduce with `uv run --frozen pytest -q tests/test_epistemic_puzzles.py -k speakers_turn`.
