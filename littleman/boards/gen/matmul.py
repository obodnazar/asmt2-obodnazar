"""Generate boards/matmul.man.

Design (see runs/matmul/NOTES.md, decision D1):
- Main room P. Its man reads N M K, queues A (row-major) in ring QA, keeps M and K in the
  2-value ring QC, and builds ring QB as  d*K # row0 # row1 ... # row(M-1) E  where d = 1,
  # = -1000 and E = -2000. Then he walks QB for ever with B = a: every value x is put back,
  x > 0 or |x| <= 99 gives a product a*x sent to the adder D; '#' loads the next a from QA;
  'E' sets a = 10**6, so the dummy row that follows becomes K emit tokens. He enters the walk
  with a = -10**6, so the first dummy row sends K init tokens.
- Adder room D keeps K accumulators in ring QD: init token -> push 0; emit token -> pop, send
  to O, push 0; real product -> pop, add, push.
- Every r/s picks its pipe by distance (language.md section 4); P's pipe ends sit in zones far
  apart and the checks below assert each instruction's margin with the runner's parser.

Run from littleman/:  python3 boards/gen/matmul.py
Never hand-edit boards/matmul.man; change this script and re-run it.
"""

from __future__ import annotations

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
LITTLEMAN = HERE.parent.parent
OUT = LITTLEMAN / "boards" / "matmul.man"

T = 140                # board row of P's top wall
P_H, P_W = 30, 165     # P's bottom wall at T+P_H, right wall at column P_W
B_PIPE = 160           # cells in each QB ring pipe (ring holds up to 17*16+17 = 289 values)
D_TOP, D_LEFT = T - 23, 100
MIN_MARGIN = 7

HEIGHT = T + P_H + B_PIPE + 6
WIDTH = P_W + 1
grid = [[" "] * WIDTH for _ in range(HEIGHT)]
walked: set[tuple[int, int]] = set()   # cells a man crosses as a blank


def put(r: int, c: int, text: str) -> None:
    for i, ch in enumerate(text):
        cell = grid[r][c + i]
        assert cell == " " and (r, c + i) not in walked, f"overlap at {r},{c + i}: {cell!r} vs {ch!r}"
        grid[r][c + i] = ch


STEP = {"E": (0, 1), "W": (0, -1), "N": (-1, 0), "S": (1, 0)}
TURN = {">": "E", "<": "W", "^": "N", "v": "S"}


def walk(r: int, c: int, heading: str, prog: str) -> None:
    """Lay prog along a man's path, one cell per character, following the arrows in it.

    ' ' is a cell he crosses with nothing on it. A glyph may land on a cell that already holds
    the same glyph (paths merging), never on a cell another path crosses as a blank.
    """
    for ch in prog:
        cell = grid[r][c]
        if ch == " ":
            assert cell == " ", f"blank step onto {cell!r} at {r},{c}"
            walked.add((r, c))
        elif cell != ch:
            assert cell == " " and (r, c) not in walked, f"{ch!r} onto {cell!r} at {r},{c}"
            grid[r][c] = ch
        heading = TURN.get(ch, heading)
        dr, dc = STEP[heading]
        r, c = r + dr, c + dc


def P(heading: str, r: int, c: int, prog: str) -> None:
    """walk() in P coordinates: row 0 is P's top wall, column 0 its left wall."""
    walk(T + r, c, heading, prog)


def D(heading: str, r: int, c: int, prog: str) -> None:
    walk(D_TOP + r, D_LEFT + c, heading, prog)


def room(top: int, left: int, bottom: int, right: int) -> None:
    for c in range(left, right + 1):
        for r in (top, bottom):
            put(r, c, "+" if c in (left, right) else "-")
    for r in range(top + 1, bottom):
        put(r, left, "|")
        put(r, right, "|")


def pipe(points: list[tuple[int, int]]) -> None:
    """Pipe through the given corner cells; arrowheads at the ends and at every bend."""
    head = {(0, 1): ">", (0, -1): "<", (-1, 0): "^", (1, 0): "v"}
    cells = []
    for (r0, c0), (r1, c1) in zip(points, points[1:]):
        assert r0 == r1 or c0 == c1
        dr, dc = (r1 > r0) - (r1 < r0), (c1 > c0) - (c1 < c0)
        n = max(abs(r1 - r0), abs(c1 - c0))
        for i in range(n):
            cells.append((r0 + i * dr, c0 + i * dc, (dr, dc)))
    cells.append((points[-1][0], points[-1][1], cells[-1][2]))
    corners = set(points)
    for i, (r, c, d) in enumerate(cells):
        if i + 1 < len(cells):
            d = cells[i + 1][2] if (r, c) in corners else d
        glyph = head[d] if (r, c) in corners else ("-" if d[0] == 0 else "|")
        put(r, c, glyph)


def echo(r: int, c: int) -> None:
    """A 6-tick echo man: r at (r, c+2), s at (r+1, c+2). For rooms with exactly two pipes."""
    put(r, c, "@>rv")
    put(r + 1, c + 1, "^s<")


# ================================================================ main room P and its man
room(T, 0, T + P_H, P_W)

# setup: r N, M, r M | s M (QC), *, b (BP = N*M) | r K, M (B = K) | then the A loop
P("E", 3, 46, "@" + " " * 8 + "rMr^" + "<" + " " * 15 + "s*bv" + "  >" + " " * 17 + "rMv" + " <" + " a")
# A loop: a (7,57) west -> south; r I, s QA, m
P("S", 8, 57, "r <" + " " * 37 + "s^>" + " " * 39 + "m^" + " <" + " a")
# A loop done: W, s K (QC), b (BP = K), r M (QC), M (B = rows left); down col 41, east on row 29
P("W", 7, 56, " " * 6 + "W" + " " * 4 + "sbrMv" + " " * 21 + ">" + " " * 57 + ">a")
# dummy row: K x (1, s QB)
P("N", 28, 100, "1s<vm >a")
# '#' after the dummy row, then north and west on row 18 to the row loop (col 44)
P("E", 29, 101, " `1000`Ns^" + " " * 10 + "<" + " " * 65
  + "^rsb>" + " " * 17 + "^" + " " * 10 + "r>" + " " * 57 + "v" + " " * 19 + "smd")
# inner loop back edge: row 24 west, col 62 north
P("W", 24, 119, " " * 57 + "^" + " " * 9 + "^")
# row done: B = rows - 1; a (29,122): more rows -> north, last row -> east
P("S", 25, 120, "1W-M>ba")
P("N", 28, 122, ">`1000`Ns^" + " " * 9 + "<" + " " * 20 + "<")
P("E", 29, 123, " `2000`Ns`1000000`NM^")

# compute: J0 at (29,143) heading north
P("N", 28, 143, "rsbd")
P("E", 25, 144, "* ^" + " " * 12 + "<  ^")                      # x > 0
P("N", 24, 143, "Nb" + "]" * 7 + "d")                            # x <= 0
P("N", 14, 143, "*N^" + " " * 8 + "s>" + " " * 18 + "vv" + " " * 13 + "v" + " " * 11 + "<" + " " * 18 + "^")
P("E", 15, 144, "   ]]]d")                                       # marker
P("E", 15, 151, " ^" + " " * 9 + "rM>" + " " * 9 + "v")          # '#': next a from QA
P("S", 16, 150, " >`1000000`M v")                                # 'E': a = 10**6

# ================================================================ adder room D
room(D_TOP, D_LEFT, D_TOP + 15, D_LEFT + 41)
D("E", 10, 2, "@>rM`20000`+ba")
D("E", 10, 16, "0" + " " * 19 + "sv" + "   <" + " " * 33 + "^" + "   >")  # init
D("N", 9, 15, " >" + "]" * 15 + "a")                                     # p + 20000 > 0
D("N", 7, 31, "r    s>0" + " " * 6 + "v" + " " * 9 + "s  <<")              # emit
D("E", 8, 32, "r+    v  s  <<")                                          # real

# ================================================================ other rooms and pipes
# input room above P, pipe into P's top wall at column 60
room(T - 5, 59, T - 3, 61)
put(T - 4, 60, "I")
pipe([(T - 2, 60), (T - 1, 60)])
# QC (M, K) above P at columns 40/41
room(T - 7, 37, T - 4, 44)
echo(T - 6, 38)
pipe([(T - 1, 40), (T - 3, 40)])
pipe([(T - 3, 41), (T - 1, 41)])
# QA (A queue) along the top of the board
room(0, 13, 3, 154)
echo(1, 20)
pipe([(T - 1, 15), (4, 15)])
pipe([(4, 152), (T - 1, 152)])
# P -> D (products), bent west under D
pipe([(T - 1, 140), (T - 3, 140), (T - 3, D_LEFT + 4), (D_TOP + 16, D_LEFT + 4)])
# D -> O
room(T - 29, 130, T - 27, 132)
put(T - 28, 131, "O")
pipe([(D_TOP - 1, D_LEFT + 31), (T - 26, D_LEFT + 31)])
# QD (accumulators) above-right of D
room(T - 38, 142, T - 35, 149)
echo(T - 37, 143)
pipe([(D_TOP + 11, D_LEFT + 42), (D_TOP + 11, 144), (T - 34, 144)])
pipe([(T - 34, 146), (D_TOP + 13, 146), (D_TOP + 13, D_LEFT + 42)])
# QB (B ring) below P
P_BOT = T + P_H
room(P_BOT + B_PIPE + 1, 127, P_BOT + B_PIPE + 4, 135)
echo(P_BOT + B_PIPE + 2, 128)
pipe([(P_BOT + 1, 130), (P_BOT + B_PIPE, 130)])
pipe([(P_BOT + B_PIPE, 131), (P_BOT + 1, 131)])

text = "\n".join("".join(row).rstrip() for row in grid).rstrip("\n") + "\n"
lines = text.split("\n")

# ================================================================ checks with the runner's parser
sys.path.insert(0, str(LITTLEMAN / "src"))
from lm.parser import parse_board  # noqa: E402

board = parse_board(text)


def room_of(r: int, c: int) -> int:
    for rid, rm in enumerate(board.rooms):
        if rm.is_interior(r, c):
            return rid
    raise AssertionError(f"{r},{c} is in no room")


rooms = {
    "P": room_of(T + 1, 1), "D": room_of(D_TOP + 1, D_LEFT + 1), "QA": room_of(1, 14),
    "QB": room_of(P_BOT + B_PIPE + 2, 128), "QC": room_of(T - 6, 38), "QD": room_of(T - 37, 143),
}
by_id = {v: k for k, v in rooms.items()}
names = {}
for pipe_ in board.pipes:
    if pipe_.role in ("input", "output"):
        names[pipe_.id] = pipe_.role
    else:
        names[pipe_.id] = f"{by_id[pipe_.src_room]}>{by_id[pipe_.dst_room]}"
assert sorted(names.values()) == sorted([
    "input", "output", "P>QA", "QA>P", "P>QB", "QB>P", "P>QC", "QC>P", "P>D", "D>QD", "QD>D",
]), names
cap = {n: len(board.pipes[i].cells) for i, n in names.items()}
assert cap["P>QA"] + cap["QA>P"] + 1 >= 256 + 4, cap
assert cap["P>QB"] + cap["QB>P"] + 1 >= 289 + 4, cap
assert cap["D>QD"] + cap["QD>D"] + 1 >= 16 + 4, cap


def ranked(r: int, c: int, outgoing: bool) -> list[tuple[int, str]]:
    rm = board.rooms[room_of(r, c)]
    out = []
    for pid in (rm.outgoing if outgoing else rm.incoming):
        p_ = board.pipes[pid]
        ar, ac = p_.src_cell if outgoing else p_.dst_cell
        out.append((abs(ar - r) + abs(ac - c), names[pid]))
    return sorted(out)


def at(base_r: int, base_c: int, table: dict) -> dict:
    return {(base_r + r, base_c + c): want for (r, c), want in table.items()}


expected = {}
expected.update(at(T, 0, {
    (3, 55): "input", (3, 57): "input", (2, 42): "P>QC", (5, 57): "input",   # setup
    (8, 57): "input", (10, 19): "P>QA",                                        # A loop
    (7, 45): "P>QC", (7, 43): "QC>P",                                          # s K, r M
    (27, 100): "P>QB", (29, 109): "P>QB",                                      # dummy row, '#'
    (17, 44): "QC>P", (16, 44): "P>QC",                                        # row loop: r K, s K
    (3, 62): "input", (22, 120): "P>QB",                                       # inner loop
    (28, 130): "P>QB", (29, 131): "P>QB",                                      # '#', 'E'
    (28, 143): "QB>P", (27, 143): "P>QB", (3, 143): "P>D", (5, 152): "QA>P",   # compute
}))
expected.update(at(D_TOP, D_LEFT, {
    (10, 4): "P>D", (10, 36): "D>QD", (7, 31): "QD>D", (2, 31): "output",
    (11, 39): "D>QD", (8, 32): "QD>D", (11, 38): "D>QD",
}))
for name in ("QA", "QB", "QC", "QD"):
    rm = board.rooms[rooms[name]]
    for r in range(rm.top + 1, rm.bottom):
        for c in range(rm.left + 1, rm.right):
            if lines[r][c] in "rs":
                expected[(r, c)] = f"{name}>" if lines[r][c] == "s" else f">{name}"

found = {
    (r, c)
    for r, line in enumerate(lines)
    for c, ch in enumerate(line)
    if ch in "rs" and any(rm.is_interior(r, c) for rm in board.rooms)
}
assert found == set(expected), sorted(found ^ set(expected))
worst = 99
for (r, c), want in expected.items():
    opts = ranked(r, c, lines[r][c] == "s")
    got = opts[0][1]
    assert got == want or (want.endswith(">") and got.startswith(want)) or (
        want.startswith(">") and got.endswith(want)), f"{lines[r][c]} at {r},{c} uses {got}, want {want}"
    if len(opts) > 1:
        margin = opts[1][0] - opts[0][0]
        worst = min(worst, margin)
        assert margin >= MIN_MARGIN, f"{lines[r][c]} at {r},{c}: margin {margin}"

# at most one backtick per column, so no literal pairs vertically
for c in range(WIDTH):
    col = [lines[r][c] if c < len(lines[r]) else " " for r in range(len(lines))]
    assert col.count("`") <= 1, f"column {c} has {col.count('`')} backticks"

OUT.write_text(text)
print(f"wrote {OUT.relative_to(LITTLEMAN)}: {len(lines) - 1} rows x {WIDTH} cols; "
      f"pipes {cap}; worst nearest-pipe margin {worst}")
