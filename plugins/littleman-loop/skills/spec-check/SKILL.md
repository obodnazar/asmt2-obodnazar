---
name: spec-check
description: Check the local Littleman interpreter against the language reference and the official contest editor, so a board and an interpreter built together cannot agree on the same mistake. Use after the runner is built and before any board is attempted, and again whenever a failure might come from the interpreter rather than the board.
---

# littleman-loop · spec-check

The grader runs boards in the **contest's reference interpreter**. Our runner is only worth trusting where it has been compared with that reference. This skill builds the comparison record in `littleman/conformance/`.

## What the record must contain

`conformance/README.md` has a table with one row per probe board:

| Probe | What it exercises | Editor (official) | Local runner | Match | Recorded |
|---|---|---|---|---|---|

- The **Editor** column holds what a human, or you with a browser tool, saw in the contest editor:
  - the output stream;
  - the tick at which each output appeared;
  - the tick at which the run ended, and how it ended (halt, error and which one);
  - for short probes, `A`/`B`/`BP` at the ticks that matter.
- The **Local** column holds the same facts from `uv run lm run conformance/<probe>.man`.
- The **Recorded** column holds the run-log event id of the human observation or the local run.

Every probe file goes in `conformance/<probe>.man`, with an input line if it needs one.

The brief asks for **at least one comparison on movement or arithmetic and one on a pipe**. Treat that as the floor. Also cover every item marked **OPEN** in `reference/language.md`, because those are exactly the places where a guess could be wrong.

## Probes to write

Keep each probe tiny: one room or two, under 20 ticks. Then a mismatch points at one rule.

1. `move-arith`: walk, load digits, `M W + - * / % N`, with a negative operand for `/` and `%`. Output the results.
2. `pipe-timing`: one value sent through a pipe 4 cells long and read on the other side. Output it. The tick of the output pins the shift and execution order.
3. `pipe-burst`: send 4 values back to back into a pipe 3 cells long while the receiver waits, then receives them all. This settles whether a full run of cells advances in one tick, which is OPEN item 1, and it pins blocking on a full pipe.
4. `nearest-pipe`: a room with two outgoing pipes. `s` at different distances, with one exact tie.
5. `send-all-recv-any`: `S` to two pipes, `R` from two pipes, and `U` turning.
6. `literal-walks`: `` `123` `` walked east, then west, then vertically, and a literal with spaces. This settles OPEN item 4: whether inner digits and the opening backtick do nothing.
7. `spawn-order`: two rooms whose men both send to one output, so the order of their outputs shows creation order. That is OPEN item 2.
8. `collision`: two men in one room walking into each other, through the same cell and by swapping cells. That is OPEN item 3.
9. `at-revisit`: a man walking back over his own `@`. That is OPEN item 5.
10. `no-pipe-side`: an `r` in a room that has only an outgoing pipe. That is OPEN item 6.
11. `split`: the textbook-style `Y` with two `H` targets, plus a copy born onto another man.
12. `flush`: send into a long output pipe and halt at once. The value must still be emitted.

## Procedure

1. Write the probes. Run each one locally and fill in the **Local** column.
2. Ask the human to step each probe in the contest editor (https://icfpcontest2026.com, a problem's "Solve in editor"):
   - Run `RUNLOG wait "human to step conformance probes in the contest editor"`.
   - List the probes and the facts to read off: output, output ticks, end tick and how it ended.
   - End your turn.
   - If you have a browser tool and the human allows it, you may step them yourself and save screenshots under `conformance/editor/`.
3. When the observations come back, fill in the **Editor** column and record each one. Who looked decides the command, so the reviewer can tell your work from the human's:
   - **The human stepped the probe:** `RUNLOG human --kind observation --text "<probe>: <facts>"`.
   - **You stepped it yourself in a browser, with the human's approval:** `RUNLOG observe --source "contest editor (in-app browser)" --text "<probe>: <facts>"`. The approval is already logged as the human's message.
4. **On a mismatch:**
   - Fix the interpreter.
   - Add a regression test named after the probe.
   - Re-run the whole runner test suite.
   - Record a decision that cites the observation event.
   - Do not change a probe to make it agree.
5. Update `reference/language.md`'s OPEN items **only** in `conformance/README.md`, as a "Resolved" list. Never edit the plugin's files from inside a task.

## Later

Any time a board fails in a way that looks like the interpreter, for example a value appears one tick early or late, or a pipe choice is surprising:
1. Write a minimal probe that shows the same effect.
2. Run it locally.
3. Stop for a human to step it in the editor before you change either the board or the runner.

The human's answer decides which of the two is wrong.
