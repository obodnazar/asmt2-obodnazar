# Conformance record

The grader runs boards in the contest's reference interpreter, so the local runner is trusted only
where it has been compared with that reference. Each probe below is a tiny board in this folder,
written by [`make_probes.py`](make_probes.py) (`python3 conformance/make_probes.py` rewrites the
boards and prints the local column). Positions are 1-based `row,col` of the board file.

**Status: the 10 probes stepped on 15 Dec (and `at4h`) match the contest editor** on the facts
read off there: output values, the tick of every output, the end tick and how the run ended (not
every internal register on every tick). The 11th probe, `consecutive-send`, was added on 17 Dec
after the independent Codex review ([REVIEW.md](../../reviews/codex-2026-12-17/REVIEW.md), finding 2)
and stepped the same day in the same editor, by the agent with the human's approval (runner-run2
E143), recorded as observation **runner-run2 E168**. It matches too; see
[Pipe shift order](#pipe-shift-order-open-1). For the first 10 probes, the local side is run-log verification
run **V4** (`runs/runner/verify/V4.txt`). The editor side was stepped on 15 Dec 2026 by the agent
in the in-app browser, with the human's approval (run-log event E155), in the official editor at
https://icfpcontest2026.com/problems/triangle/editor, and recorded as observations **E213** and
**E222**. Method: each probe board was loaded as an editor program (the editor's own saved-cell
format in the site's local storage, since synthetic keystrokes do not reach its grid), run, then
stepped back one tick at a time while the editor's tick counter and output box were read. Editor
cell coordinates are `(100 + col, 100 + row)`, 0-based. The brief's floor is covered by
`move-arith` (movement and arithmetic) and `pipe-timing` / `pipe-burst` (pipes).

`at4h` in the editor: ends at tick 3 with A = 4, B = 0, BP = 0, no output (E213), as locally.

| Probe | What it exercises | Editor (official) | Local runner | Match | Recorded |
|---|---|---|---|---|---|
| `move-arith` | walk, digits, M W / % N * -; output values in order: 7/2 q, rem, -7/2 q, rem, 7 mod -2, 3*4, 4-3 | out [3 1 -4 1 -1 12 1] at ticks [7 9 15 17 23 28 33]; ended tick 33, every man stopped | out [3 1 -4 1 -1 12 1] at ticks [7 9 15 17 23 28 33]; end: halted at tick 33 | ✅ | editor: E213 · local: V4 |
| `pipe-timing` | send at tick 3; output tick pins shift -> I/O -> execute order and the flush after the halt | out [7] at ticks [6]; ended tick 6 | out [7] at ticks [6]; end: halted at tick 6 | ✅ | editor: E213 · local: V4 |
| `pipe-burst` | blocking on a full pipe and draining it: output ticks (the receiver's gaps let values catch up, so this does not settle OPEN 1) | out [1 2 3 4] at ticks [13 15 17 19]; ended tick 19 | out [1 2 3 4] at ticks [13 15 17 19]; end: halted at tick 19 | ✅ | editor: E222 · local: V4 |
| `literal-walks` | OPEN 4: expected 123 (east), 54 (west, space ignored), 78 (south) | out [123 54 78] at ticks [8 16 23]; ended tick 23 | out [123 54 78] at ticks [8 16 23]; end: halted at tick 23 | ✅ | editor: E222 · local: V4 |
| `flush` | send at tick 3, halt at tick 4; output must still appear (tick = 3 + pipe length - 1) | out [5] at ticks [13]; ended tick 13 | out [5] at ticks [13]; end: halted at tick 13 | ✅ | editor: E222 · local: V4 |
| `at-revisit` | OPEN 5: he crosses @ again at tick 8; no error expected; outputs 7 every 8 ticks (never halts) | out 7 at ticks [6 14 22 30 38 46 54 62] (paused at 64); no error when crossing `@` | out [7 7 7 7] at ticks [6 14 22 30]; end: tick-cap at tick 30 | ✅ | editor: E222 · local: V4 |
| `no-pipe-side` | OPEN 6: expected runtime error no-pipe at the r, tick 2 | error at tick 2: "'r' has no pipe to read from — the room has no incoming pipe" at editor cell (102,101) = row 2, col 3 | out [] at ticks []; end: runtime-error:no-pipe@2,3 at tick 2 (runtime-error:no-pipe@2,3 at tick 2: man #0 at 2,3 on glyph 'r') | ✅ | editor: E222 · local: V4 |
| `split` | split order: the right-hand (south) copy should send first -> outputs 2 then 1 | out [2 1] at ticks [5 6]; ended tick 6 | out [2 1] at ticks [5 6]; end: halted at tick 6 | ✅ | editor: E222 · local: V4 |
| `collision` | OPEN 3: both copies land on the same cell at tick 4; expected both stop, run ends, no error | no output; ended tick 4, no error | out [] at ticks []; end: halted at tick 4 | ✅ | editor: E222 · local: V4 |
| `spawn-order` | OPEN 2: both execute Z at tick 2; reading order reports the top-right room's man (row 2, col 9) | error at tick 2: "stepped on 'Z', which is not an instruction" at editor cell (108,101) = row 2, col 9 | out [] at ticks []; end: runtime-error:bad-op@2,9 at tick 2 (runtime-error:bad-op@2,9 at tick 2: man #0 at 2,9 on glyph 'Z') | ✅ | editor: E222 · local: V4 |
| `consecutive-send` | OPEN 1: second output at tick 6 if a full run advances together, at tick 7 if only into cells free at the start of the tick | out [1 1] at ticks [5 6]; ended tick 6 (no output at tick 4, `1` at tick 5, `1 1` at tick 6) | out [1 1] at ticks [5 6]; end: halted at tick 6 | ✅ | editor: runner-run2 E168 · local: runner-run2 V1 |

Also in this folder: `at4h.man` (the brief's first board: A=4, no output, halts at tick 3) and
`echo.man` (input → output loop used for the visualizer check of pipes and rounds).

## How each OPEN item of language.md is settled (confirmed by the editor)

| OPEN item | Local behaviour | Probe |
|---|---|---|
| 1. Shift order of a full run | Each pipe is shifted from the destination end backward, so a full run advances together | `consecutive-send` (not `pipe-burst`, see below) |
| 2. Spawn order | Reading order (top to bottom, then left to right) | `spawn-order` |
| 3. What "touch" means | Two men on one cell after movement, or two men swapping cells, both stop; a halted man still counts as an occupant | `collision` |
| 4. Literal inner digits / opening tick | No-ops when walked along the literal's axis; an inner digit walked across is a plain one-digit load | `literal-walks` |
| 5. `@` walked over | No-op | `at-revisit` |
| 6. "Side it needs" | `s`/`S` need at least one outgoing pipe in the room, `r`/`R`/`U`/`q` at least one incoming pipe, else `runtime-error:no-pipe` | `no-pipe-side` |

Not probed yet (spec text only, covered by unit tests): nearest-pipe distance and tie-break
(`tests/test_pipes.py`, `TestNearestPipe`), `S` all-or-nothing, `R`/`U` with several pipes.

## Pipe shift order (OPEN 1)

What the editor showed (`pipe-burst`, E222): values sent into a full pipe wait, the sender blocks,
and the queue drains one value per tick at the receiver's pace, with the output ticks in the table.
That does **not** show that a full run advances together. The Codex review (finding 2) re-ran the
probe with a rule that moves a value only into a cell that was free at the start of the tick, and
got the same outputs and ticks, because the receiver's gaps between reads let the values catch up.
The same review found no difference in verdict or finish tick between the two rules on the 22
public and 39 review cases of the three graded boards; this run (runner-run2) re-checks that the
boards' tick counts are unchanged by its own interpreter fixes, not the shift rule.

`consecutive-send` separates the two rules: two sends on consecutive ticks into a 3-cell output
pipe. Locally (whole run advances) the outputs come at ticks 5 and 6; under the start-of-tick rule
they would come at 5 and 7. The contest editor shows 5 and 6 and ends at tick 6 (runner-run2 E168),
so the editor follows the local rule on the one case where the two rules differ.

## Resolved

- **OPEN 1, shift order:** a full run of pipe cells advances together in one tick
  (`consecutive-send`, runner-run2 E168). `pipe-burst` (E222) confirms blocking and draining only.
- **OPEN 2, spawn order:** reading order; the top-right room's man is created before the lower-left one (`spawn-order`, E222).
- **OPEN 3, touch:** two men landing on the same cell both stop, with no error, and the run ends when nobody is left (`collision`, E222). The swap case and touching a halted man are not probed.
- **OPEN 4, literals:** inner digits and the opening backtick are no-ops along the literal's axis; a walk west reads the digits reversed, spaces are ignored, and vertical literals read top to bottom when walked south (`literal-walks`, E222).
- **OPEN 5, `@`:** a no-op when walked over again (`at-revisit`, E222).
- **OPEN 6, side it needs:** `r` in a room with only an outgoing pipe is a no-pipe error at the `r`, tick 2 (`no-pipe-side`, E222).
- Also confirmed: split order (the right-hand copy sends first, `split`), the output flush after the last man halts (`flush`, `pipe-timing`), and the tick order shift → I/O → execute → move (`pipe-timing`, `move-arith`).
