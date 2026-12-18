# Module 6 · Littleman

Individual assignment repository of Nazar Obod (`obodnazar`). It is submitted from [`obodnazar/asmt2-obodnazar`](https://github.com/obodnazar/asmt2-obodnazar), a private repository, because no `asmt2-obodnazar` repository existed in the `KSE-AI-Agentic-School` organization. The brief still names the organization path. It holds:
- the brief: [assignment brief](littleman/ai-coding-workflow-assignment.md), with [the HTML guide](littleman/littleman-assignment.html);
- the [public test cases](littleman/littleman-public-cases.json).

| Path | What it is |
|---|---|
| [`.claude-plugin/marketplace.json`](.claude-plugin/marketplace.json) | Marketplace `asmt2-obodnazar` |
| [`plugins/littleman-loop/`](plugins/littleman-loop/) | The workflow plugin: skills, verifier subagent, run-log hooks |
| `littleman/` | The target project: runner, visualizer, boards and agent runs, produced through the plugin |
| [`littleman/src/lm/`](littleman/src/lm/) | Runner and visualizer source ([`viewer.py`](littleman/src/lm/viewer.py)) |
| Boards | [`triangle.man`](littleman/boards/triangle.man) · [`reverse-a-list.man`](littleman/boards/reverse-a-list.man) · [`memory.man`](littleman/boards/memory.man) · [`matmul.man`](littleman/boards/matmul.man), the three graded boards each written by its generator in [`littleman/boards/gen/`](littleman/boards/gen/) |
| [`littleman/runs/`](littleman/runs/) | Saved agent runs: [runner](littleman/runs/runner/TRACE.md) · [triangle](littleman/runs/triangle/TRACE.md) · [reverse-a-list](littleman/runs/reverse-a-list/TRACE.md) · [memory](littleman/runs/memory/TRACE.md) · [matmul](littleman/runs/matmul/TRACE.md) |
| [`littleman/reports/public-report.md`](littleman/reports/public-report.md) | Full public test report: 28/28 cases pass |

## Install and invoke the plugin

**Plugin:** [`littleman-loop`](plugins/littleman-loop/), version `0.1.5` ([plugin.json](plugins/littleman-loop/.claude-plugin/plugin.json)). The exact revision used in each agent run is recorded at the top of that run's `TRACE.md`. That record holds the version, a content digest of the plugin files, and the repository commit.

You need Claude Code 2.1.x and Python 3.9+ on `PATH`; the hooks call `python3`.

From a fresh clone:

```bash
git clone https://github.com/obodnazar/asmt2-obodnazar.git asmt2-target
```

```bash
cd asmt2-target/littleman
```

```bash
claude plugin marketplace add ../ --scope local
```

```bash
claude plugin install littleman-loop@asmt2-obodnazar --scope local
```

`--scope local` keeps the install inside this checkout: Claude Code writes it to `.claude/settings.local.json` at the repository root (the git root), not inside `littleman/`. Write the repository root as `../`, because Claude Code rejects a bare `..` with "Invalid marketplace source format". The same works from inside Claude Code: `/plugin marketplace add ../`, then `/plugin install littleman-loop@asmt2-obodnazar`.

Start Claude Code in `littleman/` and invoke the workflow with one task:

```
/littleman-loop:workflow runner
/littleman-loop:workflow triangle
/littleman-loop:workflow reverse-a-list
/littleman-loop:workflow memory
/littleman-loop:workflow matmul
```

### What the workflow does

| Part | Role |
|---|---|
| [`workflow`](plugins/littleman-loop/skills/workflow/SKILL.md) | Inspect → plan → implement → check → decide. It states when to **retry** (a named cause in the agent's own work, at most 5 attempts per cause), when to **finish** (public + seeded held-out cases pass, the verifier finds no break, the largest input stays under half the tick cap) and when to **stop for a human** (a possible interpreter fault, a semantics change, edits to cases or the brief, network or new dependencies, retry limits). |
| [`spec-check`](plugins/littleman-loop/skills/spec-check/SKILL.md) | Probe boards stepped in the official contest editor and run locally. The record goes in `littleman/conformance/`. |
| [`board-design`](plugins/littleman-loop/skills/board-design/SKILL.md) | Techniques and pitfalls: loops, register pressure, pipes as queues, rounds, generated boards. |
| [`verify`](plugins/littleman-loop/skills/verify/SKILL.md) | The acceptance protocol and the edge cases for each task. |
| [`run-log`](plugins/littleman-loop/skills/run-log/SKILL.md) | How decisions, verification runs and human interventions are recorded. |
| [`board-verifier`](plugins/littleman-loop/agents/board-verifier.md) | Independent subagent that writes its own cases and tries to break a board. |
| [`hooks`](plugins/littleman-loop/hooks/hooks.json) + [`runlog.py`](plugins/littleman-loop/scripts/runlog.py) | Write every human message, command and its result, edit, subagent and wait to `littleman/runs/<task>/events.jsonl`, with a live `STATUS.md`. |

Run-log tests, from the repository root (from `littleman/`, use `../plugins/littleman-loop/tests`):

```bash
python3 -m unittest discover -s plugins/littleman-loop/tests
```

Invoking the workflow again for a task that already has a run, for example from a fresh clone, logs the new run in `littleman/runs/<task>-run2/` and leaves the accepted run untouched.

## Run and visualize a board

The runner is plain Python 3.11+ with no run-time dependencies: source in [`littleman/src/lm/`](littleman/src/lm/), tests in [`littleman/tests/`](littleman/tests/), full usage in [`littleman/RUNNER.md`](littleman/RUNNER.md). It was built through the plugin against [runner-contract.md](plugins/littleman-loop/skills/workflow/reference/runner-contract.md). Run every command from `littleman/`.

One-time setup. This needs the network once, to fetch `pytest`; after it, everything works offline:

```bash
uv sync
```

Run a board on new input. It prints the outputs, the tick of each output, the stop reason and the tick count:

```bash
uv run lm run boards/reverse-a-list.man --input "3 8 -2 4"
```

This prints `4 -2 8` at ticks 82, 158 and 224 and then exits with status 4. The board stays alive waiting for the next list, so the run ends when every man is blocked; the stop reason reads `tick-cap` with the detail `stalled`. This is expected for a streaming board. A case passes at its first complete correct output, so `lm case` exits 0 on the same board. To check fresh input against an expected output, put it in a case file and use `lm case`, as shown next.

Run one test case with all its rounds:

```bash
uv run lm case boards/reverse-a-list.man --task reverse-a-list --case "mixed sizes"
```

Write a step-through view, then open the HTML file from disk. It works offline: step with ← / →, jump to a tick, click a pipe to see the value in each of its cells:

```bash
uv run lm view boards/reverse-a-list.man --task reverse-a-list --case "mixed sizes" -o views/reverse.html
```

The brief's first board, already in the repository:

```bash
uv run lm view conformance/at4h.man --input "" -o views/at4h.html
```

Without `uv sync`, every command also runs as `PYTHONPATH=src python3 -m lm …`, and the tests as `python3 -m unittest discover -s tests`.

| Exit | Stop reason |
|---|---|
| 0 | pass, or a free run where every man stopped |
| 1 | `wrong-output`, `ended-before-output` |
| 2 | `load-error:<what>@row,col` |
| 3 | `runtime-error:<wall\|bad-op\|no-pipe\|too-many-men>@row,col` |
| 4 | `tick-cap` (default 5,000,000; `--max-ticks N`) |
| 5 | `unsupported:display` |

The interpreter was compared with the official contest editor on 11 probe boards: 10 on 15 December, and `consecutive-send`, added after the Codex review, on 17 December. All of them match on output values, output ticks, end tick and how the run ended: [`littleman/conformance/README.md`](littleman/conformance/README.md).

## Run the public cases

Run all four boards (`littleman/boards/<task>.man`) on [the public cases](littleman/littleman-public-cases.json). This writes [`littleman/reports/public-report.md`](littleman/reports/public-report.md), and the exit status is 0 only if every case passes:

```bash
uv run lm report
```

One task at a time, with seeded held-out cases:

```bash
uv run lm cases boards/memory.man --task memory
```

```bash
uv run lm gen --task memory --seed 7 --count 40 -o cases/generated/memory-s7.json
```

```bash
uv run lm cases boards/memory.man --task memory --cases cases/generated/memory-s7.json
```

## Review the agent runs

_Filled in after each run. For every task this section links `littleman/runs/<task>/TRACE.md` and points to:_
- _one check the agent chose;_
- _the result it observed;_
- _the decision it made next;_
- _the record of human interventions._

### Runner · [TRACE.md](littleman/runs/runner/TRACE.md) · accepted

- **Check the agent chose:** 10 tiny probe boards, one per rule that `language.md` leaves open, plus movement, arithmetic and pipe timing. The agent ran them locally first (`V4`).
- **Result it observed:** the editor column was empty, so the interpreter was unverified. The agent stopped for a human (`D2`). Once the human approved, it stepped the probes in the official editor. Every output, output tick and end state matched the local runner (`E213`, `E222`).
- **Decision it made next:** accept the runner (`D3`), citing the tests (`V5`), the batch run on the public file (`V2`), the `@4H` view (`V3`) and the unchanged probe results (`V6`).
- **Human interventions:** the reply "You step them", which let the agent use the browser for the editor comparison, and approval to edit this README. The first is listed under "Human interventions" in the trace (`E152`, `E155`). The README approval came after the run finished, so it is logged in `littleman/runs/_unassigned/events.jsonl` (`E22`). There were no manual edits. `E213` and `E222` appear in the trace as "HUMAN observation", but the agent stepped the editor itself; plugin 0.1.2 records that case as an agent observation (`runlog.py observe`) for later tasks.

### Replaying a saved verification command

Plugin versions up to 0.1.4 saved each verification command with its arguments joined by spaces, so quotes were lost. Arguments after `--input`, `--case` and `bash -c` are the ones that were quoted. Version 0.1.5 saves the exact argument list (`argv`) and a correctly quoted command. For example, Reverse `V5`, the three-list run cited below, replays from `littleman/` as:

```bash
PYTHONPATH=src python3 -m lm run boards/reverse-a-list.man --input "16 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 1 -1000000 16 -1 -2 -3 -4 -5 -6 -7 -8 -9 -10 -11 -12 -13 -14 -15 1000000"
```

Matrix Multiply `V1` replays with `--case "2x2 warm up"`.

### Triangle (practice) · [TRACE.md](littleman/runs/triangle/TRACE.md) · accepted

A rehearsal of the board workflow on the ungraded task. The board computes n(n+1)/2 in 13 ticks for any n. It passed public 6/6 and held-out 40/40, and the board-verifier found no break. There were zero human interventions after the launch.

### Reverse a List · [TRACE.md](littleman/runs/reverse-a-list/TRACE.md) · accepted

- **Check the agent chose:** apart from public (`V2`) and held-out seed 202 (`V3`, 40 cases including n = 1, n = 16, ±10⁶ and repeated rounds), it fed all three rounds of a case at once (`V5`). If the board read one value too many or left anything in its storage ring, the outputs of the rounds would run together.
- **Result it observed:** the output was exactly the three reversals in sequence. Each round consumes n + 1 values and the ring is empty between rounds. The largest input takes 7,250 ticks, 0.14% of the cap (`V4`). The board-verifier wrote 10 cases of its own and found no break (`V6`–`V9`). It flagged that the ring's margin depends on how a full pipe shifts (language.md OPEN 1).
- **Decision it made next:** accept (`D2`). The agent answered the verifier's caveat with the `pipe-burst` probe, which matched the contest editor in the runner task. That probe does not in fact separate the two shift rules (Codex review, finding 2). The `consecutive-send` probe does, and the editor confirmed the rule the board relies on in the runner's second run (`runner-run2` `E168`). It recorded that the ring still works at n = 25, 9 values beyond the limit (`V11`).
- **Human interventions:** none after the launch command.

### Memory · [TRACE.md](littleman/runs/memory/TRACE.md) · accepted

- **Check the agent chose:** a worst case of 500 reads, which is 1,000 tokens, timed against the cap (`V4`). It also ran multi-round cases where input is withheld, to prove the 100 cells keep their values across rounds (`V5`).
- **Result it observed:** the worst case takes 464,750 ticks, 9.29% of the cap, and state survives between rounds. Public 7/7 (`V2`), held-out seed 303 40/40 (`V3`). The board-verifier found no break on 10 cases of its own (`V6`–`V15`). The nearest-pipe distance margins it measured, at least 7, cover the at least 5 that the generator asserts.
- **Decision it made next:** accept (`D2`). It rejected two alternatives in writing: shortening the loops for speed, since 9% of the cap is enough, and stopping to probe nearest-pipe distance in the editor, since margins of at least 5 mean a probe would not change the board.
- **Human interventions:** none after the launch command.

### Matrix Multiply · [TRACE.md](littleman/runs/matmul/TRACE.md) · accepted

- **Check the agent chose:** the largest product, 16×16×16, timed separately with B all positive and all negative (`V18`). It also ran held-out seed 404 (`V3`, 40 cases: 2×2×2, all 99, all −99, mixed signs, zero rows, identity). The board-verifier ran 84 cases of its own, including sums equal to the board's marker constants −1000 and −2000 (`V5`–`V17`).
- **Result it observed:** the worst case takes 517,035 ticks, 10.34% of the cap. Public 7/7 (`V2`), held-out 40/40, and no break from the verifier. The agent also found a fault in its own evidence. The tick-budget run and a background held-out run overlapped and were both recorded as `V3`, so the tick-budget output had no file of its own.
- **Decision it made next:** it did not edit the plugin, because that needs a human. It kept `V3` as the held-out run and re-ran the tick budget alone as `V18` (`D2`). It then accepted with zero retries (`D3`). Plugin 0.1.4 fixes the clash: `runlog.py verify` now reserves each `V` id when the run starts.
- **Erratum in the trace:** `D3` cites `V3`, and the renderer resolves it to the first record with that id, the tick-budget run (`E71`). The held-out evidence is `E87`, whose output is `verify/V3.txt`. The budget evidence is `E134`, with output `verify/V18.txt`. Since 0.1.5 the trace marks an id shared by several records as ambiguous and lists them all. The verdict line, written by the agent, says "zero human interventions", but `E28` below is one message.
- **Human interventions:** one message, «продовжуй» ("continue"), sent on 17 Dec to resume the session after it paused overnight (`E28`). It carried no hint or edit.
