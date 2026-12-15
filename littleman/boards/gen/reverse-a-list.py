"""Generate boards/reverse-a-list.man.

Design (see runs/reverse-a-list/NOTES.md):
- Main room P holds one man. Room Q below it echoes every value it receives (r then s), so the
  two vertical pipes P->Q ("loop-out") and Q->P ("loop-return") form a ring, i.e. a FIFO queue.
- Per round: read n, push the n values into the ring, then for k = n..1 rotate k-1 values
  (r, s) and pop the next one (r, then s to the output room). The ring is empty again at the
  end of the round and the man goes back to the r that reads the next count.

Run from littleman/:  python3 boards/gen/reverse-a-list.py
Never hand-edit boards/reverse-a-list.man; change this script and re-run it.
"""

from __future__ import annotations

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
LITTLEMAN = HERE.parent.parent
OUT = LITTLEMAN / "boards" / "reverse-a-list.man"

HEIGHT, WIDTH = 32, 44
grid = [[" "] * WIDTH for _ in range(HEIGHT)]


def put(r: int, c: int, text: str) -> None:
    for i, ch in enumerate(text):
        assert grid[r][c + i] == " ", f"overlap at {r},{c + i}: {grid[r][c + i]!r} vs {ch!r}"
        grid[r][c + i] = ch


def room(top: int, left: int, bottom: int, right: int) -> None:
    """Walls of a room whose corners are (top,left) and (bottom,right)."""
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


# ---------------------------------------------------------------- geometry
R1 = 6               # main row of room P (interior rows R1 .. R1+8)
P_TOP, P_BOT = R1 - 1, R1 + 9
P_LEFT, P_RIGHT = 5, 42
INNER = 24           # column of the '>' in front of the rotate loop's 'd'
POP = INNER + 8      # column of the pop 'r'; the pop 's' is POP+1
Q_TOP, Q_BOT = 28, 31
RING_OUT_COL, RING_RET_COL = INNER + 1, INNER + 2

# I room and its pipe into P's west wall
room(R1 - 1, 0, R1 + 1, 2)
put(R1, 1, "I")
put(R1, 3, ">>")

# room P
room(P_TOP, P_LEFT, P_BOT, P_RIGHT)

# main row: read count, fill loop, outer top, rotate loop, pop, next k, X
put(R1, 6, "@>rMb>d>WbmM")                  # cols 6..17
put(R1, INNER, ">d")                        # rotate loop entry
put(R1, POP, "rsWM1W-MXv")                  # pop, k-1, branch, round return

# fill loop under the first 'd' (col 12): r(I) s(ring) m, back up col 11
for i, ch in enumerate("rsm<"):
    put(R1 + 1 + i, 12, ch)
put(R1 + 4, 11, "^")

# rotate loop under the second 'd' (col INNER+1): r(ring) s(ring) m, back up col INNER
for i, ch in enumerate("rsm<"):
    put(R1 + 1 + i, INNER + 1, ch)
put(R1 + 4, INNER, "^")

X_COL = POP + 8
V_COL = POP + 9
# outer return: X turns south, row R1+6 west to col 13, north onto the '>' before 'W'
put(R1 + 6, X_COL, "<")
put(R1 + 6, 13, "^")
# round return: 'v' south, row R1+8 west to col 7, north onto the '>' after '@'
put(R1 + 8, V_COL, "<")
put(R1 + 8, 7, "^")

# O room above P, pipe from P's top wall right above the pop 's'
S_POP = POP + 1
put(R1 - 2, S_POP, "^")
put(R1 - 3, S_POP, "^")
put(R1 - 4, S_POP, ">->")
room(R1 - 5, S_POP + 3, R1 - 3, S_POP + 5)
put(R1 - 4, S_POP + 4, "O")

# ring pipes between P's bottom wall and Q's top wall
vpipe(RING_OUT_COL, P_BOT + 1, Q_TOP - 1)
vpipe(RING_RET_COL, Q_TOP - 1, P_BOT + 1)

# room Q: echo loop  > r v / ^ s <
room(Q_TOP, INNER - 2, Q_BOT, INNER + 6)
put(Q_TOP + 1, INNER - 1, "@>rv")
put(Q_TOP + 2, INNER, "^s<")

text = "\n".join("".join(row).rstrip() for row in grid).rstrip("\n") + "\n"

# ---------------------------------------------------------------- checks with the runner's parser
sys.path.insert(0, str(LITTLEMAN / "src"))
from lm.parser import parse_board  # noqa: E402

board = parse_board(text)
assert len(board.pipes) == 4, len(board.pipes)
lines = text.split("\n")


def room_of(r: int, c: int) -> int:
    for rid, rm in enumerate(board.rooms):
        if rm.is_interior(r, c):
            return rid
    raise AssertionError(f"{r},{c} is in no room")


p_room = room_of(R1, 6)
q_room = room_of(Q_TOP + 1, INNER)
names = {}
for p in board.pipes:
    if p.role in ("input", "output"):
        names[p.id] = p.role
    elif p.src_room == p_room and p.dst_room == q_room:
        names[p.id] = "ring-out"
    elif p.src_room == q_room and p.dst_room == p_room:
        names[p.id] = "ring-return"
assert sorted(names.values()) == ["input", "output", "ring-out", "ring-return"], names


def nearest(r: int, c: int, outgoing: bool) -> str:
    rm = board.rooms[room_of(r, c)]
    best = None
    for pid in (rm.outgoing if outgoing else rm.incoming):
        p = board.pipes[pid]
        ar, ac = p.src_cell if outgoing else p.dst_cell
        k = (abs(ar - r) + abs(ac - c), ar, ac)
        if best is None or k < best[0]:
            best = (k, pid)
    return names[best[1]]


expected = {
    (R1, 8): "input",                # count n
    (R1 + 1, 12): "input",           # fill: next value
    (R1 + 2, 12): "ring-out",        # fill: into the ring
    (R1 + 1, INNER + 1): "ring-return",  # rotate: take front
    (R1 + 2, INNER + 1): "ring-out",     # rotate: put at back
    (R1, POP): "ring-return",        # pop: take front
    (R1, S_POP): "output",           # pop: emit
    (Q_TOP + 1, INNER + 1): "ring-out",      # echo: read
    (Q_TOP + 2, INNER + 1): "ring-return",   # echo: send
}
found = {
    (r, c)
    for r, line in enumerate(lines)
    for c, ch in enumerate(line)
    if ch in "rs" and any(rm.is_interior(r, c) for rm in board.rooms)
}
assert found == set(expected), sorted(found ^ set(expected))
for (r, c), want in expected.items():
    got = nearest(r, c, lines[r][c] == "s")
    assert got == want, f"{lines[r][c]} at {r},{c} uses {got}, want {want}"

ring_cells = sum(len(board.pipes[pid].cells) for pid, n in names.items() if n.startswith("ring"))
assert ring_cells + 1 >= 16 + 1, ring_cells

OUT.write_text(text)
print(f"wrote {OUT.relative_to(LITTLEMAN)}: {len(lines) - 1} rows, ring capacity {ring_cells + 1}")
