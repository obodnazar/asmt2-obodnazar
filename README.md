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

**Plugin:** `littleman-loop`, version `0.1.1`. The exact revision used in each agent run is recorded at the top of that run's `TRACE.md`. That record holds the version, a content digest of the plugin files, and the repository commit.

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

_Filled in after Step 2. The runner is built by the agent through the plugin; the planned interface is in [runner-contract.md](plugins/littleman-loop/skills/workflow/reference/runner-contract.md)._

## Run the public cases

_Filled in after Step 2: the command that runs all four boards on the public file, and a link to `littleman/reports/public-report.md`._

## Review the agent runs

_Filled in after each run. For every task this section links `littleman/runs/<task>/TRACE.md` and points to:_
- _one check the agent chose;_
- _the result it observed;_
- _the decision it made next;_
- _the record of human interventions._
