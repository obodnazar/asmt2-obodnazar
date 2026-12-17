#!/usr/bin/env python3
"""Run log for the littleman-loop workflow.

One file, standard library only. Two ways in:

* Claude Code hooks call `runlog.py hook` with the event JSON on stdin. Those
  records are written whatever the agent does, so the progress record does not
  depend on the agent remembering to log.
* The agent calls the other sub-commands to record what hooks cannot see:
  the task it is on, its phase, a decision and the evidence behind it, a
  verification run tied to an exact board revision, and human interventions.

Everything goes under <littleman>/runs/, where <littleman> is the directory
that holds littleman-public-cases.json. Outside such a project the hook does
nothing, so the plugin is harmless in other repositories.

    runs/CURRENT                 slug of the task in progress
    runs/<task>/events.jsonl     every event, one JSON object per line
    runs/<task>/STATUS.md        live view: phase, last action, waiting for
    runs/<task>/TRACE.md         reviewer view, rebuilt by `summary`/`finish`
    runs/<task>/verify/V<n>.txt  full output of each verification run
    runs/<task>/boards/<sha>.man the exact board each verification ran on
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import shlex
import os
import re
import subprocess
import sys
from pathlib import Path

try:  # POSIX only; on Windows we log without a lock.
    import fcntl
except ImportError:  # pragma: no cover
    fcntl = None

MARKER = "littleman-public-cases.json"
UNASSIGNED = "_unassigned"
TAIL = 1500
PLUGIN_ROOT = Path(os.environ.get("CLAUDE_PLUGIN_ROOT") or Path(__file__).resolve().parents[1])
PHASES = ("inspect", "plan", "implement", "check", "decide")


# ---------------------------------------------------------------- locations

def find_project(start: Path | None = None) -> Path | None:
    """Return the littleman/ directory for `start` (or the cwd), or None."""
    here = (start or Path.cwd()).resolve()
    for folder in (here, *here.parents):
        if (folder / MARKER).is_file():
            return folder
        if (folder / "littleman" / MARKER).is_file():
            return folder / "littleman"
    return None


def runs_dir(project: Path) -> Path:
    path = project / "runs"
    path.mkdir(exist_ok=True)
    return path


def current_task(project: Path) -> str:
    marker = runs_dir(project) / "CURRENT"
    if marker.is_file():
        slug = marker.read_text(encoding="utf-8").strip()
        if slug:
            return slug
    return UNASSIGNED


def task_dir(project: Path, task: str) -> Path:
    path = runs_dir(project) / task
    path.mkdir(exist_ok=True)
    return path


# ---------------------------------------------------------------- revisions

def _git(args: list[str], cwd: Path) -> str | None:
    try:
        out = subprocess.run(["git", *args], cwd=cwd, capture_output=True,
                             text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout.strip() if out.returncode == 0 else None


def plugin_revision() -> dict:
    """Name, version and a content digest of the plugin that is running."""
    info: dict = {"root": str(PLUGIN_ROOT)}
    manifest = PLUGIN_ROOT / ".claude-plugin" / "plugin.json"
    try:
        data = json.loads(manifest.read_text(encoding="utf-8"))
        info["name"] = data.get("name")
        info["version"] = data.get("version")
    except (OSError, ValueError):
        pass
    digest = hashlib.sha256()
    for path in sorted(PLUGIN_ROOT.rglob("*")):
        rel = path.relative_to(PLUGIN_ROOT).as_posix()
        if not path.is_file() or "__pycache__" in rel or rel.startswith("tests/"):
            continue
        digest.update(rel.encode())
        digest.update(path.read_bytes())
    info["digest"] = digest.hexdigest()[:12]
    commit = _git(["rev-parse", "HEAD"], PLUGIN_ROOT)
    if commit:
        info["git"] = commit
    return info


def repo_revision(project: Path) -> dict:
    commit = _git(["rev-parse", "HEAD"], project)
    if not commit:
        return {}
    dirty = _git(["status", "--porcelain"], project)
    return {"commit": commit, "dirty": bool(dirty)}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# ---------------------------------------------------------------- writing

def now() -> str:
    return dt.datetime.now(dt.timezone.utc).astimezone().isoformat(timespec="seconds")


def head(text, limit: int) -> str:
    text = "" if text is None else " ".join(str(text).split())
    return text if len(text) <= limit else text[:limit] + "…"


def tail(text, limit: int = TAIL) -> str:
    text = "" if text is None else str(text)
    return text if len(text) <= limit else "…" + text[-limit:]


def append_event(project: Path, task: str, kind: str, **fields) -> dict:
    """Append one event and refresh STATUS.md. Returns the event with its id."""
    folder = task_dir(project, task)
    log = folder / "events.jsonl"
    lock_path = folder / ".lock"
    with open(lock_path, "a+") as lock:
        if fcntl:
            fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            count = 0
            if log.exists():
                with open(log, encoding="utf-8") as handle:
                    count = sum(1 for _ in handle)
            event = {"id": f"E{count + 1}", "ts": now(), "task": task, "kind": kind}
            event.update({k: v for k, v in fields.items() if v is not None})
            with open(log, "a", encoding="utf-8") as handle:
                handle.write(json.dumps(event, ensure_ascii=False) + "\n")
            write_status(project, task)
        finally:
            if fcntl:
                fcntl.flock(lock, fcntl.LOCK_UN)
    return event


def read_events(project: Path, task: str) -> list[dict]:
    log = runs_dir(project) / task / "events.jsonl"
    if not log.exists():
        return []
    events = []
    for line in log.read_text(encoding="utf-8").splitlines():
        try:
            events.append(json.loads(line))
        except ValueError:
            continue
    return events


LAUNCH_MARK = "Background (from the session that started this one)"


def classify_prompt(text) -> tuple[str, str]:
    """Tell a person's message from other text that arrives as a 'user' turn.

    Claude Code delivers three things through UserPromptSubmit: what a person
    typed, the brief a launching session hands to a session it starts, and
    reports from subagents or the app (wrapped in tags). Returns (who, text)
    with system reminders removed; who is human, launch, subagent or harness.
    """
    raw = "" if text is None else str(text)
    clean = re.sub(r"<system-reminder>.*?</system-reminder>", "", raw, flags=re.S).strip()
    if clean.startswith("<agent-message"):
        return "subagent", clean
    if re.match(r"<(task-notification|side-sessions-event|ci-monitor-event|desktop-app-activity)", clean):
        return "harness", clean
    if LAUNCH_MARK in clean:
        before, _, after = clean.partition(LAUNCH_MARK)
        command = next((line.strip() for line in (before + "\n" + after).splitlines()
                        if line.strip().startswith("/")), "")
        return "launch", command or head(after, 300)
    return "human", clean


def is_human(event: dict) -> bool:
    if event["kind"] == "human":
        return True
    return event["kind"] == "human_prompt" and classify_prompt(event.get("text"))[0] == "human"


def describe(event: dict) -> str:
    """One short line for STATUS.md and TRACE.md."""
    kind = event["kind"]
    if kind == "tool_start":
        return f"running `{head(event.get('command') or event.get('tool'), 140)}`"
    if kind == "tool":
        tool = event.get("tool")
        if tool == "Bash":
            code = event.get("exit_code")
            mark = "" if code is None else f" → exit {code}"
            if event.get("failed") and code is None:
                mark = f" → FAILED: {tail(event.get('error'), 100)}"
            return f"ran `{head(event.get('command'), 140)}`{mark}"
        if event.get("path"):
            return f"{tool} {event['path']}"
        return f"{tool} {tail(event.get('detail'), 120)}"
    if kind == "human_prompt":
        who, text = classify_prompt(event.get("text"))
        if who == "launch":
            return f"LAUNCH BRIEF from the session that started this run, at the human's request: {head(text, 160)}"
        if who == "subagent":
            return f"SUBAGENT REPORT (not a human): {head(re.sub(r'<[^>]+>', ' ', text), 160)}"
        if who == "harness":
            return f"APP MESSAGE (not a human): {head(text, 120)}"
        return f"HUMAN: {head(text, 160)}"
    if kind == "human":
        return f"HUMAN {event.get('human_kind')}: {tail(event.get('text'), 160)}"
    if kind == "observation":
        return f"OBSERVED by the agent via {event.get('source')}: {tail(event.get('text'), 160)}"
    if kind == "decision":
        return f"{event.get('decision_id')}: {event.get('choice')} (because: {tail(event.get('because'), 120)})"
    if kind == "verify":
        return (f"{event.get('verify_id')} {event.get('label')}: exit {event.get('exit_code')} "
                f"on board {event.get('board_sha', '')[:12]}")
    if kind == "phase":
        return f"phase → {event.get('phase')} {event.get('note') or ''}".strip()
    if kind == "wait":
        return f"waiting for {event.get('waiting_for')}"
    if kind in ("task_start", "finish"):
        return f"{kind}: {event.get('summary') or event.get('goal') or ''}".strip()
    return f"{kind} {tail(event.get('detail') or event.get('message') or '', 120)}".strip()


def write_status(project: Path, task: str) -> None:
    events = read_events(project, task)
    if not events:
        return
    phase = next((e["phase"] for e in reversed(events) if e["kind"] == "phase"), "—")
    last = events[-1]
    waiting = "—"
    if last["kind"] == "tool_start":
        waiting = f"the command to finish: `{head(last.get('command') or last.get('tool'), 140)}`"
    elif last["kind"] == "wait":
        waiting = last.get("waiting_for", "—")
    elif last["kind"] == "notification":
        waiting = f"a human ({tail(last.get('message'), 120)})"
    elif last["kind"] == "turn_end":
        waiting = "a human: the agent ended its turn"
    counts = {k: sum(1 for e in events if e["kind"] == k) for k in ("decision", "verify", "human")}
    counts["human_prompt"] = sum(1 for e in events if e["kind"] == "human_prompt" and is_human(e))
    lines = [
        f"# Live status · {task}",
        "",
        f"- Updated: {last['ts']}",
        f"- Phase: **{phase}**",
        f"- Last action: {describe(last)}",
        f"- Waiting for: {waiting}",
        f"- Decisions: {counts['decision']} · verification runs: {counts['verify']} · "
        f"human messages: {counts['human_prompt']} · other human interventions: {counts['human']}",
        "",
        "## Last 15 events",
        "",
    ]
    shown = [e for e in events if e["kind"] != "tool_start"]
    if last["kind"] == "tool_start":
        shown.append(last)
    for event in shown[-15:]:
        lines.append(f"- `{event['id']}` {event['ts'][11:19]} {describe(event)}")
    (runs_dir(project) / task / "STATUS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_trace(project: Path, task: str) -> Path:
    """Reviewer view: decisions with evidence, verification runs, humans, timeline."""
    events = read_events(project, task)
    by_id = {e["id"]: e for e in events}
    out = [f"# Trace · {task}", ""]
    start = next((e for e in events if e["kind"] == "task_start"), None)
    if start:
        plugin = start.get("plugin", {})
        repo = start.get("repo", {})
        out += [
            f"- Brief: `{start.get('brief')}` (sha256 {str(start.get('brief_sha', ''))[:12]})",
            f"- Plugin: {plugin.get('name')} {plugin.get('version')} · digest {plugin.get('digest')}"
            + (f" · git {plugin['git'][:12]}" if plugin.get("git") else ""),
            f"- Repository at start: {repo.get('commit', '?')[:12]}{' (dirty)' if repo.get('dirty') else ''}",
            f"- Started: {start['ts']}",
            "",
        ]
    finish = next((e for e in reversed(events) if e["kind"] == "finish"), None)
    if finish:
        out += [f"**Verdict: {finish.get('verdict')}** — {finish.get('summary', '')}", ""]

    out += ["## Decisions and the evidence behind them", ""]
    decisions = [e for e in events if e["kind"] == "decision"]
    if not decisions:
        out.append("_None recorded._")
    for d in decisions:
        out.append(f"### {d['decision_id']} · {d.get('choice')}  (`{d['id']}`)")
        out.append(f"- Because: {d.get('because')}")
        for ref in d.get("evidence", []):
            targets = [by_id[ref]] if ref in by_id else [
                e for e in events if ref in (e.get("verify_id"), e.get("decision_id"))]
            if not targets:
                out.append(f"- Evidence `{ref}`: not found in this log")
            elif len(targets) == 1:
                out.append(f"- Evidence `{ref}`: {describe(targets[0])}")
            else:
                out.append(f"- Evidence `{ref}`: **ambiguous, {len(targets)} records share this id**; "
                           + "; ".join(f"`{t['id']}` {describe(t)}" for t in targets))
        if d.get("alternatives"):
            out.append(f"- Alternatives considered: {d['alternatives']}")
        out.append("")

    out += ["## Verification runs (board revision → reproducible command)", ""]
    runs = [e for e in events if e["kind"] == "verify"]
    if not runs:
        out.append("_None recorded._")
    else:
        out += ["| Run | Label | Board sha256 | Repo | Exit | Command | Output |",
                "|---|---|---|---|---|---|---|"]
        for r in runs:
            repo = r.get("repo", {})
            out.append(
                f"| {r['verify_id']} | {r.get('label')} | `{r.get('board_sha', '')[:12]}` "
                f"(`{r.get('board_copy')}`) | {repo.get('commit', '?')[:8]}{'*' if repo.get('dirty') else ''} "
                f"| {r.get('exit_code')} | `{r.get('command')}` | `{r.get('output')}` |")
    out.append("")

    out += ["## Human interventions", ""]
    launches = [e for e in events if e["kind"] == "human_prompt"
                and classify_prompt(e.get("text"))[0] == "launch"]
    for launch in launches:
        out.append(f"- Launch: `{launch['id']}` {launch['ts']} {describe(launch)}")
    humans = [e for e in events if is_human(e)]
    if not humans:
        out.append("**Zero** human messages, hints or edits after the launch.")
    for h in humans:
        out.append(f"- `{h['id']}` {h['ts']} {describe(h)}")
    out.append("")
    out.append("_Subagent reports and app messages also arrive as 'user' turns; they are listed in the timeline, not here._")
    out += ["", "## Timeline", "", "_Command starts are left out here; each finished command is listed with its result._", ""]
    for e in (e for e in events if e["kind"] != "tool_start"):
        out.append(f"- `{e['id']}` {e['ts'][11:19]} {describe(e)}")
    path = runs_dir(project) / task / "TRACE.md"
    path.write_text("\n".join(out) + "\n", encoding="utf-8")
    return path


# ---------------------------------------------------------------- hook

def handle_hook(payload: dict) -> None:
    project = find_project(Path(payload.get("cwd") or Path.cwd()))
    if project is None:
        return
    task = current_task(project)
    event = payload.get("hook_event_name", "")
    common = {"session": str(payload.get("session_id", ""))[:8] or None}
    if payload.get("agent_id") or payload.get("agent_type"):
        common["agent"] = payload.get("agent_type") or payload.get("agent_id")
    tool = payload.get("tool_name")
    tool_input = payload.get("tool_input") or {}
    if event == "SessionStart":
        append_event(project, task, "session_start", source=payload.get("source"),
                     plugin=plugin_revision(), repo=repo_revision(project), **common)
    elif event == "UserPromptSubmit":
        prompt = str(payload.get("prompt") or "")
        append_event(project, task, "human_prompt", text=prompt[:8000],
                     source=classify_prompt(prompt)[0], **common)
    elif event == "PreToolUse":
        if tool == "Bash":
            append_event(project, task, "tool_start", tool=tool,
                         command=head(tool_input.get("command"), 600), **common)
        elif tool in ("Agent", "Task"):
            append_event(project, task, "tool_start", tool=tool,
                         command=f"subagent {tool_input.get('subagent_type') or ''}: "
                                 f"{tail(tool_input.get('description'), 200)}", **common)
    elif event == "PostToolUse":
        append_event(project, task, "tool", **tool_fields(project, tool, tool_input,
                                                          payload.get("tool_response")), **common)
    elif event == "PostToolUseFailure":
        fields = tool_fields(project, tool, tool_input, None)
        error = str(payload.get("error") or "")
        fields.pop("stdout", None)
        fields["failed"] = True
        fields["error"] = tail(error)
        match = re.search(r"exit code:?\s*(-?\d+)", error, re.I)
        if match:
            fields["exit_code"] = int(match.group(1))
        if payload.get("is_interrupt"):
            fields["interrupted"] = True
        append_event(project, task, "tool", **fields, **common)
    elif event == "Notification":
        append_event(project, task, "notification", message=tail(payload.get("message"), 300), **common)
    elif event == "SubagentStop":
        append_event(project, task, "subagent_stop", **common)
    elif event == "Stop":
        append_event(project, task, "turn_end", **common)


def tool_fields(project: Path, tool, tool_input: dict, response) -> dict:
    fields: dict = {"tool": tool}
    if tool == "Bash":
        fields["command"] = head(tool_input.get("command"), 600)
        if isinstance(response, dict):
            for key in ("exit_code", "exitCode", "returncode", "code"):
                if isinstance(response.get(key), int):
                    fields["exit_code"] = response[key]
                    break
            fields["stdout"] = tail(response.get("stdout"))
            if response.get("stderr"):
                fields["stderr"] = tail(response.get("stderr"))
            if response.get("interrupted"):
                fields["interrupted"] = True
        else:
            fields["stdout"] = tail(response)
        if "exit_code" not in fields and response is not None:
            # Claude Code reports a non-zero exit as PostToolUseFailure, so a
            # PostToolUse for Bash means the command exited 0.
            fields["exit_code"] = 0
            fields["exit_code_inferred"] = True
    elif tool in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
        path = tool_input.get("file_path") or tool_input.get("notebook_path")
        fields["path"] = relative(project, path)
        if path and str(path).endswith(".man") and Path(path).is_file():
            fields["board_sha"] = sha256_file(Path(path))
    elif tool in ("Read", "Glob", "Grep"):
        fields["path"] = relative(project, tool_input.get("file_path") or tool_input.get("path"))
        if tool_input.get("pattern"):
            fields["detail"] = tail(tool_input.get("pattern"), 200)
    elif tool in ("Agent", "Task"):
        fields["detail"] = tail(tool_input.get("description"), 200)
        fields["result"] = tail(response, 2000)
    else:
        fields["detail"] = tail(json.dumps(tool_input, ensure_ascii=False), 300)
    return fields


def relative(project: Path, path) -> str | None:
    if not path:
        return None
    try:
        return Path(path).resolve().relative_to(project.parent.resolve()).as_posix()
    except ValueError:
        return str(path)


# ---------------------------------------------------------------- commands

def need_project() -> Path:
    project = find_project()
    if project is None:
        sys.exit(f"runlog: no {MARKER} in this directory or its parents; run from littleman/")
    return project


def cmd_start(args) -> None:
    project = need_project()
    slug = re.sub(r"[^a-z0-9-]+", "-", args.task.lower()).strip("-")
    brief = Path(args.brief)
    if not brief.is_file():
        sys.exit(f"runlog: brief {brief} not found")
    base = slug
    number = 1
    while any(e["kind"] == "task_start" for e in read_events(project, slug)):
        number += 1
        slug = f"{base}-run{number}"
    (runs_dir(project) / "CURRENT").write_text(slug + "\n", encoding="utf-8")
    imported = import_session_prelude(project, slug)
    event = append_event(project, slug, "task_start", brief=relative(project, brief),
                         brief_sha=sha256_file(brief), goal=args.goal,
                         plugin=plugin_revision(), repo=repo_revision(project))
    note = f", {imported} earlier events of this session copied in" if imported else ""
    if slug != base:
        print(f"runlog: {base} already has a recorded run; this one is logged separately in runs/{slug}/")
    print(f"runlog: task {slug} started ({event['id']}{note}); live status in runs/{slug}/STATUS.md")


def import_session_prelude(project: Path, task: str) -> int:
    """Copy this session's events logged before `start` (in _unassigned) into the task.

    The human message that invoked the workflow arrives before the agent can run
    `start`, so without this the task's own log would miss it.
    """
    events = read_events(project, UNASSIGNED)
    if not events:
        return 0
    starts = [i for i, e in enumerate(events) if e["kind"] == "session_start"]
    begin = starts[-1] if starts else 0
    session = events[begin].get("session") if starts else None
    mark = runs_dir(project) / UNASSIGNED / ".imported_upto"
    if mark.exists():
        done = mark.read_text(encoding="utf-8").strip()
        ids = [e["id"] for e in events]
        if done in ids:
            begin = max(begin, ids.index(done) + 1)
    copied = 0
    for event in events[begin:]:
        if session and event.get("session") not in (session, None):
            continue
        fields = {k: v for k, v in event.items() if k not in ("id", "ts", "task", "kind")}
        append_event(project, task, event["kind"], orig=f"{UNASSIGNED}/{event['id']}",
                     orig_ts=event["ts"], **fields)
        copied += 1
    if copied:
        mark.write_text(events[-1]["id"] + "\n", encoding="utf-8")
    return copied


def cmd_phase(args) -> None:
    project = need_project()
    event = append_event(project, current_task(project), "phase", phase=args.phase, note=args.note)
    print(f"runlog: {event['id']} phase {args.phase}")


def cmd_decision(args) -> None:
    project = need_project()
    task = current_task(project)
    number = sum(1 for e in read_events(project, task) if e["kind"] == "decision") + 1
    evidence = [ref.strip() for ref in (args.evidence or "").split(",") if ref.strip()]
    event = append_event(project, task, "decision", decision_id=f"D{number}", choice=args.choice,
                         because=args.because, evidence=evidence, alternatives=args.alternatives)
    print(f"runlog: {event['id']} recorded decision D{number}")


def cmd_verify(args) -> int:
    project = need_project()
    task = current_task(project)
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command:
        sys.exit("runlog: give the verification command after --")
    board = Path(args.board)
    if not board.is_file():
        sys.exit(f"runlog: board {board} not found")
    folder = task_dir(project, task)
    output_dir = folder / "verify"
    output_dir.mkdir(exist_ok=True)
    # Reserve the id now by creating its file exclusively: two checks that
    # overlap (one in the background, or a subagent's) must not share an id.
    number = sum(1 for e in read_events(project, task) if e["kind"] == "verify") + 1
    while True:
        try:
            os.close(os.open(output_dir / f"V{number}.txt", os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            break
        except FileExistsError:
            number += 1
    board_sha = sha256_file(board)
    copies = folder / "boards"
    copies.mkdir(exist_ok=True)
    copy = copies / f"{board_sha[:12]}.man"
    if not copy.exists():
        copy.write_bytes(board.read_bytes())
    proc = subprocess.run(command, capture_output=True, text=True)
    output = output_dir / f"V{number}.txt"
    shown = shlex.join(command)
    output.write_text(
        f"$ {shown}\n# board {relative(project, board)} sha256 {board_sha}\n# exit {proc.returncode}\n\n"
        f"{proc.stdout}\n{proc.stderr}", encoding="utf-8")
    append_event(project, task, "verify", verify_id=f"V{number}", label=args.label,
                 board=relative(project, board), board_sha=board_sha,
                 board_copy=relative(project, copy), command=shown, argv=command, exit_code=proc.returncode,
                 output=relative(project, output), result_tail=tail(proc.stdout, 800),
                 repo=repo_revision(project))
    sys.stdout.write(proc.stdout)
    sys.stderr.write(proc.stderr)
    print(f"runlog: V{number} recorded (exit {proc.returncode}); full output in {relative(project, output)}")
    return proc.returncode


def cmd_human(args) -> None:
    project = need_project()
    event = append_event(project, current_task(project), "human", human_kind=args.kind, text=args.text)
    print(f"runlog: {event['id']} human {args.kind} recorded")


def cmd_observe(args) -> None:
    project = need_project()
    event = append_event(project, current_task(project), "observation", source=args.source, text=args.text)
    print(f"runlog: {event['id']} agent observation recorded")


def cmd_wait(args) -> None:
    project = need_project()
    event = append_event(project, current_task(project), "wait", waiting_for=args.waiting_for)
    print(f"runlog: {event['id']} waiting for {args.waiting_for}")


def cmd_finish(args) -> None:
    project = need_project()
    task = current_task(project)
    append_event(project, task, "finish", verdict=args.verdict, summary=args.summary,
                 plugin=plugin_revision(), repo=repo_revision(project))
    path = write_trace(project, task)
    marker = runs_dir(project) / "CURRENT"
    if marker.exists():
        marker.unlink()
    print(f"runlog: task {task} finished ({args.verdict}); trace in {relative(project, path)}")


def cmd_summary(args) -> None:
    project = need_project()
    task = args.task or current_task(project)
    print(f"runlog: trace in {relative(project, write_trace(project, task))}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="runlog.py", description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("hook", help="read one Claude Code hook event from stdin")
    p = sub.add_parser("start", help="begin a task: runner, triangle, reverse-a-list, memory, matmul")
    p.add_argument("task")
    p.add_argument("--brief", required=True, help="path to the task brief")
    p.add_argument("--goal", help="one line: what done means")
    p = sub.add_parser("phase", help="enter a workflow phase")
    p.add_argument("phase", choices=PHASES)
    p.add_argument("--note")
    p = sub.add_parser("decision", help="record a decision and the evidence for it")
    p.add_argument("--choice", required=True, help="what you decided to do")
    p.add_argument("--because", required=True, help="what you observed that led to it")
    p.add_argument("--evidence", help="comma-separated ids: E12, V3, D1")
    p.add_argument("--alternatives", help="what else you considered")
    p = sub.add_parser("verify", help="run a check on an exact board revision and keep the output")
    p.add_argument("--board", required=True)
    p.add_argument("--label", required=True, help="e.g. 'public cases' or 'held-out seed 7'")
    p.add_argument("command", nargs=argparse.REMAINDER)
    p = sub.add_parser("human", help="record a human hint, approval, edit or instruction")
    p.add_argument("--kind", required=True, choices=("hint", "approval", "edit", "instruction", "observation"))
    p.add_argument("--text", required=True)
    p = sub.add_parser("observe", help="record what the agent itself saw outside the repo, e.g. in the contest editor")
    p.add_argument("--source", required=True, help="where: e.g. 'contest editor (in-app browser)'")
    p.add_argument("--text", required=True)
    p = sub.add_parser("wait", help="say what the agent is waiting for")
    p.add_argument("waiting_for")
    p = sub.add_parser("finish", help="close the task and write TRACE.md")
    p.add_argument("--verdict", required=True, choices=("accepted", "escalated", "abandoned"))
    p.add_argument("--summary", required=True)
    p = sub.add_parser("summary", help="rebuild TRACE.md without closing the task")
    p.add_argument("task", nargs="?")
    args = parser.parse_args(argv)

    if args.cmd == "hook":
        try:
            handle_hook(json.load(sys.stdin))
        except Exception as error:  # a logging failure must never break the agent's work
            print(f"runlog hook skipped: {error}", file=sys.stderr)
        return 0
    handlers = {"start": cmd_start, "phase": cmd_phase, "decision": cmd_decision,
                "verify": cmd_verify, "human": cmd_human, "observe": cmd_observe, "wait": cmd_wait,
                "finish": cmd_finish, "summary": cmd_summary}
    result = handlers[args.cmd](args)
    return result if isinstance(result, int) else 0


if __name__ == "__main__":
    sys.exit(main())
