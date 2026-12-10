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
