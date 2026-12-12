# Pascal proof-maintenance pilot

The task is to shorten Jiamin Zhao's division-free scalar triple product
covariance proof `cramertripp`. Its hypotheses allow a singular basis.
The seed is the 52,801,809-byte `set.mm` at commit
`3f05d244305e87f93e87341e52b96d51a757f5d7`, SHA-256
`c05f5acd17e5d41a699627a4cd081f9df4c3e3a09f0647b52a29e0ed410b86ff`.
The proof has 1,769 displayed logical steps in Metamath's
`SHOW PROOF cramertripp /LEMMON /RENUMBER /NO_REPEATED_STEPS` view
and 624,728 labels in its normal RPN expansion.

The earlier `pascalbrlem36` refactoring is a historical calibration. The C
renderer gave 5,682 displayed steps on its original proof at `b6511b84`
and 110 at the seed. The upstream account also reports 2,565 steps when
its new helpers are included. Those historical edits and the coordinator's
feasibility exploration are outside both timed routes.
[Source PR](https://github.com/metamath/set.mm/pull/5535) · [Author's report and remaining targets](https://github.com/metamath/set.mm/pull/5535#issuecomment-7614026640)

## Assignment and stopping rule

Two fresh agents of the same host model and reasoning configuration worked
concurrently on the same host. Each had its own working directory and the
same seed, plain-text RPN expansion, logical-step display, problem brief and
submission checker. They were instructed to avoid the network, other agents'
directories, existing solutions and automatic proof search. Isolation was by
separate conversations and instructions in a shared filesystem. Both could
use a text editor, Python standard library, their own scripts, metamath-exe
and metamath-knife. Route A additionally used the installed ProofScaffold
wheel. Route B edited ordinary Metamath with those common tools.

Each author had 15 minutes from the first shell command. A submission supplies
a proof body and optionally new proved helpers immediately before the target
block. The common checker inserts them into the pinned source, runs both
independent native verifiers over the entire resulting database, and counts
the displayed steps in the target and any new helpers. The first submission
with both verifiers passing and fewer than 1,769 total steps qualifies;
the author then writes a short review. Every existing public assertion, axiom and definition retains its frame. Dependency and scope inspection is part of the coordinator's final
review. The generated databases stay outside the repository.
[Common assignment](assignment.txt) · [Original timed checker, including the run-host paths](submission-judge.py.txt)

## Measurements

- Time to first submitted candidate, from the first command to checker entry.
- Time to first qualified artifact, including failed attempts and final checks.
- Final-check duration and time to the author's review note, recorded separately.
- Final displayed logical steps in the target and helpers, formula-token volume,
  largest displayed formula and proof-body bytes. Encoded bytes and normal
  RPN steps measure different representations.
- Actual calls to new or reused lemmas, any change in transitive axiom or
  definition use, and the scope of the public statement.
- Human review asks which mathematical steps became clearer, which details
  moved to helpers, and whether those helpers have further use. The final
  proof and evidence are the material for this assessment.

One paired run observes two author trajectories. Timing includes model
latency and shared-host contention. The two authors may choose different
proofs. A tool-wide speed ratio or a human readability score would require
further independent trials or readers.
