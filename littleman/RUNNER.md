# Littleman runner · usage

Python 3.11+, standard library only at run time. Source in [`src/lm/`](src/lm/), tests in
[`tests/`](tests/), interpreter checks in [`conformance/`](conformance/README.md).

| Module | Role |
|---|---|
| [`parser.py`](src/lm/parser.py) | board text → rooms, men, pipes, literals; `load-error:<what>@row,col` |
| [`machine.py`](src/lm/machine.py) | `Machine(board)`, `feed()`, `step()` (pipes shift → I/O → execute → move), `output`, `tick`, `state()` |
| [`harness.py`](src/lm/harness.py) | cases and rounds: fresh machine per case, value-by-value comparison, next round released after the current round's last expected value |
| [`reference.py`](src/lm/reference.py) | plain-Python solutions and the seeded case generator |
| [`trace.py`](src/lm/trace.py), [`viewer.py`](src/lm/viewer.py) | record `Machine.state()` per tick; write a self-contained HTML player |
| [`cli.py`](src/lm/cli.py) | the `lm` command |

## Setup

```bash
uv sync
```

`uv sync` fetches `pytest` (the only dev dependency) once; after that everything works offline.
Without it, every command below also runs as `PYTHONPATH=src python3 -m lm …` and the tests as
`python3 -m unittest discover -s tests`.

## Commands

Run from `littleman/`. Positions in messages are 1-based `row,col` of the board file.

| Command | What it does |
|---|---|
| `uv run lm run BOARD --input "3 8 -2 4"` | free run: outputs, the tick of each output, stop reason, tick count |
| `uv run lm case BOARD --task KEY --case NAME [--cases FILE]` | one case with all its rounds |
| `uv run lm cases BOARD --task KEY [--cases FILE] [--report FILE]` | every case of a task (default file: `littleman-public-cases.json`) |
| `uv run lm report [--boards-dir boards]` | all four boards (`boards/<task>.man`) on the public file → `reports/public-report.md` |
| `uv run lm gen --task KEY --seed S --count N -o FILE` | seeded held-out cases with the edge cases always included |
| `uv run lm view BOARD (--input "…" \| --task KEY --case NAME) -o view.html` | self-contained HTML trace: open it from disk, step with ← / →, jump to a tick, click a pipe |
| `uv run pytest` | the runner test suite |

`--max-ticks N` overrides the 5,000,000 tick cap. `lm view` records at most `--max-frames`
(default 20,000) frames.

### Exit statuses

| Exit | Stop reason |
|---|---|
| 0 | pass, or a free run that ended with every man stopped |
| 1 | `wrong-output`, `ended-before-output` |
| 2 | `load-error:<what>@row,col` |
| 3 | `runtime-error:<wall\|bad-op\|no-pipe\|too-many-men>@row,col` |
| 4 | `tick-cap` |
| 5 | `unsupported:display` |

A run where every live man is blocked and no pipe or I/O can move can never change again; it is
reported as `tick-cap` at once ("stalled") instead of spending 5,000,000 ticks.

A failure report gives the case, the round, that round's expected and actual streams, the index of
the first mismatch, the tick and the stop reason; runtime errors add the man, his cell and glyph.

## Supported

`@`, `0`–`9`, `` `literals` `` (rows and columns, reversed when walked west/north), `M W + - * / %
N & | ~ { }`, `> < ^ v V X . space H`, `b m d a x ]`, `q s S r R U`, `Y`, pipes with bends, the
input and output rooms, signed 64-bit wraparound. The LM-75 display (`+ : =` room) is parsed so
boards load, and running one reports `unsupported:display` (exit 5). Any other glyph a man steps
on is `runtime-error:bad-op`.

## Quick check

```bash
uv run lm view conformance/at4h.man --input "" -o views/at4h.html
```

Step it: tick 1 the man is on `4`, tick 2 A = 4, tick 3 he halts on `H`; output stays empty.
