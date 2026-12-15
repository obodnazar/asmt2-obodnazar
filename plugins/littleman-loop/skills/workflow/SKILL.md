---
name: workflow
description: Entry point of the littleman-loop workflow. Use it to build the Littleman runner and visualizer, or to design, verify and accept one Littleman board (triangle, reverse-a-list, memory, matmul). It runs inspect → plan → implement → check → decide with a run log a reviewer can follow, and it says when to retry, when to finish and when to stop for a human. Invoke as /littleman-loop:workflow <runner|triangle|reverse-a-list|memory|matmul>.
---

# littleman-loop · workflow

You are taking one task from brief to an accepted, verified result. A reviewer will later read your run log to see what you did, what you observed, and why you decided what you decided. Work so that the log tells that story without you having to explain it afterwards.

**Task for this run:** `$ARGUMENTS`. If it is empty, ask which task to run and stop.

## 0. Where things are

- Work from the `littleman/` directory of the repository. Every command below assumes that directory is the working directory.
- The run-log tool is `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/runlog.py"`. Below it is written `RUNLOG`. If `${CLAUDE_PLUGIN_ROOT}` was not filled in, find `scripts/runlog.py` inside the installed `littleman-loop` plugin with Glob.
- The language spec, written from the contest's own reference, is `${CLAUDE_PLUGIN_ROOT}/skills/spec-check/reference/language.md`. Read it before you touch the interpreter or a board.
- The other skills of this plugin are steps of this workflow. Load each one when you reach its step:
  - `littleman-loop:spec-check`: interpreter conformance;
  - `littleman-loop:board-design`: how to build boards;
  - `littleman-loop:verify`: the acceptance protocol;
  - `littleman-loop:run-log`: logging rules.
- The independent checker is the `board-verifier` subagent of this plugin.

## 1. Inspect

1. Start the log:
   ```
   RUNLOG start <task> --brief <brief path> --goal "<one line: what done means>"
   ```
   - For `runner`, the brief is `ai-coding-workflow-assignment.md` (Step 2).
   - For a board, the brief is the same file's section for that task. If there is a `briefs/<task>.md`, use that.
2. Run `RUNLOG phase inspect`.
3. Read the brief, `language.md`, and what already exists in `littleman/`. For a board task, that means the runner, its tests, the conformance record, and boards for earlier tasks.
4. Write down in your own words:
   - the input and output format;
   - the input bounds;
   - how rounds work for this task;
   - what will count as success.

   Put this in `runs/<task>/NOTES.md`.
5. **Check the preconditions:**

| Task | Needs |
|---|---|
| `runner` | Nothing beyond the brief and the spec. |
| Any board | The runner exists, its tests pass, and `conformance/README.md` records **at least one comparison with the contest editor for movement or arithmetic and one for a pipe**. If that is missing, stop. Run `RUNLOG wait "<what is missing>"` and tell the human. A board checked against an unverified interpreter can pass locally and fail the reference. |
| A board other than `triangle` | `triangle` has been accepted, so the workflow has been rehearsed. |

## 2. Plan

1. Run `RUNLOG phase plan`.
2. Write the plan in `NOTES.md`.
   - **runner:** the modules, the CLI that follows `reference/runner-contract.md` in this skill's folder, the test list, and the trace format the visualizer reads.
   - **board:** the layout (rooms, pipes, which man does what), where every value lives at each moment, how a new round is picked up, and a tick estimate for the largest allowed input. Load `littleman-loop:board-design` first.
3. Record the main design choice:
   ```
   RUNLOG decision --choice "..." --because "..." --alternatives "..."
   ```
   Cite evidence ids when there are any.

## 3. Implement

1. Run `RUNLOG phase implement`.
2. Make the change in small steps, and run the cheapest relevant check after each step.
   - **runner:** unit tests.
   - **board:** a single simple case through the runner.
3. Hooks already log your commands and edits. Do not repeat that in prose.
4. Generate boards with a script (see board-design) when they are larger than a few rows. Commit the generator next to the board.

## 4. Check

1. Run `RUNLOG phase check` and load `littleman-loop:verify`.
2. Run every acceptance check through `RUNLOG verify` so that each result is tied to the exact board revision.
3. Then hand the board to the `board-verifier` subagent. Give it:
   - the task key;
   - the board path;
   - the runner commands.

   Do **not** give it your notes, your reasoning or your run log. Its value is that it does not share your assumptions.

## 5. Decide

Run `RUNLOG phase decide`. Then take exactly one of these paths and record it with `RUNLOG decision`, citing the `E…`/`V…` ids that justify it.

**Retry** when a check fails and you can name a cause inside your own work: the board, or for the runner task, the runner.
- Fix it and go back to Check.
- Count attempts per cause. **After 5 failed attempts on the same cause, or 3 abandoned designs for the same task, stop and escalate.**

**Finish** only when all of these hold:
- every public case passes;
- every generated held-out case passes;
- the verifier reports no break;
- the largest allowed input stays under half the tick cap.

For the runner, finishing means:
- its tests pass;
- the batch command runs the public file;
- `@4H` steps correctly in the visualizer;
- the conformance record exists.

Then do the final steps:
1. Commit locally, with the accepted `V…` id in the commit message.
2. Run `RUNLOG finish --verdict accepted --summary "..."`.
3. Tell the human what was accepted and point to `runs/<task>/TRACE.md`.
4. Never push. The human pushes.

**Stop for a human** (`RUNLOG wait "..."`, then explain and end your turn) when any of these is true:
- a failure might come from the interpreter rather than the board: the runner disagrees with `language.md`, or a probe board behaves in a way the spec does not settle. A human must step that probe in the contest editor;
- you want to change interpreter semantics after the conformance record was written;
- you want to change expected outputs, public cases or the brief. **Never do this yourself;**
- the work needs the network, a new dependency, or anything outside `littleman/`;
- the retry limits above are reached;
- the human's instructions conflict with the brief.

If the human then replies, their message is logged automatically. If they tell you something outside the chat, for example a manual edit, record it with `RUNLOG human --kind <hint|approval|edit|instruction|observation> --text "..."`.

## Rules that hold throughout

- Evidence before claims. Never write "passes" without a `V…` run that shows it.
- One task per run. Do not start the next task in the same run.
- Keep the board general. Never special-case public inputs. The grader runs 8 private cases per board that you will never see.
- Keep `NOTES.md` short and current: what you believe, what you are trying next, and why.
