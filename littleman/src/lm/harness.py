"""Test harness: owns the cases and the expected outputs (the machine never sees them).

For each case: a fresh Machine, round 1 fed at once, every emitted value compared as soon as
it appears, round N+1 released only after round N's expected outputs are all out, state
carried between rounds, pass the moment the last expected value is out.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from .machine import Machine, UnsupportedFeature
from .parser import Board, LoadError, parse_board

DEFAULT_MAX_TICKS = 5_000_000
DEFAULT_CASES = Path("littleman-public-cases.json")

EXIT = {"pass": 0, "halted": 0, "wrong-output": 1, "ended-before-output": 1, "load-error": 2,
        "runtime-error": 3, "tick-cap": 4, "unsupported": 5}


def exit_code(reason: str) -> int:
    return EXIT.get(reason.split(":", 1)[0], 1)


def parse_input(text: str) -> list[int]:
    text = (text or "").replace(",", " ").replace("|", " ")
    return [int(tok) for tok in text.split()]


@dataclass
class RunResult:
    """A free run (no expected output)."""

    reason: str
    tick: int
    output: list
    detail: str = ""
    stalled_since: int | None = None
    output_ticks: list = field(default_factory=list)  # tick at which each output value appeared

    @property
    def exit_code(self) -> int:
        return exit_code(self.reason)


@dataclass
class CaseResult:
    task: str
    name: str
    passed: bool
    reason: str  # pass | wrong-output | ended-before-output | load-error:... | runtime-error:... | tick-cap | unsupported:...
    tick: int = 0
    round: int = 0  # 1-based round being judged when the run stopped
    rounds: int = 0
    expected: list = field(default_factory=list)  # that round's expected stream
    actual: list = field(default_factory=list)  # that round's actual stream
    mismatch: int | None = None  # index of the first mismatch within the round
    detail: str = ""
    stalled_since: int | None = None
    max_ticks: int = DEFAULT_MAX_TICKS

    @property
    def exit_code(self) -> int:
        return exit_code(self.reason)

    def report(self) -> str:
        head = f"{'PASS' if self.passed else 'FAIL'}  {self.task} / {self.name}"
        if self.passed:
            return f"{head}  ({self.rounds} round(s), {self.tick} ticks)"
        lines = [head, f"  stop reason : {self.reason}"]
        if self.round:
            lines.append(f"  round       : {self.round} of {self.rounds}")
            lines.append(f"  expected    : {self.expected}")
            lines.append(f"  actual      : {self.actual}")
            if self.mismatch is not None:
                lines.append(f"  first mismatch at index {self.mismatch}")
        lines.append(f"  tick        : {self.tick} (cap {self.max_ticks})")
        if self.stalled_since is not None:
            lines.append(f"  stalled     : nothing could change after tick {self.stalled_since}; the reference would run to the cap")
        if self.detail:
            lines.append(f"  detail      : {self.detail}")
        return "\n".join(lines)


def load_cases(path, task: str) -> list[dict]:
    data = json.loads(Path(path).read_text())
    if task not in data:
        raise KeyError(f"task {task!r} not in {path}; keys: {sorted(data)}")
    return data[task]


def find_case(cases: list[dict], name: str) -> dict:
    for case in cases:
        if case["name"] == name:
            return case
    if name.isdigit() and 0 <= int(name) - 1 < len(cases):
        return cases[int(name) - 1]
    raise KeyError(f"no case named {name!r}; names: {[c['name'] for c in cases]}")


def load_board(path) -> Board:
    return parse_board(Path(path).read_text())


# ---------------------------------------------------------------- free runs


def run_free(board: Board, inputs, max_ticks: int = DEFAULT_MAX_TICKS, recorder=None) -> RunResult:
    try:
        m = Machine(board)
    except UnsupportedFeature as err:
        return RunResult(err.reason, 0, [], "the LM-75 display is parsed but not executed")
    m.feed(inputs)
    if recorder is not None:
        recorder.start(m)
        recorder.fed(inputs)
        recorder.frame(m)
    ticks: list[int] = []
    while not m.ended and m.tick < max_ticks:
        m.step()
        while len(ticks) < len(m.output):
            ticks.append(m.tick)
        if recorder is not None:
            recorder.frame(m)
        if m.stalled:
            return RunResult("tick-cap", m.tick, list(m.output),
                             "stalled: every live man is blocked and no pipe or I/O can move", m.tick, ticks)
    if not m.ended:
        return RunResult("tick-cap", m.tick, list(m.output), output_ticks=ticks)
    return RunResult(m.stop.reason, m.tick, list(m.output), m.stop.describe(), output_ticks=ticks)


# ---------------------------------------------------------------- cases


def run_case(board, case: dict, task: str = "", max_ticks: int = DEFAULT_MAX_TICKS, recorder=None) -> CaseResult:
    name = case.get("name", "?")
    rounds = case["rounds"]
    res = CaseResult(task, name, False, "", rounds=len(rounds), max_ticks=max_ticks)
    if isinstance(board, LoadError):
        res.reason, res.detail = board.reason, str(board)
        return res
    try:
        m = Machine(board)
    except UnsupportedFeature as err:
        res.reason, res.detail = err.reason, "the LM-75 display is parsed but not executed"
        return res

    ri = 0
    pos = 0
    actual: list[int] = []

    def release(index: int) -> None:
        m.feed(rounds[index]["in"])
        if recorder is not None:
            recorder.fed(rounds[index]["in"], index)

    if recorder is not None:
        recorder.start(m, rounds)
    release(0)
    # rounds with no expected output release the next one at once
    while ri < len(rounds) and not rounds[ri]["out"]:
        ri += 1
        if ri < len(rounds):
            release(ri)
    if recorder is not None:
        recorder.frame(m)
    if ri == len(rounds):
        res.passed, res.reason, res.round = True, "pass", len(rounds)
        return res

    seen = 0
    while m.tick < max_ticks:
        m.step()
        if recorder is not None:
            recorder.frame(m)
        while seen < len(m.output):
            value = m.output[seen]
            seen += 1
            expected = rounds[ri]["out"]
            actual.append(value)
            if value != expected[pos]:
                res.reason, res.tick, res.round = "wrong-output", m.tick, ri + 1
                res.expected, res.actual, res.mismatch = list(expected), list(actual), pos
                return res
            pos += 1
            if pos == len(expected):
                ri += 1
                pos = 0
                actual = []
                while ri < len(rounds):
                    release(ri)
                    if rounds[ri]["out"]:
                        break
                    ri += 1
                if ri == len(rounds):
                    res.passed, res.reason, res.tick, res.round = True, "pass", m.tick, len(rounds)
                    return res
        if m.ended or m.stalled:
            break

    res.tick, res.round = m.tick, ri + 1
    res.expected, res.actual = list(rounds[ri]["out"]), list(actual)
    if m.ended:
        if m.stop.kind == "runtime-error":
            res.reason, res.detail = m.stop.reason, m.stop.describe()
        else:
            res.reason = "ended-before-output"
            res.detail = f"every man stopped and the output pipe drained at tick {m.tick}"
    else:
        res.reason = "tick-cap"
        if m.stalled:
            res.stalled_since = m.tick
    return res


def run_cases(board_path, task: str, cases_path=DEFAULT_CASES, max_ticks: int = DEFAULT_MAX_TICKS) -> list[CaseResult]:
    try:
        board = load_board(board_path)
    except LoadError as err:
        board = err
    return [run_case(board, case, task, max_ticks) for case in load_cases(cases_path, task)]


def summarize(results: list[CaseResult], max_ticks: int = DEFAULT_MAX_TICKS) -> str:
    passed = sum(r.passed for r in results)
    largest = max((r.tick for r in results), default=0)
    pct = 100.0 * largest / max_ticks if max_ticks else 0.0
    return f"{passed}/{len(results)} passed · largest tick count {largest} ({pct:.2f}% of cap {max_ticks})"
