"""Generate boards/memory.man.

Design (see runs/memory/NOTES.md, decision D1):
- Main room P holds one man. Room Q below it echoes every value it receives (r then s), so the
  two vertical pipes P->Q ("ring-out") and Q->P ("ring-return") form a FIFO ring. At start-up P
  pushes 100 zeros into it: the ring *is* the memory, cell 0 at the front between operations.
- Per operation: read op and addr from I and pack them as B = 100*op + addr; rotate addr steps;
  unpack with '/' by 100 (A = op, B = addr); take the front value; branch on op ('b' then 'a'):
  read -> send it to O, write -> replace it with the next input; put the value back; rotate
  99 - addr steps, so cell 0 is at the front again; go back and block on the next op.
- Nearest-pipe by bands: I and ring-return enter P in the same column (top wall / bottom wall),
  O and ring-out leave it in the next column. Every I/O 'r'/'s' sits near P's top wall, every
  ring 'r'/'s' near its bottom wall; the checks below assert the margin.

Run from littleman/:  python3 boards/gen/memory.py
Never hand-edit boards/memory.man; change this script and re-run it.
"""

from __future__ import annotations

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
LITTLEMAN = HERE.parent.parent
OUT = LITTLEMAN / "boards" / "memory.man"

CELLS = 100
PIPE_LEN = 60          # cells in each ring pipe
TOP = 8                # board row of P's top wall; rows above hold the I and O rooms
P_H, P_W = 23, 50      # P's bottom wall at TOP+P_H, right wall at column P_W
K = 30                 # column of the I pipe and the ring-return pipe; O and ring-out use K+1
MIN_MARGIN = 5         # every r/s must be this much closer to its pipe than to the other one

Q_TOP = TOP + P_H + 1 + PIPE_LEN
HEIGHT = Q_TOP + 4
WIDTH = P_W + 1
grid = [[" "] * WIDTH for _ in range(HEIGHT)]


def put(r: int, c: int, text: str) -> None:
    for i, ch in enumerate(text):
        assert grid[r][c + i] == " ", f"overlap at {r},{c + i}: {grid[r][c + i]!r} vs {ch!r}"
        grid[r][c + i] = ch


def p(r: int, c: int, text: str) -> None:
    """put() in P coordinates: row 0 is P's top wall, column 0 its left wall."""
    put(TOP + r, c, text)


def pcol(r: int, c: int, text: str) -> None:
    """Write text downwards in P coordinates."""
    for i, ch in enumerate(text):
        p(r + i, c, ch)


def room(top: int, left: int, bottom: int, right: int) -> None:
    for c in range(left, right + 1):
        for r in (top, bottom):
            put(r, c, "+" if c in (left, right) else "-")
    for r in range(top + 1, bottom):
        put(r, left, "|")
        put(r, right, "|")


def vpipe(col: int, r_from: int, r_to: int) -> None:
    """Straight vertical pipe from row r_from to row r_to (inclusive), flowing that way."""
    step = 1 if r_to > r_from else -1
    head = "v" if step == 1 else "^"
    rows = list(range(r_from, r_to + step, step))
    assert len(rows) >= 2
    for i, r in enumerate(rows):
        put(r, col, head if i in (0, len(rows) - 1) else "|")


def rotate_loop(r: int, c: int, body: str = "rs<") -> None:
    """'>' at (r, c-1), 'd' at (r, c); body runs south under 'd'; 'm' and '^' come back up c-1.

    One step is 8 ticks: d, body[0], body[1], '<', '^', 'm', ' ', '>'.
    """
    p(r, c - 1, ">d")
    pcol(r + 1, c, body)
    pcol(r + 2, c - 1, "m^")


# ---------------------------------------------------------------- room P and its man's path
room(TOP, 0, TOP + P_H, P_W)

# init (row 15): A = 100, BP = 100; fill loop pushes 100 zeros; then north on column 11
p(15, 1, "@`100`b")                # cols 1..7
rotate_loop(15, 9, "0s<")          # '>' col 8, 'd' col 9
p(15, 11, "^")                     # joins the main return column

# top band (row 2): op, addr -> B = 100*op + addr, BP = addr; south on column 25
p(2, 11, ">rM`100`*Mrb+Mv")        # '>' col 11 ... 'v' col 25

# bottom band (row 15): rotate addr steps, unpack, take the front value, branch on op
rotate_loop(15, 26)                # '>' col 25, 'd' col 26
p(15, 27, "`100`W/bra^")           # cols 27..37: 'a' col 36, '^' col 37

# write branch: 'a' turns north up column 36; read branch: '^' turns north up column 37
p(4, 36, "rs")                     # r(I) new value / s(O) old value
p(3, 36, ">>v")                    # both turn east, merge, south on column 38

# bottom band (row 16): put the value back, BP = 99 - addr, rotate the rest, go home
p(16, 38, ">s`99`-b")              # cols 38..45
rotate_loop(16, 47)                # '>' col 46, 'd' col 47
p(16, 48, "v")
p(21, 48, "<")
p(21, 11, "^")                     # row 21 west, then north on column 11 to the '>' on row 2

# ---------------------------------------------------------------- I and O rooms above P
room(TOP - 5, 0, TOP - 3, 2)
put(TOP - 4, 1, "I")
put(TOP - 4, 3, ">" + "-" * (K - 4) + "v")      # east from I, bend south at column K
put(TOP - 3, K, "|")
put(TOP - 2, K, "|")
put(TOP - 1, K, "v")                            # into P's top wall at column K

put(TOP - 1, K + 1, "^")                        # out of P's top wall at column K+1
for r in range(TOP - 6, TOP - 1):
    put(r, K + 1, "|")
put(TOP - 7, K + 1, ">----->")
room(TOP - 8, K + 8, TOP - 6, K + 10)
put(TOP - 7, K + 9, "O")

# ---------------------------------------------------------------- ring pipes and room Q
P_BOT = TOP + P_H
vpipe(K + 1, P_BOT + 1, Q_TOP - 1)              # ring-out, P -> Q
vpipe(K, Q_TOP - 1, P_BOT + 1)                  # ring-return, Q -> P
room(Q_TOP, K - 3, Q_TOP + 3, K + 5)
put(Q_TOP + 1, K - 2, "@>rv")                   # echo loop: r at column K, s below it
put(Q_TOP + 2, K - 1, "^s<")

text = "\n".join("".join(row).rstrip() for row in grid).rstrip("\n") + "\n"
lines = text.split("\n")

# ---------------------------------------------------------------- checks with the runner's parser
sys.path.insert(0, str(LITTLEMAN / "src"))
from lm.parser import parse_board  # noqa: E402

board = parse_board(text)
assert len(board.pipes) == 4, len(board.pipes)


def room_of(r: int, c: int) -> int:
    for rid, rm in enumerate(board.rooms):
        if rm.is_interior(r, c):
            return rid
    raise AssertionError(f"{r},{c} is in no room")


p_room = room_of(TOP + 15, 1)
q_room = room_of(Q_TOP + 1, K)
names = {}
for pipe in board.pipes:
    if pipe.role in ("input", "output"):
        names[pipe.id] = pipe.role
    elif pipe.src_room == p_room and pipe.dst_room == q_room:
        names[pipe.id] = "ring-out"
    elif pipe.src_room == q_room and pipe.dst_room == p_room:
        names[pipe.id] = "ring-return"
assert sorted(names.values()) == ["input", "output", "ring-out", "ring-return"], names
ring_cells = sum(len(board.pipes[i].cells) for i, n in names.items() if n.startswith("ring"))
assert ring_cells + 1 > CELLS + 10, ring_cells


def ranked(r: int, c: int, outgoing: bool) -> list[tuple[int, str]]:
    rm = board.rooms[room_of(r, c)]
    out = []
    for pid in (rm.outgoing if outgoing else rm.incoming):
        pipe = board.pipes[pid]
        ar, ac = pipe.src_cell if outgoing else pipe.dst_cell
        out.append((abs(ar - r) + abs(ac - c), ar, ac, names[pid]))
    return sorted(out)


T = TOP
expected = {
    (T + 2, 12): "input",          # op
    (T + 2, 21): "input",          # addr
    (T + 4, 36): "input",          # write: new value
    (T + 4, 37): "output",         # read: emit
    (T + 17, 9): "ring-out",       # init: push a zero
    (T + 16, 26): "ring-return",   # L1: take front
    (T + 17, 26): "ring-out",      # L1: put back
    (T + 15, 35): "ring-return",   # take cell[addr]
    (T + 16, 39): "ring-out",      # put cell[addr] back
    (T + 17, 47): "ring-return",   # L2: take front
    (T + 18, 47): "ring-out",      # L2: put back
    (Q_TOP + 1, K): "ring-out",    # echo: read
    (Q_TOP + 2, K): "ring-return", # echo: send
}
found = {
    (r, c)
    for r, line in enumerate(lines)
    for c, ch in enumerate(line)
    if ch in "rs" and any(rm.is_interior(r, c) for rm in board.rooms)
}
assert found == set(expected), sorted(found ^ set(expected))
for (r, c), want in expected.items():
    opts = ranked(r, c, lines[r][c] == "s")
    assert opts[0][3] == want, f"{lines[r][c]} at {r},{c} uses {opts[0][3]}, want {want}"
    if len(opts) > 1:
        margin = opts[1][0] - opts[0][0]
        assert margin >= MIN_MARGIN, f"{lines[r][c]} at {r},{c}: margin {margin}"

# at most one backtick per column, so no literal pairs vertically
for c in range(WIDTH):
    col = [lines[r][c] if c < len(lines[r]) else " " for r in range(len(lines))]
    assert col.count("`") <= 1, f"column {c} has {col.count('`')} backticks"

OUT.write_text(text)
print(f"wrote {OUT.relative_to(LITTLEMAN)}: {len(lines) - 1} rows, ring capacity {ring_cells + 1}")
