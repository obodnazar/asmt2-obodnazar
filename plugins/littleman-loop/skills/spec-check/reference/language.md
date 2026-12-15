# Littleman semantics, condensed

Condensed on 15 Dec 2026 from the contest's own pages:
- [language reference](https://icfpcontest2026.com/language-reference)
- [split](https://icfpcontest2026.com/split)
- [grading](https://icfpcontest2026.com/grading)
- [textbook](https://icfpcontest2026.com/textbook)
- the four problem pages

This is the spec the interpreter is built from. When this file and the contest site disagree, the contest site and its editor win: record the disagreement in `conformance/README.md` and stop for a human. Items marked **OPEN** are not settled by the text. Each one needs a small board stepped in the contest editor and the result written down in `conformance/` (see the spec-check skill).

## 1. Machine

- The board is a grid of ASCII characters. Short lines are padded with spaces to the longest line.
- A **room** is a rectangle with `+` corners, `-` top and bottom walls and `|` side walls. Rooms do not overlap or nest.
- **Little men** spawn at every `@` inside a room, facing east. Each room may hold at most one `@`.
- Every man holds three signed 64-bit integers that wrap on overflow, all starting at 0:
  - `A`, the main hand;
  - `B`, the off hand;
  - `BP`, the backpack.
- A man never leaves his room. Stepping onto a wall is an **error**, and an error ends the whole program.
- Execution is fully deterministic.

## 2. One tick, in this order

1. **Pipes shift.** Every value moves one cell toward its destination if the next cell is free.
2. **I/O.**
   - First, a value at the end of the output pipe is emitted.
   - Then, if the input pipe's source cell is free and input is available, the next input value is placed there.
3. **Execution.** Every live man executes the instruction under him, in creation order. Displays consume their pipes in this phase too.
4. **Movement.** Every man that is not blocked and not halted moves one cell in his current direction.

Consequences:
- A value sent in tick t starts moving in tick t+1.
- A value can move and be read in the same tick.
- A turning instruction (`> < ^ v V X d a x U`) changes the direction before this tick's move.

### OPEN items

- **Shift order.** When a run of adjacent pipe cells is full, does the whole run advance together in one tick, or does only the front value move? The likely answer is that cells are processed from the destination end backward, so the whole run moves.
- **Spawn order.** The likely answer is reading order: top to bottom, then left to right.
- **What "touch" means.** "Touches another little man" probably covers two cases:
  - landing on the same cell;
  - swapping cells in the same tick. The split page says so for men in the same room.

## 3. Instructions

| Glyph | Effect |
|---|---|
| `@` | Spawn point. Acts as a no-op when walked over. **OPEN:** check that it is not a bad-op. |
| `0`–`9` | `A = digit`. |
| `` `…` `` | Numeric literal (see §5). |
| `M` | `B = A`. |
| `W` | Swap `A` and `B`. |
| `+ - *` | `A = A op B`. |
| `/` | `A = floor(A / B)` and `B = remainder`, floored so that `(A/B)*B + rem = A`. If `B = 0`, then `A = 0` and `B` keeps the dividend. |
| `%` | `A = A mod B`, taking the sign of `B`. Gives 0 if `B = 0`. |
| `N` | `A = -A`. |
| `& \| ~` | AND, OR and XOR over 64 bits in two's complement. |
| `{` | `A = A << B`. Gives 0 if `B` is outside 0–63. |
| `}` | `A = A >> B`, arithmetic. Gives 0 if `B < 0`, and sign-fills if `B > 63`. |
| `> < ^` / `v V` | Head east, west or north / head south. |
| `X` | Turns by the sign of `A`: clockwise if `A > 0`, counter-clockwise if `A < 0`, straight on 0. |
| `.` and space | No-op. |
| `H` | Halts this man. |
| `b` | `BP = A`. |
| `m` | `BP -= 1`, with no clamp. |
| `d` | Turns clockwise if `BP > 0`. |
| `a` | Turns counter-clockwise if `BP > 0`. |
| `x` | Turns clockwise if `BP & 1`, otherwise counter-clockwise. It always turns. |
| `]` | `BP >>= 1`, arithmetic. |
| `q` | `BP` = number of values currently in the nearest incoming pipe. |
| `s` | Sends `A` into the nearest outgoing pipe. Blocks while that pipe's source cell is occupied. |
| `S` | Sends `A` into every outgoing pipe. Blocks unless every one of them has a free source cell. |
| `r` | Receives into `A` from the nearest incoming pipe. Blocks if its destination cell is empty. |
| `R` | Receives from any incoming pipe that has a value ready. Ties go to reading order. |
| `U` | Like `R`, but on success the man turns away from the side of the room the value came from. |
| `Y` | Split (see §6). |

Any other character a man steps on is a **bad-op** error.

Running `s S r R U q` in a room with no pipe on the side it needs is a **no-pipe** error.

**Blocked** means the man does not move this tick and retries next tick.

## 4. Pipes

- A pipe carries values one way between two rooms. It is at least 2 cells long, and each cell holds at most one value.
- It is drawn with body glyphs (`-` on horizontal runs, `|` on vertical ones) and arrowheads `> < ^ v` pointing with the flow.
- It starts at an arrowhead whose backward cell is on the source room's border.
- Every bend is an arrowhead pointing in the new direction.
- It ends at the first arrowhead whose forward cell is on the border of another room. That last arrowhead may itself be a bend.
- These are **load errors**:
  - a wrong body glyph;
  - a body glyph running into a wall;
  - an arrowhead pointing back along the flow;
  - a pipe one cell long.
- **Nearest pipe:** the Manhattan distance from the instruction's cell to the pipe segment attached to this room. That is the source segment for outgoing pipes and the destination segment for incoming ones. Ties go to reading order of that segment. "Nearest" means nearest, not "nearest that can proceed".
- **OPEN:** "on the side it needs" probably means "has at least one outgoing pipe" (for `s`/`S`) or "at least one incoming pipe" (for `r`/`R`/`U`/`q`). Check this.

## 5. Numeric literals

- Backticks pair independently along rows and along columns: the 1st with the 2nd, the 3rd with the 4th, and so on.
- A backtick that pairs on neither axis is a load error.
- Between a pair, only digits and spaces are allowed. Spaces are ignored.
- The value is loaded into `A` when the man steps onto the **closing** backtick in his walking direction. So `` `123` `` loads 123 walked east and 321 walked west.
- The value must fit in 64 bits read in both directions, or the board is rejected at load.
- Walked along an axis it does not delimit, a backtick is a no-op. An empty literal is also a no-op.
- A digit walked in a direction where it belongs to no literal is an ordinary one-digit load.
- **OPEN:** are digits inside a literal no-ops when walked along the literal's own axis? (Probably yes.) Is the opening backtick a no-op?

## 6. Split `Y`

- Two copies are born on the cells to the man's left and right, relative to his heading. Each copy heads away from the `Y`, and the original disappears.
- Both copies carry `A`, `B` and `BP`.
- The tick after birth, each copy executes the instruction it was born on, then moves.
- **Order:** the right-hand copy takes the original's place in creation order. The left-hand copy becomes the newest man.
- `Y` is unconditional:
  - a wall on a birth cell is an error;
  - another man on a birth cell kills both;
  - two splits putting copies on the same cell kill both.
- More than 65,536 live men is an error.

## 7. I/O rooms

- The **input room** is a 3×3 room (walls included) with `I` inside and exactly one outgoing pipe.
- The **output room** is the same with `O` and exactly one incoming pipe.
- Load errors:
  - a pipe in the wrong direction;
  - a second pipe;
  - a second input room or a second output room.
- An I/O room with no pipe is legal.
- Input is a stream of integers. Output is every value that reaches the end of the output pipe, appended in order.

## 8. Ending a run, judging and rounds

- A man **stops** when he executes `H` or touches another man (both stop). A stop is not an error.
- A **run ends** in one of three ways:
  1. every man has stopped;
  2. an error: wall, bad-op or no-pipe;
  3. the step cap is hit. The default is 5,000,000 ticks; `tickCap` is null for all four problems.
- **Output flush:** when the last man stops with values still in the output pipe, pipes and I/O keep ticking until that pipe drains, or until the cap.
- **Pass:** a case passes as soon as it has emitted exactly the expected stream; the board does not need to halt.
- **Fail:** a case fails on the first wrong value, or if the run ends before all expected output is out.
- **Rounds:**
  - All rounds of a case run on **one** machine, with no reset.
  - The input for round N+1 is withheld until every expected output of round N has been emitted.
  - A round with no expected output releases the next round at once.
  - Withheld input looks exactly like an empty input pipe.

## 9. Not needed for our four boards

The LM-75 display (`+ : =`) is not needed. The interpreter should still parse a display room, so lesson boards `screen*.man` load, and it should report "display not supported" clearly instead of crashing.

## 10. Size limits that matter to us

- Board file up to 10 MB. Footprint scoring does not matter for the course, which is pass/fail only, so large boards are fine.
- Value ranges:

| Problem | Values | Size limits |
|---|---|---|
| Reverse | ±1,000,000 | n ≤ 16, 1–3 rounds |
| Memory | ±1,000,000 | 100 cells, up to 1,000 input tokens |
| Matmul | entries ±99 | N, M, K ≤ 16, so at most 256 + 256 inputs and 256 outputs |

## Machine-readable facts

`GET https://icfpcontest2026.com/api/v1/public/problems/<slug>` returns a problem as JSON, including `tickCap` (null means the 5,000,000 default) and `publicTestData`. You do not need it offline: the public cases are already in `littleman-public-cases.json`.
