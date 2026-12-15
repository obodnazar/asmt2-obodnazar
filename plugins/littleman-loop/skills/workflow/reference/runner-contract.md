# Runner contract

These are the interface rules that the later steps of the workflow rely on. Inside them, the agent chooses the internals and records why in `runs/runner/NOTES.md`.

## Constraints

- **Language and tools:**
  - Python 3.11+.
  - Standard library only at run time.
  - `pytest` for tests.
  - `uv` for the environment (`pyproject.toml` in `littleman/`).
- **Offline:** after `uv sync`, everything must work with the network off.
- **One interpreter:** the CLI runner, the harness, the trace and the visualizer all use the same `Machine` class. The visualizer replays states that `Machine` produced. It never re-implements any rule.
- **Speed:** a board at the 5,000,000-tick cap with a few men must finish within a few minutes. Record a trace only when one is asked for.

## Layers, kept apart

1. **`parser`:** board text to grid, rooms, men, pipes and literals. It reports load errors with a position and a reason.
2. **`machine`:**
   - `Machine(board)` is a fresh machine.
   - `feed(values)` appends input.
   - `step()` advances one tick, in exactly the order given in `language.md` §2.
   - It exposes `output` (the integers emitted so far), `tick`, and `state()`, which is plain data for the trace.
   - It knows nothing about expected outputs.
3. **`harness`:**
   - It owns the cases.
   - For each case it builds a **fresh** `Machine`.
   - It feeds round 1 and compares each emitted value **as soon as it appears**.
   - It releases round N+1 only after round N's expected outputs have all been emitted. A round with no expected output releases the next one at once.
   - Machine state carries over between rounds of the same case.
   - A case passes the moment every expected value has been emitted in order. The board does not have to halt.
4. **`cli`** and **`viewer`**: thin layers on top of the three above.

## Commands

The exact names may differ. Document the final ones in the root README.

| Command | What it does | Exit status |
|---|---|---|
| `uv run lm run BOARD --input "4"` | Runs on free input. Prints the outputs, the stop reason and the tick count. | 0 on a normal end; otherwise as listed below |
| `uv run lm case BOARD --task KEY --case NAME [--cases FILE]` | Runs one case with all its rounds. | 0 pass, 1 fail, codes below for other stops |
| `uv run lm cases BOARD --task KEY [--cases FILE] [--report FILE]` | Runs every case in the file. The public file is the default. | 0 only if all pass |
| `uv run lm report` | Runs all four boards on the public file and writes `reports/public-report.md`. | 0 only if all pass |
| `uv run lm gen --task KEY --seed S --count N -o FILE` | Writes held-out cases in the public-file format. A plain-Python reference solution computes the expected outputs. | 0 |
| `uv run lm view BOARD (--input "…" \| --task KEY --case NAME) -o view.html` | Writes a **self-contained** HTML file with the trace embedded, so it opens offline from disk. | 0 |

### Exit statuses and stop reasons

| Exit | Stop reason |
|---|---|
| 1 | `wrong-output`, `ended-before-output` |
| 2 | `load-error:<what>@<row>,<col>` |
| 3 | `runtime-error:<wall\|bad-op\|no-pipe\|too-many-men>@<row>,<col>` |
| 4 | `tick-cap` |
| 5 | `unsupported:<feature>`, for example the LM-75 display |

The default tick cap is 5,000,000, and `--max-ticks` overrides it.

### What every failure report contains

These are the facts the agent acts on:

- case name, and round number;
- expected stream, and actual stream for that round;
- index of the first mismatch;
- tick when the run stopped, and the stop reason;
- for runtime errors: the man, his cell and the glyph he was on.

The batch summary prints:
- `PASS` or `FAIL` for each case;
- passed / total;
- the largest tick count seen, as a percentage of the cap.

## Visualizer

It shows:
- the original ASCII board, with the layout unchanged;
- a tick counter;
- **next tick** and **previous tick** controls, and a jump to a tick number;
- for each man: his position, which is highlighted on the board, his direction, `A`, `B`, `BP`, and whether he is running, blocked or halted;
- for each pipe: the value in every cell, either listed or shown when you select the pipe;
- the input still waiting and the output so far, with round boundaries marked.

A terminal view would also satisfy the brief. The self-contained HTML file is preferred because it is easy to show at the defence.

## Tests the runner must have before any board is attempted

- One test per instruction in `language.md` §3, including the edge cases written there:
  - division and modulo with negative numbers, and with zero;
  - shifts outside 0–63;
  - 64-bit wraparound.
- Literal pairing:
  - horizontal, vertical, reversed and with spaces;
  - stacked literals pairing vertically by accident, which is a load error.
- Pipes:
  - shift timing, capacity, blocking on send and on receive;
  - nearest-pipe choice and its tie-break;
  - `S` all-or-nothing;
  - `R`/`U` with several pipes.
- The I/O room rules from §7.
- Split, collisions, `@4H` (A = 4, empty output, halts), and the output flush after everyone halts.
- The harness:
  - a fresh machine for each case;
  - state carried between rounds;
  - the next round withheld;
  - pass without halting;
  - wrong output, load error, runtime error and tick cap are told apart, with their exit codes.
