# triangle · notes

## Inspect (what the brief says, in my words)

- **Input:** one integer `n` on the input stream. **Output:** one integer, `1 + 2 + … + n` (0 when `n = 0`).
- **Bounds:** `0 ≤ n ≤ 1000`, so the answer is at most 500 500. No overflow risk in 64 bits, and
  the intermediate `n·(n+1)` is at most 1 001 000.
- **Rounds:** every public case has one round with one input and one output. Nothing in the brief
  promises more rounds, but a board that returns to its `r` after each answer handles any number
  of rounds without leftover state, so that is what I build. The case passes as soon as the
  expected value has been emitted; the board does not need to halt.
- **Success:** all 6 public cases pass (`lm cases --task triangle`), seeded held-out cases from
  `lm gen` pass (edge cases 0, 1, 1000 always included), the `board-verifier` subagent finds no
  break, and `n = 1000` uses far less than half the 5 000 000 tick cap.
- **Preconditions:** runner exists and its 106 tests pass (checked again at the start of this run);
  `conformance/README.md` records editor matches for movement/arithmetic (`move-arith`, which
  covers `M W / * -`) and pipes (`pipe-timing`, `pipe-burst`). This is the first board task.

## Plan

One room, one man, closed formula instead of a loop over 1..n:

```
r  M  1  +  *  W  2  W  /  s
A=n B=n A=1 A=n+1 A=n(n+1) A=n,B=n(n+1) A=2 A=n(n+1),B=2 A=n(n+1)/2 send
```

- Values: `n` arrives in `A`; after `*` the product lives in `A`; `W 2 W` parks it in `B` for one
  step so the divisor 2 can be loaded, then swaps back. `/` is floored division and `n(n+1)` is
  even and non-negative, so it is exact.
- Path: a rectangle. East along row 2 through the instructions, `v` at the east end, west along
  row 3 (spaces only), `^` under the `>` next to `@`, north onto `>`, then east again to `r`, which
  blocks until the next round's input. `@` is only on the first walk. The first drawing put `^`
  under `@`, and the man walked north past `@` into the wall (`runtime-error:wall@1,7`).
- Only one incoming pipe (from `I`) and one outgoing pipe (to `O`), so "nearest pipe" cannot pick
  the wrong one.
- Tick estimate: about 15 ticks per answer plus a few ticks of pipe latency, independent of `n`.

## After finish

Accepted (D2, commit ea0be22). A note on the trace: its "Human interventions" lists `E2` and
`E62`, and neither came from the human. `E2` is the task message from the parent Claude session
that started this run. `E62` is the `board-verifier` subagent's hand-back, which the hook
recorded as a human message. The human made no hint, approval, edit or instruction in this run.
That misclassification is a plugin hook issue, left for the human. The plugin is outside
`littleman/`.
