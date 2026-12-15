# Module 6 · Littleman

Individual assignment repository of Nazar Obod (`obodnazar`). It holds:
- the brief: [assignment brief](littleman/ai-coding-workflow-assignment.md), with [the HTML guide](littleman/littleman-assignment.html);
- the [public test cases](littleman/littleman-public-cases.json).

| Path | What it is |
|---|---|
| [`.claude-plugin/marketplace.json`](.claude-plugin/marketplace.json) | Marketplace `asmt2-obodnazar` |
| [`plugins/littleman-loop/`](plugins/littleman-loop/) | The workflow plugin: skills, verifier subagent, run-log hooks |
| `littleman/` | The target project: runner, visualizer, boards and agent runs, produced through the plugin |

## Install and invoke the plugin

**Plugin:** `littleman-loop`, version `0.1.3`. The exact revision used in each agent run is recorded at the top of that run's `TRACE.md`. That record holds the version, a content digest of the plugin files, and the repository commit.

You need Claude Code 2.1.x and Python 3.9+ on `PATH`; the hooks call `python3`.

From a fresh clone:

```bash
git clone https://github.com/KSE-AI-Agentic-School/asmt2-obodnazar.git asmt2-target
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

`--scope local` keeps the install inside this checkout: it is written to `littleman/.claude/settings.local.json`. Write the repository root as `../`, because Claude Code rejects a bare `..` with "Invalid marketplace source format". The same works from inside Claude Code: `/plugin marketplace add ../`, then `/plugin install littleman-loop@asmt2-obodnazar`.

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

Run-log tests:

```bash
python3 -m unittest discover -s plugins/littleman-loop/tests
```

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

The interpreter was compared with the official contest editor on 10 probe boards. All of them match exactly: [`littleman/conformance/README.md`](littleman/conformance/README.md).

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
