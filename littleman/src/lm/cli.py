"""`lm` command line: run, case, cases, report, gen, view.

Exit statuses: 0 pass / normal end · 1 wrong-output, ended-before-output · 2 load-error ·
3 runtime-error · 4 tick-cap · 5 unsupported.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from . import harness, reference
from .harness import DEFAULT_CASES, DEFAULT_MAX_TICKS
from .parser import LoadError
from .trace import Recorder
from .viewer import render_html

TASKS = reference.TASKS
DEFAULT_BOARDS_DIR = Path("boards")
SUPPORTED = "@ 0-9 `literal` M W + - * / % N & | ~ { } > < ^ v V X . space H b m d a x ] q s S r R U Y, pipes, I/O rooms"


def _load(path):
    try:
        return harness.load_board(path), None
    except LoadError as err:
        return None, err
    except FileNotFoundError:
        return None, f"no such board file: {path}"


def cmd_run(args) -> int:
    board, err = _load(args.board)
    if board is None:
        print(f"stop reason: {err.reason if isinstance(err, LoadError) else err}")
        if isinstance(err, LoadError) and err.detail:
            print(f"detail: {err.detail}")
        return 2
    inputs = harness.parse_input(args.input)
    t0 = time.perf_counter()
    res = harness.run_free(board, inputs, args.max_ticks)
    dt = time.perf_counter() - t0
    print("output:", " ".join(map(str, res.output)) if res.output else "(none)")
    if res.output:
        print("output ticks:", " ".join(map(str, res.output_ticks)))
    print(f"stop reason: {res.reason}")
    print(f"ticks: {res.tick}")
    if res.detail:
        print(f"detail: {res.detail}")
    if args.verbose:
        print(f"time: {dt:.2f}s")
    return res.exit_code


def _cases_path(args):
    return Path(args.cases) if args.cases else DEFAULT_CASES


def cmd_case(args) -> int:
    board, err = _load(args.board)
    cases = harness.load_cases(_cases_path(args), args.task)
    case = harness.find_case(cases, args.case)
    if isinstance(err, str):
        print(err)
        return 2
    res = harness.run_case(board if board is not None else err, case, args.task, args.max_ticks)
    print(res.report())
    return res.exit_code


def _report_lines(board_path, task, results, max_ticks):
    lines = [f"## {task} · `{board_path}`", ""]
    lines.append("| Case | Result | Rounds | Ticks | Stop reason |")
    lines.append("|---|---|---|---|---|")
    for r in results:
        lines.append(f"| {r.name} | {'PASS' if r.passed else 'FAIL'} | {r.rounds} | {r.tick} | {r.reason} |")
    lines.append("")
    lines.append(harness.summarize(results, max_ticks))
    failures = [r for r in results if not r.passed]
    if failures:
        lines += ["", "```"] + [f.report() for f in failures] + ["```"]
    return lines


def cmd_cases(args) -> int:
    path = _cases_path(args)
    results = harness.run_cases(args.board, args.task, path, args.max_ticks)
    for r in results:
        print(r.report())
    print(harness.summarize(results, args.max_ticks))
    if args.report:
        out = Path(args.report)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("\n".join([f"# {args.task} on `{path}`", ""] + _report_lines(args.board, args.task, results, args.max_ticks)) + "\n")
        print(f"report written to {out}")
    failures = [r for r in results if not r.passed]
    return failures[0].exit_code if failures else 0


def cmd_report(args) -> int:
    boards_dir = Path(args.boards_dir)
    path = _cases_path(args)
    lines = ["# Public test report", "", f"Cases file: `{path}` · tick cap {args.max_ticks}", ""]
    summary = ["| Task | Board | Passed | Largest tick count |", "|---|---|---|---|"]
    body = []
    all_ok = True
    for task in TASKS:
        board_path = boards_dir / f"{task}.man"
        if not board_path.exists():
            all_ok = False
            summary.append(f"| {task} | `{board_path}` | MISSING | — |")
            print(f"MISSING  {task}: {board_path}")
            continue
        results = harness.run_cases(board_path, task, path, args.max_ticks)
        passed = sum(r.passed for r in results)
        all_ok &= passed == len(results)
        largest = max((r.tick for r in results), default=0)
        summary.append(f"| {task} | `{board_path}` | {passed}/{len(results)} | {largest} |")
        body += _report_lines(board_path, task, results, args.max_ticks) + [""]
        print(f"{task}: {harness.summarize(results, args.max_ticks)}")
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines + summary + [""] + body) + "\n")
    print(f"report written to {out}")
    return 0 if all_ok else 1


def cmd_gen(args) -> int:
    data = reference.generate(args.task, args.seed, args.count)
    out = Path(args.o)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=1) + "\n")
    print(f"wrote {len(data[args.task])} {args.task} cases (seed {args.seed}) to {out}")
    return 0


def cmd_view(args) -> int:
    board, err = _load(args.board)
    if board is None:
        print(f"stop reason: {err.reason if isinstance(err, LoadError) else err}")
        return 2
    rec = Recorder(board, args.max_frames)
    if args.task:
        if not args.case:
            print("--task needs --case")
            return 2
        case = harness.find_case(harness.load_cases(_cases_path(args), args.task), args.case)
        res = harness.run_case(board, case, args.task, args.max_ticks, recorder=rec)
        summary = res.report().replace("\n", " · ")
        title = f"{Path(args.board).name} · {args.task} / {case['name']}"
        code = res.exit_code
    else:
        res = harness.run_free(board, harness.parse_input(args.input), args.max_ticks, recorder=rec)
        summary = f"output: {res.output} · stop reason: {res.reason} · ticks: {res.tick}" + (f" · {res.detail}" if res.detail else "")
        title = f"{Path(args.board).name} · input [{args.input or ''}]"
        code = res.exit_code
    if rec.machine is None:
        print(summary)
        return code
    rec.result = {"summary": summary}
    out = Path(args.o)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_html(rec.to_json(), title))
    print(summary)
    print(f"wrote {out} ({len(rec.frames)} frames{', truncated' if rec.truncated else ''})")
    return code


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="lm", description="Littleman runner, harness and visualizer. Supported: " + SUPPORTED)
    sub = p.add_subparsers(dest="cmd", required=True)

    def add_cap(sp):
        sp.add_argument("--max-ticks", type=int, default=DEFAULT_MAX_TICKS, help="tick cap (default 5,000,000)")

    sp = sub.add_parser("run", help="run a board on free input")
    sp.add_argument("board")
    sp.add_argument("--input", default="", help='integers, e.g. "3 8 -2 4"')
    sp.add_argument("-v", "--verbose", action="store_true")
    add_cap(sp)
    sp.set_defaults(func=cmd_run)

    sp = sub.add_parser("case", help="run one case with all its rounds")
    sp.add_argument("board")
    sp.add_argument("--task", required=True, choices=TASKS)
    sp.add_argument("--case", required=True, help="case name (or 1-based index)")
    sp.add_argument("--cases", help="cases JSON (default: littleman-public-cases.json)")
    add_cap(sp)
    sp.set_defaults(func=cmd_case)

    sp = sub.add_parser("cases", help="run every case of a task")
    sp.add_argument("board")
    sp.add_argument("--task", required=True, choices=TASKS)
    sp.add_argument("--cases", help="cases JSON (default: littleman-public-cases.json)")
    sp.add_argument("--report", help="also write a markdown report here")
    add_cap(sp)
    sp.set_defaults(func=cmd_cases)

    sp = sub.add_parser("report", help="run all four boards on the public file")
    sp.add_argument("--boards-dir", default=str(DEFAULT_BOARDS_DIR))
    sp.add_argument("--cases", help="cases JSON (default: littleman-public-cases.json)")
    sp.add_argument("--out", default="reports/public-report.md")
    add_cap(sp)
    sp.set_defaults(func=cmd_report)

    sp = sub.add_parser("gen", help="write seeded held-out cases")
    sp.add_argument("--task", required=True, choices=TASKS)
    sp.add_argument("--seed", type=int, required=True)
    sp.add_argument("--count", type=int, default=40)
    sp.add_argument("-o", required=True)
    sp.set_defaults(func=cmd_gen)

    sp = sub.add_parser("view", help="write a self-contained HTML trace")
    sp.add_argument("board")
    sp.add_argument("--input", default=None)
    sp.add_argument("--task", choices=TASKS)
    sp.add_argument("--case")
    sp.add_argument("--cases")
    sp.add_argument("--max-frames", type=int, default=20000)
    sp.add_argument("-o", default="view.html")
    add_cap(sp)
    sp.set_defaults(func=cmd_view)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (KeyError, FileNotFoundError, json.JSONDecodeError) as err:
        print(f"error: {err}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
