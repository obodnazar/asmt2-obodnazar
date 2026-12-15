# runner · notes

## Understanding (inspect)

- **Input to the runner:** a `.man` board (ASCII grid, padded to the longest line) and a stream of
  integers. A case is `{"name", "rounds": [{"in": [...], "out": [...]}]}`; the public file maps
  task key → list of cases.
- **Output:** the integers that reach the end of the output room's incoming pipe, in order.
- **Bounds the interpreter must handle:** signed 64-bit wraparound on every op; boards up to 10 MB;
  up to 65,536 live men; default cap 5,000,000 ticks (must finish in minutes with a few men);
  values per task: reverse ±1e6 n≤16; memory ±1e6, ≤1000 tokens; matmul ±99, dims ≤16.
- **Tick order (language.md §2):** pipes shift → I/O (emit output, then load input) →
  every live man executes in creation order → every non-blocked, non-halted man moves.
- **Rounds:** one machine per case. Round 1 input is fed at once; round N+1 is fed only after all
  of round N's expected outputs have been emitted (a round with empty `out` releases the next one
  at once). Withheld input = empty input pipe. Machine state carries over.
- **Success for a case:** the emitted stream equals the concatenated expected stream; checked value
  by value as it appears; passes the moment the last expected value is out (no halt needed).
  Fails on first wrong value, or if the run ends (all halted + output drained, error, cap) first.
- **Success for this task (workflow §5):** runner tests pass; `lm cases` runs the public file;
  `@4H` steps correctly in the visualizer (A=4, no output, halted); `conformance/README.md` exists.

## Environment facts

- Python 3.14.7, uv 0.13.0. `pytest` is **not** installed and **not** in the offline uv cache
  (setuptools is). Tests are written as `unittest.TestCase` so they run with
  `python3 -m unittest` offline now and are collected unchanged by pytest once `uv sync` can
  fetch it. Fetching pytest needs the network → human decision at the end.

## Open spec items I will settle by a stated default (to be checked by probes)

1. Pipe shift: process each pipe from the destination end backward → a full run advances together.
2. Spawn order: reading order.
3. Touch: same cell after movement, or swap of cells in the same tick → both stop.
4. Literal inner digits and the opening backtick: no-op when walked along the literal's axis.
5. `@` walked over: no-op.
6. "Side it needs": the room has at least one outgoing (s/S) or incoming (r/R/U/q) pipe.

## Plan

**Layout** (`littleman/`): `pyproject.toml` (setuptools backend, which is in the offline uv cache;
`[dependency-groups] dev = ["pytest"]`), package `src/lm/`, tests in `tests/`.

| Module | Role |
|---|---|
| `lm/parser.py` | text → `Board`: padded grid, rooms (traced from `+` corners in reading order), men, I/O rooms, display rooms, pipes (traced from arrowheads whose back cell is a wall), literals (backticks paired per room row/column). `LoadError(what, row, col)`. |
| `lm/machine.py` | `Machine(board)`, `feed()`, `step()` in §2 order, `output`, `tick`, `ended`, `stop`, `state()`. Runtime errors are recorded as a stop, never raised past `step()`. Stall detection: a tick where nothing moved, no I/O and every live man was blocked is a fixed point → reported as `tick-cap` ("stalled since tick N") without burning 5M ticks. |
| `lm/harness.py` | cases file, fresh `Machine` per case, compares each value as emitted, releases round N+1 after round N's last expected value, `CaseResult` with every fact the contract lists. |
| `lm/reference.py` | plain-Python solutions + seeded case generator with the verify-skill edge cases. |
| `lm/trace.py` + `lm/viewer.py` | record `Machine.state()` per tick; write one self-contained HTML file (JS only replays frames). |
| `lm/cli.py` | `lm run / case / cases / report / gen / view`, exit codes 0–5 as in the contract. |

**Positions** in messages are 1-based `row,col` of the board file.

**Trace format** (JSON embedded in the HTML): `{grid:[lines], pipes:[{id, cells:[[r,c]..], role}],
input:[..], rounds:[{in_start, out_end}], frames:[{t, men:[[id,r,c,dir,A,B,BP,status]], pipes:{id:[[i,v]..]},
consumed, emitted, stop}]}`. Integers beyond ±2^53 are written as strings so JS never rounds them.

**Tests** (unittest, pytest-collectable): every §3 instruction incl. `/ %` with negatives and zero,
shifts outside 0–63, wraparound; literal pairing (horizontal, vertical, reversed, spaces, accidental
vertical pairing → load error); pipe timing, capacity, blocking on send/receive, nearest pipe and
tie-break, `S` all-or-nothing, `R`/`U` with several pipes; I/O room rules; split, collisions, `@4H`,
output flush; harness: fresh machine, state across rounds, withheld round, pass without halting,
each stop reason and exit code; parser load errors with positions.

**Then:** conformance probes in `conformance/`, run locally, editor column filled by a human.

## Current state (decide)

- Built: `src/lm/` (parser, machine, harness, reference, trace, viewer, cli), 106 unittest tests (V1),
  `RUNNER.md`, `conformance/` with 10 probes + `make_probes.py`, `views/at4h.html`, `views/echo-rounds.html`.
- Checked: V1 tests, V2 batch on the public file (triangle, @4H probe, 0/6 as expected, exit 1),
  V3 @4H trace and a browser step-through, V4 local probe results. Speed: ~1.3 s per 1M ticks with
  one man, ~4 s CPU per 1M with two men and busy pipes.
- Behaviour choices that the editor must confirm are listed in `conformance/README.md`.
- **Waiting for the human (D2):** editor observations for the probes; one networked `uv sync`
  (pytest is not in the offline cache); approval to put the commands in the root README.
- After the observations: fill the Editor column, fix any mismatch with a regression test named
  after the probe, rerun V1, then Finish (commit with the accepted V id).

## Update (after the editor comparison)

- The human chose "You step them" (E155). The agent stepped all probes in the official editor in the
  in-app browser: every probe matches local exactly (E213, E222). The conformance README is filled in.
- V5 tests pass, V6 local probes unchanged → decision: Finish.
- Still open for the human, outside this task's finish conditions: one networked `uv sync`, so
  `uv run lm …` and `uv run pytest` work (until then: `PYTHONPATH=src python3 -m lm …`); approval
  to copy the command table into the root README.
