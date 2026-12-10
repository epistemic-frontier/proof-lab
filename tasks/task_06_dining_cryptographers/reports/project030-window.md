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
