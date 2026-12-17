# runner · run 2 · notes

Follow-up of the accepted runner (run 1 in `runs/runner/`). Brief: the independent Codex review
`../reviews/codex-2026-12-17/REVIEW.md`, limited to its interpreter findings 2, 3, 6, 10 and 11.
No board, generator, public case or earlier run changes.

## Understanding (inspect)

Input and output format, bounds and rounds are unchanged from run 1 (`runs/runner/NOTES.md`).
Success for this run:

- each finding below is fixed and has a regression test; the whole unit suite passes;
- `uv run lm report` and every held-out case file of reverse-a-list, memory and matmul
  (`cases/generated/`, `cases/verifier/` and the review's own case files) still pass, with the
  same tick count per case as before the change (baseline taken before any edit);
- the consecutive-send probe is in `conformance/` with its local result, and the README claims
  only what the editor showed. Its editor check needs the human's OK.

Reproduced before any edit (review fixtures, local runner at `cd4179a`):
`outside spawn: halted 1`; `4301 zeros: ValueError …`; `initial worker limit: 1 65537 None`;
`misplaced Memory output accepted: True`; `corner-source` → `runtime-error:no-pipe@2,11`;
`corner-dest` → `load-error:pipe-into-corner@3,8`; `nested` → `halted` at tick 2.

## Plan

| Finding | Change | Regression test |
|---|---|---|
| 2 · shift order | `conformance/README.md`: `pipe-burst` shows that blocked values queue and drain one per tick, not that a full run advances together (a snapshot rule gives the same ticks). Add probe `consecutive-send` (`@1ssH`, 3-cell pipe) to `make_probes.py`; local: out `[1 1]` at ticks `[5 6]` (cascade); a snapshot rule gives `[5 7]`. Editor column pending the human. | the probe board's local output ticks pinned in `tests/test_pipes.py` |
| 3 · corner endpoints | `parser.py`: an arrowhead whose back cell is an ordinary room's corner starts a pipe; a pipe may end at an ordinary room's corner. The side comes from the pipe's heading there (leaving east = E side, arriving heading east = W side), so `U` and the nearest-pipe rule stay defined. A display corner still gives a load error at both ends. | both review fixtures; a display-corner load error |
| 6 · invalid layouts | `parser.py`: any `+` that traces a full rectangle overlapping an already found room → `load-error:nested-room` (inside the interior) or `overlapping-rooms`; an `@` outside every room → `load-error:spawn-outside-room`, both at the offending cell. | nested, shared-wall, spawn outside |
| 10 · limits | `_literal_values`: count significant digits in each direction before `int()`; more than 19 → `literal-too-large`; all zeros = 0. More than 65,536 spawns → `load-error:too-many-men` at the 65,537th `@` (reading order). | 4301 zeros loads as 0; 4301-digit literal rejected; 65,537 spawns rejected, 65,536 accepted |
| 11 · Memory checker | `reference.check_case`: one 100-cell state per case, each round's reads compared with that round's `out`. | the review's misplaced-output case is rejected; public memory cases still accepted |

Order: 11, 10, 6, 3 (cheapest first), then 2, then the full re-run against the baseline.

## Status (implement done)

- Findings 3, 6, 10 and 11 are fixed in `parser.py` / `reference.py`, with tests in
  `test_pipes.py` (`TestCornerEndpoints`), `test_layout.py`, `test_literals.py`,
  `test_split_collide.py` (`TestStartupMenLimit`) and `test_harness.py`
  (`TestMemoryReferenceCheck`). Suite: 123 tests pass (V2). Every board and probe parses to the
  same rooms, spawns and pipes as before.
- Finding 2: probe `conformance/consecutive-send.man` added (local: out [1 1] at ticks [5 6], V1),
  pinned in `test_pipes.py`; `conformance/README.md` no longer says the editor settled OPEN 1.
  The old probe files are byte-identical after `make_probes.py`.
- Baseline for tick comparison: the first background run may have overlapped the first parser
  edit, so it is re-run from `git archive HEAD` (cd4179a) in the scratchpad.
- Still open: the editor step of `consecutive-send` needs the human's OK. The root `README.md:177`
  (outside `littleman/`) still says the editor confirmed the shift rule via `pipe-burst`.

## Result

- Human approved the editor step (E143). Official editor: `consecutive-send` out [1 1] at ticks
  [5 6], ends tick 6 (E168), identical to local V1. OPEN 1 is settled by this probe, not by
  `pipe-burst`. The shift rule in `machine.py` is unchanged. Accepted as D3.
