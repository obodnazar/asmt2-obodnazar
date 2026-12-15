---
name: board-design
description: Techniques and pitfalls for designing Littleman boards - control flow with X and the backpack, register pressure, pipes as queues and delay-line memory, rounds that never halt, splitting work across rooms, and generating large boards from a script. Use in the plan and implement phases of a board task.
---

# littleman-loop · board-design

These are patterns, not proofs. Every one must be confirmed on the local runner with a small board before you build on it. If the runner and this file disagree, believe the runner. If the runner and the contest editor disagree, believe the editor (see spec-check).

## The core difficulty

A man holds three numbers: `A`, `B` and `BP`. The tasks need to keep up to 16 values (reverse), 100 cells (memory) or 512 inputs (matmul). Two places can hold more:
- **values in pipes**: a pipe holds as many values as it has cells;
- **more men**: each room can hold one man with his own three registers.

Plan where every value lives at every moment before you draw anything.

## Control flow

- **Loops.** A loop is a closed path on the board. Make it rectangular, so each instruction is crossed in only one direction. Walking back over `s` or a digit runs it again.
- **Counted loops.**
  - `b` sets `BP` from `A`.
  - `m` decrements it.
  - `d` turns clockwise while `BP > 0`; `a` turns counter-clockwise.

  The textbook's `loop.man` prints 5 three times this way:
  ```
  +------+  +-+
  |@3b5v |>>|O|
  | >  v |  +-+
  |Hdms< |
  +------+
  ```
- **Branches on a value.**
  - `X` turns clockwise if `A > 0`, counter-clockwise if `A < 0`, and goes straight on 0.
  - To test `A == k`: put `k` in `B`, run `-`, then `X`. Zero goes straight.
  - To get `A` back afterwards, run `+`, because `B` is unchanged.
- **Bits.** `x` and `]` walk the bits of `BP`.
- **Counting values.** `q` puts the number of values in the nearest incoming pipe into `BP`. A pipe can serve as a counter.
- **Constants.**
  - A digit sets `A`.
  - Larger numbers come from a literal like `` `100` ``, or from arithmetic.
  - Every digit cell on a man's path overwrites `A`, so keep digits off paths that carry live values.

## Rounds and streams

- **Reverse and Memory:** the input arrives in rounds or as an open-ended stream. The board must **never halt**: after a round or operation it goes back to the top of its loop and blocks on `r` until more input arrives. A case passes as soon as its output is complete.
- **Withheld input:** the harness releases the next round only after this round's expected output has been emitted. A board that waits for "the rest of the input" before printing will deadlock.
- **No leftover state:** per-round state, such as counters and queue contents, must be back to its starting shape before the next count is read.

## Pipes as storage

- **A pipe is a FIFO queue.** You send at the source end and receive at the destination end. A send blocks while the source cell is occupied. A value needs about one tick per cell to cross.
- **A delay line, or ring.** Rooms `P` and `Q` are joined by a pipe `P→Q` and a pipe `Q→P`.
  - `Q`'s man runs an echo loop forever: `r`, then `s`, on a rectangular path.
  - `P`'s man then has a queue with a capacity of about both pipe lengths plus one.
  - `r` takes the front value, `s` appends at the back, and `r` followed by `s` rotates by one.
  - Fill it at start-up with a counted loop of `s`. For example, 100 zeros for Memory.
- **Reverse with a queue.** Output the last value by rotating `n − 1` values, then take one value out without putting it back. Repeat with `n − 1`. That is O(n²) rotations, at most 136 for n = 16, which is cheap.
- **Indexed access.** Rotate `addr` steps, act on the front value, then rotate the rest of the way, so the ring always returns to the same alignment. Another option is to store `(tag, value)` pairs and compare tags with the `-`/`X`/`+` test above.
- **Matrix product as a stream.** Keep `B` in a ring in row-major order and a ring of `K` accumulators.
  - For row `i`, for each `t`, read `A[i][t]` once.
  - Then walk the `K` values of row `t` of `B`, adding `A[i][t]·B[t][j]` into accumulator `j`.
  - After all `t`, emit and clear the `K` accumulators.

  `A` has to be stored first, because all of `A` arrives before any of `B`.

## More men, fewer registers

- **Rooms as subroutines.** A room whose man receives two values and sends back their product, sum or comparison works like a subroutine call. It costs a few ticks of pipe latency and frees two registers in the caller.
- **Several pipes in one room:**
  - `s`, `r` and `q` use the pipe **nearest to the instruction cell**, with ties going to reading order. Put each instruction next to the pipe end it is meant for.
  - `S` writes to every outgoing pipe, all or nothing.
  - `R` and `U` read whichever incoming pipe is ready.
- **Two men in one room** must never meet. Same cell or swapping cells kills both, and that is not reported as an error: the board just goes quiet. Prefer one man per room.

## Pitfalls that cost time

- **Walls.** Stepping onto a wall is a fatal error. After every turn, check what lies ahead.
- **Path cells run.** Any non-space cell on a path is executed, including a crossing of two paths. Use spaces or `.` for corridors.
- **Backticks pair along rows and along columns.** Two literals stacked with aligned backticks form a vertical pair, and that is a load error. Stagger them.
- **Pipe drawing:**
  - body `-` on horizontal runs and `|` on vertical ones;
  - an arrowhead at every bend;
  - the first arrowhead touches the source wall, and the last one points into the destination room's wall;
  - at least 2 cells.
- **I/O rooms** are 3×3 with exactly one pipe: out of `I`, into `O`.
- **The tick cap is 5,000,000.**
  - Estimate ticks for the largest allowed input before building. Measure again after.
  - Keep a 2× margin, because the reference counts ticks its own way.

## Generate big boards from a script

Draw small boards by hand. For anything with long pipes or repeated structure, write `boards/gen/<task>.py`, which builds the grid from helpers: `room(x, y, w, h)`, `put(x, y, text)` and `pipe([points])`.
- It must write `boards/<task>.man`.
- It must assert basic shape rules before writing.
- Commit the generator together with its output.
- Always re-run the generator, never hand-edit the generated file. That keeps board revisions reproducible.
