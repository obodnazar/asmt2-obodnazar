---
name: verify
description: Acceptance protocol for a Littleman board or the runner - public cases, seeded held-out cases generated within the problem bounds, a tick-budget check, and an independent board-verifier subagent, each recorded as a reproducible run tied to the exact board revision. Use in the check phase, and before declaring any task done.
---

# littleman-loop · verify

The grader runs each graded board on its public cases **and on 8 private cases you will never see**. A board earns its trace points only if it passes all of them. So passing the public cases is where checking starts, not where it ends.

Run every check below through the run log, so each result is tied to the board's sha256 and kept on disk:

```
RUNLOG verify --board boards/<task>.man --label "<what this run checks>" -- <command>
```

`RUNLOG` stands for `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/runlog.py"`.

## For a board, in this order

1. **Smoke run.** One small case with `lm case`. Fix obvious breakage before spending time on the full set.
2. **Public cases.**
   - Run `lm cases boards/<task>.man --task <key>`. It must report every case as `PASS`.
   - Label the run `public cases`.
3. **Held-out cases.** Generate them with a fixed seed and **record the seed in the label**:
   ```
   lm gen --task <key> --seed <S> --count 40 -o cases/generated/<key>-s<S>.json
   ```
   Then run `lm cases … --cases cases/generated/<key>-s<S>.json`.

   The generator must always include the edge cases below as well as random ones inside the bounds. Use a new seed for each round of fixes, so you are not tuning to one sample.
4. **Tick budget.** Run the largest case the bounds allow and check that its tick count is **under 50% of 5,000,000**.
5. **Independent verifier.** Start the `board-verifier` subagent. Give it:
   - the task key;
   - the board path;
   - the runner commands.

   Nothing else: no notes, no hypotheses. It writes its own cases and returns `NO BREAK FOUND` or `BREAK FOUND`, with the case.
6. **Decide** (see the workflow skill).
   - Any failure means Retry or Stop.
   - All of steps 2–5 clean means Finish. Cite the `V…` ids of steps 2, 3 and 4 and the verifier's run in the decision.

## Edge cases the generator must include

| Task | Bounds | Always include |
|---|---|---|
| triangle | 0 ≤ n ≤ 1000 | 0, 1, 2, 999, 1000 |
| reverse-a-list | 1 ≤ n ≤ 16 per list; −1,000,000 ≤ x ≤ 1,000,000; 1–3 lists per case | n = 1; n = 16; all values equal; ±1,000,000; zeros; three rounds of lengths 16, 1, 16; three rounds of lengths 1, 16, 1 |
| memory | 2–1,000 tokens; addresses 0–99; values ±1,000,000 | a read of a cell never written (0); addresses 0 and 99; overwrite then read; negative values; a read right after a write to a neighbouring address; a stream of only writes, so the expected output is empty; the longest stream, 1,000 tokens, mixing reads of all 100 cells |
| matmul | 2 ≤ N, M, K ≤ 16; entries ±99 | N = M = K = 2; 16×16×16 with every entry 99, and another with mixed signs; N ≠ M ≠ K, for example 2×16×3 and 16×2×16; zero rows; an identity matrix |

Expected outputs come from a plain-Python reference solution in the generator. A board must never be used to produce expected outputs.

## When a check fails

1. Read the report: case, round, expected, actual, first mismatch, tick and stop reason.
2. Ask first: **board or interpreter?** A value one tick early or late, a surprising pipe choice, or behaviour that `language.md` marks OPEN all point to the interpreter. In that case, go to spec-check and stop for a human. Do not tune the board around a possible interpreter bug.
3. If it is the board: reproduce it on the smallest failing input. Step the trace with `lm view` to the tick where the state first goes wrong. Record a decision that cites the failing `V…` run.
4. A multi-round failure where round 1 passes and round 2 fails can mean two things:
   - the board leaves state behind;
   - the harness reset the machine between rounds.

   Tell them apart with a two-round case whose second round is identical to the first. Then step the trace across the round boundary and check that the machine state carries over. Record which one it was.

## For the runner task

Steps 2–5 become:
- the full runner test suite;
- `lm cases` on the public file with a trivially correct Triangle board if one exists, or with the textbook probes otherwise;
- the `@4H` walk in the visualizer;
- the conformance record from spec-check.

The verifier subagent is optional for the runner. If you use it, give it the CLI and `language.md` and ask it to find a rule the runner gets wrong.
