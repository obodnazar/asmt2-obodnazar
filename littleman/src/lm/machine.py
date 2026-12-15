"""The Littleman machine: one tick = pipes shift, I/O, execute, move (language.md §2).

The machine knows nothing about expected outputs. Drivers (harness, CLI, trace) call
``feed()`` and ``step()`` and read ``output``, ``tick``, ``ended``, ``stop`` and ``state()``.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from .parser import AWAY_FROM_SIDE, DIR_NAMES, DR, DC, Board

MASK = (1 << 64) - 1
SIGN = 1 << 63
MAX_MEN = 65536

RUNNING, BLOCKED, HALTED = "running", "blocked", "halted"


def wrap(x: int) -> int:
    """Signed 64-bit wraparound."""
    x &= MASK
    return x - (1 << 64) if x & SIGN else x


class UnsupportedFeature(Exception):
    def __init__(self, feature: str):
        self.feature = feature
        super().__init__(f"unsupported:{feature}")

    @property
    def reason(self) -> str:
        return f"unsupported:{self.feature}"


@dataclass
class Stop:
    """Why a run ended. kind: halted | runtime-error."""

    kind: str
    tick: int
    what: str = ""  # wall | bad-op | no-pipe | too-many-men
    row: int = -1
    col: int = -1
    man: int = -1
    glyph: str = ""
    man_row: int = -1
    man_col: int = -1

    @property
    def reason(self) -> str:
        if self.kind == "runtime-error":
            return f"runtime-error:{self.what}@{self.row + 1},{self.col + 1}"
        return self.kind

    def describe(self) -> str:
        if self.kind != "runtime-error":
            return f"{self.reason} at tick {self.tick}"
        return (
            f"{self.reason} at tick {self.tick}: man #{self.man} at "
            f"{self.man_row + 1},{self.man_col + 1} on glyph {self.glyph!r}"
        )


class _RunError(Exception):
    def __init__(self, what, row, col, man, glyph):
        super().__init__(what)
        self.what, self.row, self.col, self.man, self.glyph = what, row, col, man, glyph


class Man:
    __slots__ = ("id", "r", "c", "d", "A", "B", "BP", "status", "born", "room", "blocked")

    def __init__(self, mid, r, c, d, room, A=0, B=0, BP=0, born=0):
        self.id = mid
        self.r, self.c, self.d = r, c, d
        self.A, self.B, self.BP = A, B, BP
        self.status = RUNNING
        self.born = born
        self.room = room
        self.blocked = False


class Machine:
    def __init__(self, board: Board):
        if board.display_rooms:
            raise UnsupportedFeature("display")
        self.board = board
        self.grid = board.grid
        self.tick = 0
        self.output: list[int] = []
        self.input: deque[int] = deque()
        self.consumed = 0  # input values that entered the input pipe
        self.ended = False
        self.stop: Stop | None = None
        self.stalled = False  # last tick changed nothing: a fixed point unless input is fed
        self.pipes = [[None] * len(p.cells) for p in board.pipes]
        self.pipe_count = [0] * len(board.pipes)
        self._next_id = 0
        self.men: list[Man] = []
        for r, c, rid in board.spawns:
            self.men.append(Man(self._new_id(), r, c, 0, rid))
        self.live = len(self.men)
        self._nearest_cache: dict = {}
        rooms = board.rooms
        # incoming pipes ordered by reading order of their destination cell (R/U tie-break)
        self._incoming_sorted = [
            sorted(room.incoming, key=lambda pid: board.pipes[pid].dst_cell) for room in rooms
        ]
        self._outgoing = [list(room.outgoing) for room in rooms]

    def _new_id(self) -> int:
        mid = self._next_id
        self._next_id += 1
        return mid

    # ------------------------------------------------------------ public API

    def feed(self, values) -> None:
        for v in values:
            self.input.append(wrap(int(v)))
        if values:
            self.stalled = False

    def output_pipe_empty(self) -> bool:
        op = self.board.output_pipe
        return op is None or self.pipe_count[op] == 0

    def step(self) -> None:
        if self.ended:
            return
        self.tick += 1
        tick = self.tick
        progress = False
        board = self.board
        pipes = self.pipes
        counts = self.pipe_count

        # 1. pipes shift, destination end first so a full run advances together
        for pid, vals in enumerate(pipes):
            if not counts[pid]:
                continue
            for i in range(len(vals) - 2, -1, -1):
                if vals[i] is not None and vals[i + 1] is None:
                    vals[i + 1] = vals[i]
                    vals[i] = None
                    progress = True

        # 2. I/O: emit first, then load input
        op = board.output_pipe
        if op is not None:
            vals = pipes[op]
            if vals[-1] is not None:
                self.output.append(vals[-1])
                vals[-1] = None
                counts[op] -= 1
                progress = True
        ip = board.input_pipe
        if ip is not None and self.input:
            vals = pipes[ip]
            if vals[0] is None:
                vals[0] = self.input.popleft()
                counts[ip] += 1
                self.consumed += 1
                progress = True

        try:
            # 3. execution, in creation order; men born this tick do not execute
            n = len(self.men)
            i = 0
            while i < n:
                man = self.men[i]
                i += 1
                if man.status == HALTED or man.born == tick:
                    continue
                man.blocked = False
                if self._execute(man):
                    progress = True
                # a split may have changed the list; `n` stays the snapshot length
            # 4. movement
            if self._move(tick):
                progress = True
        except _RunError as err:
            man = None
            for m in self.men:
                if m.id == err.man:
                    man = m
                    break
            self.ended = True
            self.stop = Stop(
                "runtime-error",
                tick,
                err.what,
                err.row,
                err.col,
                err.man,
                err.glyph,
                man.r if man else err.row,
                man.c if man else err.col,
            )
            return

        if self.live == 0:
            if self.output_pipe_empty():
                self.ended = True
                self.stop = Stop("halted", tick)
            return
        self.stalled = not progress

    # ------------------------------------------------------------ helpers

    def _nearest(self, man: Man, outgoing: bool) -> int:
        key = (man.r, man.c, outgoing)
        pid = self._nearest_cache.get(key)
        if pid is not None:
            return pid
        board = self.board
        room = board.rooms[man.room]
        ids = room.outgoing if outgoing else room.incoming
        if not ids:
            raise _RunError("no-pipe", man.r, man.c, man.id, self.grid[man.r][man.c])
        best = None
        for pid in ids:
            p = board.pipes[pid]
            ar, ac = p.src_cell if outgoing else p.dst_cell
            k = (abs(ar - man.r) + abs(ac - man.c), ar, ac)
            if best is None or k < best[0]:
                best = (k, pid)
        self._nearest_cache[key] = best[1]
        return best[1]

    def _execute(self, man: Man) -> bool:
        """Run the instruction under `man`. Returns True if anything changed."""
        g = self.grid[man.r][man.c]
        if g == " " or g == "." or g == "@":
            return True  # a no-op still lets him move, which is progress
        if g == ">":
            man.d = 0
        elif g == "v" or g == "V":
            man.d = 1
        elif g == "<":
            man.d = 2
        elif g == "^":
            man.d = 3
        elif "0" <= g <= "9":
            b = self.board
            if man.d in (0, 2):
                if (man.r, man.c) not in b.in_row_literal:
                    man.A = ord(g) - 48
            elif (man.r, man.c) not in b.in_col_literal:
                man.A = ord(g) - 48
        elif g == "`":
            b = self.board
            table = b.row_close if man.d in (0, 2) else b.col_close
            entry = table.get((man.r, man.c))
            if entry is not None and entry[0] == man.d and entry[1] is not None:
                man.A = entry[1]
        elif g == "M":
            man.B = man.A
        elif g == "W":
            man.A, man.B = man.B, man.A
        elif g == "+":
            man.A = wrap(man.A + man.B)
        elif g == "-":
            man.A = wrap(man.A - man.B)
        elif g == "*":
            man.A = wrap(man.A * man.B)
        elif g == "/":
            a, b = man.A, man.B
            if b == 0:
                man.A, man.B = 0, a
            else:
                q, rem = divmod(a, b)  # floored: q*b + rem == a
                man.A, man.B = wrap(q), wrap(rem)
        elif g == "%":
            man.A = 0 if man.B == 0 else wrap(man.A % man.B)
        elif g == "N":
            man.A = wrap(-man.A)
        elif g == "&":
            man.A = wrap(man.A & man.B)
        elif g == "|":
            man.A = wrap(man.A | man.B)
        elif g == "~":
            man.A = wrap(man.A ^ man.B)
        elif g == "{":
            man.A = wrap(man.A << man.B) if 0 <= man.B <= 63 else 0
        elif g == "}":
            if man.B < 0:
                man.A = 0
            else:
                man.A = man.A >> min(man.B, 63)
        elif g == "X":
            if man.A > 0:
                man.d = (man.d + 1) % 4
            elif man.A < 0:
                man.d = (man.d + 3) % 4
        elif g == "H":
            man.status = HALTED
            self.live -= 1
        elif g == "b":
            man.BP = man.A
        elif g == "m":
            man.BP = wrap(man.BP - 1)
        elif g == "d":
            if man.BP > 0:
                man.d = (man.d + 1) % 4
        elif g == "a":
            if man.BP > 0:
                man.d = (man.d + 3) % 4
        elif g == "x":
            man.d = (man.d + 1) % 4 if man.BP & 1 else (man.d + 3) % 4
        elif g == "]":
            man.BP >>= 1
        elif g == "q":
            man.BP = self.pipe_count[self._nearest(man, False)]
        elif g == "s":
            pid = self._nearest(man, True)
            vals = self.pipes[pid]
            if vals[0] is not None:
                man.blocked = True
                return False
            vals[0] = man.A
            self.pipe_count[pid] += 1
        elif g == "S":
            ids = self._outgoing[man.room]
            if not ids:
                raise _RunError("no-pipe", man.r, man.c, man.id, g)
            for pid in ids:
                if self.pipes[pid][0] is not None:
                    man.blocked = True
                    return False
            for pid in ids:
                self.pipes[pid][0] = man.A
                self.pipe_count[pid] += 1
        elif g == "r":
            pid = self._nearest(man, False)
            vals = self.pipes[pid]
            if vals[-1] is None:
                man.blocked = True
                return False
            man.A = vals[-1]
            vals[-1] = None
            self.pipe_count[pid] -= 1
        elif g == "R" or g == "U":
            ids = self._incoming_sorted[man.room]
            if not ids:
                raise _RunError("no-pipe", man.r, man.c, man.id, g)
            for pid in ids:
                vals = self.pipes[pid]
                if vals[-1] is not None:
                    man.A = vals[-1]
                    vals[-1] = None
                    self.pipe_count[pid] -= 1
                    if g == "U":
                        man.d = AWAY_FROM_SIDE[self.board.pipes[pid].dst_side]
                    break
            else:
                man.blocked = True
                return False
        elif g == "Y":
            self._split(man)
        else:
            raise _RunError("bad-op", man.r, man.c, man.id, g)
        return True

    def _split(self, man: Man) -> None:
        """Y: copies to the left and right of the heading; the original disappears."""
        tick = self.tick
        left_d = (man.d + 3) % 4
        right_d = (man.d + 1) % 4
        births = []
        for d in (right_d, left_d):
            r, c = man.r + DR[d], man.c + DC[d]
            if (r, c) not in self.board.room_of_cell:
                raise _RunError("wall", r, c, man.id, "Y")
            births.append((r, c, d))
        idx = self.men.index(man)
        # The original disappears; it is not counted as live any more.
        man.status = "dead"
        self.live -= 1
        right = Man(man.id, births[0][0], births[0][1], right_d, man.room, man.A, man.B, man.BP, tick)
        left = Man(self._new_id(), births[1][0], births[1][1], left_d, man.room, man.A, man.B, man.BP, tick)
        self.men[idx] = right
        self.men.append(left)
        for copy in (right, left):
            other = None
            for m in self.men:
                if m is not copy and m.status != "dead" and m.r == copy.r and m.c == copy.c:
                    other = m
                    break
            if other is not None:
                # another man (or another copy) on the birth cell: both are killed
                self.live += 1  # count the copy before stopping it
                self._halt(copy)
                if other.status != HALTED:
                    self._halt(other)
            else:
                self.live += 1
        if self.live > MAX_MEN:
            raise _RunError("too-many-men", man.r, man.c, man.id, "Y")

    def _halt(self, man: Man) -> None:
        if man.status != HALTED and man.status != "dead":
            man.status = HALTED
            self.live -= 1

    def _move(self, tick: int) -> bool:
        moved = []
        room_of_cell = self.board.room_of_cell
        for m in self.men:
            if m.status != RUNNING or m.blocked or m.born == tick:
                continue
            nr, nc = m.r + DR[m.d], m.c + DC[m.d]
            if (nr, nc) not in room_of_cell:
                # the error names the wall cell; the man's own cell and glyph go in the report
                raise _RunError("wall", nr, nc, m.id, self.grid[m.r][m.c])
            moved.append((m, m.r, m.c))
            m.r, m.c = nr, nc
        if not moved:
            return False
        if len(self.men) > 1:
            # touching: two men on one cell, or two men swapping cells this tick
            at = {}
            for m in self.men:
                if m.status == "dead":
                    continue
                at.setdefault((m.r, m.c), []).append(m)
            for group in at.values():
                if len(group) > 1:
                    for m in group:
                        self._halt(m)
            origin = {(m.r, m.c, pr, pc): m for m, pr, pc in moved}
            for m, pr, pc in moved:
                other = origin.get((pr, pc, m.r, m.c))
                if other is not None and other is not m:
                    self._halt(m)
                    self._halt(other)
        return True

    # ------------------------------------------------------------ inspection

    def state(self) -> dict:
        """Plain data for traces and the visualizer."""
        men = []
        for m in self.men:
            if m.status == "dead":
                continue
            status = m.status
            if status == RUNNING and m.blocked:
                status = BLOCKED
            men.append(
                {"id": m.id, "r": m.r, "c": m.c, "dir": DIR_NAMES[m.d], "A": m.A, "B": m.B, "BP": m.BP, "status": status}
            )
        return {
            "tick": self.tick,
            "men": men,
            "pipes": [list(v) for v in self.pipes],
            "input": list(self.input),
            "consumed": self.consumed,
            "output": list(self.output),
            "ended": self.ended,
            "stop": self.stop.reason if self.stop else None,
        }
