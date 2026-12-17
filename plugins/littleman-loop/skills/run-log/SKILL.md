---
name: run-log
description: How the littleman-loop run log works - what the hooks record by themselves, and the commands the agent uses to record its task, phase, decisions with evidence, verification runs, waits and human interventions. Use whenever you need to log, cite evidence, or produce the reviewer trace.
---

# littleman-loop · run-log

The tool is `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/runlog.py"`, written `RUNLOG` below. Run it from `littleman/`. Everything goes under `littleman/runs/`.

## Recorded by itself, through hooks

You do not need to log any of this by hand:

- the session start, with the plugin's name, version and content digest and the repository commit;
- every human message;
- every command, when it starts and when it ends, with its exit code and the tail of its output;
- every file you write or edit, with the sha256 for `.man` boards;
- every subagent launch and its result;
- permission prompts, and the end of each turn. "Waiting for a human" shows up in `STATUS.md`.

Hooks write to the task named in `runs/CURRENT`. Before `start`, they write to `runs/_unassigned/`.

## Recorded by you, because hooks cannot see it

| When | Command |
|---|---|
| A task begins | `RUNLOG start <task> --brief <path> --goal "<done means…>"`  If the task already has a recorded run, this one goes to `runs/<task>-run2/` (then `-run3`…); use that folder for its status and trace. |
| You enter a phase | `RUNLOG phase <inspect\|plan\|implement\|check\|decide> --note "…"` |
| You choose something that matters (a design, a retry, an escalation, acceptance) | `RUNLOG decision --choice "…" --because "<what you observed>" --evidence E12,V3 --alternatives "…"` |
| Any acceptance check | `RUNLOG verify --board <path> --label "…" -- <command>`. It keeps the full output and a copy of the exact board, and passes the exit status through. |
| You are blocked on something | `RUNLOG wait "<what you are waiting for>"` |
| You saw something outside the repository yourself, for example in the contest editor through a browser | `RUNLOG observe --source "<where>" --text "…"`. This is your observation, not a human intervention. |
| A human acted outside the chat (an edit, or an observation they made in the contest editor) | `RUNLOG human --kind edit\|observation\|hint\|approval\|instruction --text "…"` |
| The task ends | `RUNLOG finish --verdict accepted\|escalated\|abandoned --summary "…"`. This writes `TRACE.md`. |
| Rebuild the reviewer view at any time | `RUNLOG summary [task]` |

## Rules

- **Cite evidence by id.** `E…` is an event, `V…` a verification run, `D…` an earlier decision. Find ids in `runs/<task>/STATUS.md`, or with `grep` in `events.jsonl`. A decision with no evidence id is allowed only for the first design choice.
- **Keep "because" factual.** Write what you saw, for example "case 'mixed sizes' round 2 expected 9 0, got 0 9 at tick 412". Do not write a judgment like "it seemed wrong".
- **Do not edit or delete anything under `runs/`** apart from `NOTES.md`. The log is append-only evidence.
- **Human interventions.** Each human message is logged automatically. If a human edits a file themselves, record it with `human --kind edit` the moment you learn about it. When there were none, `TRACE.md` says "Zero" by itself.
- **Commit `runs/<task>/`** together with the accepted board.
