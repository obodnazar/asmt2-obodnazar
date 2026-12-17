"""Board text -> Board.

Everything here follows language.md §1, §4, §5 and §7. Positions are 0-based inside the
code; LoadError prints them 1-based (row, col of the board file) for humans.
"""

from __future__ import annotations

from dataclasses import dataclass, field

# Directions: 0 = east, 1 = south, 2 = west, 3 = north (clockwise = +1).
DR = (0, 1, 0, -1)
DC = (1, 0, -1, 0)
DIR_NAMES = ("E", "S", "W", "N")
ARROW_DIR = {">": 0, "v": 1, "<": 2, "^": 3}
# Side of a room a wall cell is on; turning "away" from a side gives this heading.
AWAY_FROM_SIDE = {"W": 0, "N": 1, "E": 2, "S": 3}

INT64_MAX = (1 << 63) - 1
INT64_MAX_DIGITS = len(str(INT64_MAX))  # 19
MAX_MEN = 65536  # live men allowed at once (language.md §6)


class LoadError(Exception):
    """The board is invalid. ``what`` is a short kebab-case reason."""

    def __init__(self, what: str, row: int, col: int, detail: str = ""):
        self.what = what
        self.row = row
        self.col = col
        self.detail = detail
        super().__init__(self.reason)

    @property
    def reason(self) -> str:
        return f"load-error:{self.what}@{self.row + 1},{self.col + 1}"

    def __str__(self) -> str:
        return self.reason + (f" ({self.detail})" if self.detail else "")


@dataclass
class Room:
    id: int
    top: int
    left: int
    bottom: int
    right: int
    kind: str = "normal"  # normal | input | output | display
    outgoing: list = field(default_factory=list)  # pipe ids
    incoming: list = field(default_factory=list)  # pipe ids

    def is_interior(self, r: int, c: int) -> bool:
        return self.top < r < self.bottom and self.left < c < self.right


@dataclass
class Pipe:
    id: int
    cells: list  # [(r, c), ...] from source end to destination end
    src_room: int
    dst_room: int
    src_side: str  # side of the source room the pipe leaves from (N/S/E/W)
    dst_side: str  # side of the destination room the pipe enters (N/S/E/W)
    role: str = "normal"  # normal | input | output

    @property
    def src_cell(self):
        return self.cells[0]

    @property
    def dst_cell(self):
        return self.cells[-1]


@dataclass
class Board:
    text: str
    grid: list  # list[str], all padded to `width`
    height: int
    width: int
    rooms: list
    pipes: list
    spawns: list  # [(r, c, room_id)] in reading order
    room_of_cell: dict  # interior (r, c) -> room id
    wall_of_cell: dict  # border (r, c) -> (room id, side or "corner")
    # Literal tables. row_close[(r, c)] = (heading that closes here, value or None)
    row_close: dict
    col_close: dict
    in_row_literal: set
    in_col_literal: set
    input_pipe: int | None
    output_pipe: int | None
    display_rooms: list

    def glyph(self, r: int, c: int) -> str:
        return self.grid[r][c]


def _split_lines(text: str) -> list:
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\t", " ")
    lines = text.split("\n")
    while lines and lines[-1] == "":
        lines.pop()
    width = max((len(line) for line in lines), default=0)
    return [line.ljust(width) for line in lines]


def _trace_room(grid, r, c, hchars, vchars):
    """Try to trace a rectangle whose top-left corner is the `+` at (r, c)."""
    height, width = len(grid), len(grid[0])
    c2 = c + 1
    while c2 < width and grid[r][c2] in hchars:
        c2 += 1
    if c2 >= width or grid[r][c2] != "+" or c2 - c < 2:
        return None
    r2 = r + 1
    while r2 < height and grid[r2][c] in vchars:
        r2 += 1
    if r2 >= height or grid[r2][c] != "+" or r2 - r < 2:
        return None
    for rr in range(r + 1, r2):
        if grid[rr][c2] not in vchars:
            return None
    if grid[r2][c2] != "+":
        return None
    for cc in range(c + 1, c2):
        if grid[r2][cc] not in hchars:
            return None
    return r2, c2


def _find_rooms(grid):
    rooms = []
    claimed = {}  # (r, c) -> room id, walls included
    height = len(grid)
    width = len(grid[0]) if grid else 0
    for r in range(height):
        row = grid[r]
        for c in range(width):
            if row[c] != "+":
                continue
            owner = claimed.get((r, c))
            if owner is not None and (rooms[owner].top, rooms[owner].left) == (r, c):
                continue  # the top-left corner of a room already found
            kind = "normal"
            found = _trace_room(grid, r, c, "-", "|")
            if found is None:
                found = _trace_room(grid, r, c, "-=", "|:")
                if found is None:
                    continue  # a `+` instruction, or a corner of a room already found
                kind = "display"
            r2, c2 = found
            # Rooms do not overlap or nest (language.md §1). A rectangle drawn inside a room or
            # sharing cells with one is a load error at its top-left corner.
            for rr in range(r, r2 + 1):
                for cc in range(c, c2 + 1):
                    other = claimed.get((rr, cc))
                    if other is not None:
                        if rooms[other].is_interior(r, c) and rooms[other].is_interior(r2, c2):
                            raise LoadError("nested-room", r, c, f"inside the room at {_pos(rooms[other])}")
                        raise LoadError("overlapping-rooms", r, c, f"overlaps the room at {_pos(rooms[other])}")
            room = Room(len(rooms), r, c, r2, c2, kind)
            rooms.append(room)
            for rr in range(r, r2 + 1):
                for cc in range(c, c2 + 1):
                    claimed[(rr, cc)] = room.id
    return rooms


def _pos(room) -> str:
    return f"{room.top + 1},{room.left + 1}"


def parse_board(text: str) -> Board:
    grid = _split_lines(text)
    height = len(grid)
    width = len(grid[0]) if grid else 0
    rooms = _find_rooms(grid)

    room_of_cell = {}
    wall_of_cell = {}
    for room in rooms:
        for rr in range(room.top, room.bottom + 1):
            for cc in range(room.left, room.right + 1):
                on_top, on_bottom = rr == room.top, rr == room.bottom
                on_left, on_right = cc == room.left, cc == room.right
                if (on_top or on_bottom) and (on_left or on_right):
                    wall_of_cell[(rr, cc)] = (room.id, "corner")
                elif on_top:
                    wall_of_cell[(rr, cc)] = (room.id, "N")
                elif on_bottom:
                    wall_of_cell[(rr, cc)] = (room.id, "S")
                elif on_left:
                    wall_of_cell[(rr, cc)] = (room.id, "W")
                elif on_right:
                    wall_of_cell[(rr, cc)] = (room.id, "E")
                else:
                    room_of_cell[(rr, cc)] = room.id

    # I/O rooms: 3x3 with I or O as the single interior cell.
    input_room = output_room = None
    for room in rooms:
        if room.kind != "normal":
            continue
        if room.bottom - room.top == 2 and room.right - room.left == 2:
            g = grid[room.top + 1][room.left + 1]
            if g == "I":
                if input_room is not None:
                    raise LoadError("second-input-room", room.top, room.left)
                room.kind = "input"
                input_room = room
            elif g == "O":
                if output_room is not None:
                    raise LoadError("second-output-room", room.top, room.left)
                room.kind = "output"
                output_room = room

    # Spawns, reading order, at most one per room.
    spawns = []
    spawn_rooms = set()
    for r in range(height):
        for c in range(width):
            if grid[r][c] != "@":
                continue
            if (r, c) not in room_of_cell:
                raise LoadError("spawn-outside-room", r, c, "every man must start inside a room")
            rid = room_of_cell[(r, c)]
            if rooms[rid].kind != "normal":
                continue
            if rid in spawn_rooms:
                raise LoadError("second-spawn-in-room", r, c)
            spawn_rooms.add(rid)
            spawns.append((r, c, rid))
            if len(spawns) > MAX_MEN:
                raise LoadError("too-many-men", r, c, f"more than {MAX_MEN} men at the start")

    pipes = _find_pipes(grid, rooms, room_of_cell, wall_of_cell)
    for pipe in pipes:
        rooms[pipe.src_room].outgoing.append(pipe.id)
        rooms[pipe.dst_room].incoming.append(pipe.id)

    input_pipe = output_pipe = None
    if input_room is not None:
        if input_room.incoming:
            p = pipes[input_room.incoming[0]]
            raise LoadError("pipe-into-input-room", *p.dst_cell)
        if len(input_room.outgoing) > 1:
            p = pipes[input_room.outgoing[1]]
            raise LoadError("second-pipe-on-input-room", *p.src_cell)
        if input_room.outgoing:
            input_pipe = input_room.outgoing[0]
            pipes[input_pipe].role = "input"
    if output_room is not None:
        if output_room.outgoing:
            p = pipes[output_room.outgoing[0]]
            raise LoadError("pipe-out-of-output-room", *p.src_cell)
        if len(output_room.incoming) > 1:
            p = pipes[output_room.incoming[1]]
            raise LoadError("second-pipe-on-output-room", *p.dst_cell)
        if output_room.incoming:
            output_pipe = output_room.incoming[0]
            pipes[output_pipe].role = "output"

    row_close, col_close, in_row, in_col = _find_literals(grid, rooms)

    return Board(
        text=text,
        grid=grid,
        height=height,
        width=width,
        rooms=rooms,
        pipes=pipes,
        spawns=spawns,
        room_of_cell=room_of_cell,
        wall_of_cell=wall_of_cell,
        row_close=row_close,
        col_close=col_close,
        in_row_literal=in_row,
        in_col_literal=in_col,
        input_pipe=input_pipe,
        output_pipe=output_pipe,
        display_rooms=[room.id for room in rooms if room.kind == "display"],
    )


# ---------------------------------------------------------------- pipes


def _trace_pipe(grid, start, src_room, src_side, wall_of_cell, rooms):
    """Follow a pipe from its first arrowhead. Returns (cells, dst_room, dst_side)."""
    height, width = len(grid), len(grid[0])
    r, c = start
    d = ARROW_DIR[grid[r][c]]
    cells = [start]
    seen = {start}
    while True:
        r, c = cells[-1]
        g = grid[r][c]
        nr, nc = r + DR[d], c + DC[d]
        if not (0 <= nr < height and 0 <= nc < width):
            raise LoadError("pipe-off-board", r, c)
        wall = wall_of_cell.get((nr, nc))
        if wall is not None:
            rid, side = wall
            if g not in ARROW_DIR:
                raise LoadError("pipe-body-into-wall", r, c)
            if side == "corner":
                # An ordinary room may take a pipe at a corner; a display may not. The pipe
                # enters through the side it is heading into (heading east = the west side).
                if rooms[rid].kind == "display":
                    raise LoadError("pipe-into-display-corner", r, c)
                side = DIR_NAMES[(d + 2) % 4]
            if rid == src_room:
                raise LoadError("pipe-into-own-room", r, c)
            if len(cells) < 2:
                raise LoadError("pipe-one-cell-long", r, c)
            return cells, rid, side
        ng = grid[nr][nc]
        if (nr, nc) in seen:
            raise LoadError("pipe-loops", nr, nc)
        if ng == "-":
            if d in (1, 3):
                raise LoadError("wrong-pipe-body-glyph", nr, nc)
        elif ng == "|":
            if d in (0, 2):
                raise LoadError("wrong-pipe-body-glyph", nr, nc)
        elif ng in ARROW_DIR:
            nd = ARROW_DIR[ng]
            if nd == (d + 2) % 4:
                raise LoadError("pipe-arrow-against-flow", nr, nc)
            d = nd
        else:
            raise LoadError("broken-pipe", nr, nc, f"found {ng!r}")
        cells.append((nr, nc))
        seen.add((nr, nc))


def _find_pipes(grid, rooms, room_of_cell, wall_of_cell):
    height = len(grid)
    width = len(grid[0]) if grid else 0
    candidates = []
    for r in range(height):
        for c in range(width):
            g = grid[r][c]
            if g not in ARROW_DIR or (r, c) in room_of_cell or (r, c) in wall_of_cell:
                continue
            d = ARROW_DIR[g]
            br, bc = r - DR[d], c - DC[d]
            wall = wall_of_cell.get((br, bc))
            if wall is None:
                continue
            rid, side = wall
            if side == "corner":
                if rooms[rid].kind == "display":
                    # an error only if this arrowhead is not an inner cell of another pipe
                    candidates.append(((r, c), rid, side, LoadError("pipe-from-display-corner", r, c)))
                    continue
                side = DIR_NAMES[d]  # leaving a corner heading east = from the east side
            candidates.append(((r, c), rid, side, None))

    traced = []
    for start, rid, side, early in candidates:
        if early is not None:
            traced.append((start, rid, side, None, early))
            continue
        try:
            traced.append((start, rid, side, _trace_pipe(grid, start, rid, side, wall_of_cell, rooms), None))
        except LoadError as err:
            traced.append((start, rid, side, None, err))

    # A candidate start that is an inner cell of another successfully traced pipe is just a
    # bend that happens to sit next to a wall; drop it.
    inner = set()
    for _start, _rid, _side, result, _err in traced:
        if result is not None:
            inner.update(result[0][1:])

    pipes = []
    owner = {}
    for start, rid, side, result, err in traced:
        if start in inner:
            continue
        if err is not None:
            raise err
        cells, dst, dst_side = result
        pid = len(pipes)
        for cell in cells:
            if cell in owner:
                raise LoadError("pipes-cross", *cell)
            owner[cell] = pid
        pipes.append(Pipe(pid, cells, rid, dst, side, dst_side))
    return pipes


# ---------------------------------------------------------------- literals


def _literal_values(chars, where):
    digits = ""
    for ch in chars:
        if ch == " ":
            continue
        if not ch.isdigit():
            raise LoadError("bad-literal-content", *where, f"found {ch!r} inside a literal")
        digits += ch
    if not digits:
        return None, None
    # Convert only the significant digits of each direction: int() refuses strings of more
    # than 4300 digits, and leading zeros (or an all-zero literal) are valid.
    fwd_digits = digits.lstrip("0") or "0"
    rev_digits = digits[::-1].lstrip("0") or "0"
    if len(fwd_digits) > INT64_MAX_DIGITS or len(rev_digits) > INT64_MAX_DIGITS:
        raise LoadError("literal-too-large", *where)
    fwd, rev = int(fwd_digits), int(rev_digits)
    if fwd > INT64_MAX or rev > INT64_MAX:
        raise LoadError("literal-too-large", *where)
    return fwd, rev


def _find_literals(grid, rooms):
    row_close, col_close = {}, {}
    in_row, in_col = set(), set()
    paired = set()
    ticks = []
    for room in rooms:
        if room.kind == "display":
            continue
        for r in range(room.top + 1, room.bottom):
            cols = [c for c in range(room.left + 1, room.right) if grid[r][c] == "`"]
            ticks.extend((r, c) for c in cols)
            for i in range(0, len(cols) - 1, 2):
                a, b = cols[i], cols[i + 1]
                fwd, rev = _literal_values(grid[r][a + 1 : b], (r, a))
                row_close[(r, b)] = (0, fwd)  # closing when walking east
                row_close[(r, a)] = (2, rev)  # closing when walking west
                paired.update({(r, a), (r, b)})
                in_row.update((r, c) for c in range(a + 1, b))
        for c in range(room.left + 1, room.right):
            rows = [r for r in range(room.top + 1, room.bottom) if grid[r][c] == "`"]
            for i in range(0, len(rows) - 1, 2):
                a, b = rows[i], rows[i + 1]
                fwd, rev = _literal_values("".join(grid[r][c] for r in range(a + 1, b)), (a, c))
                col_close[(b, c)] = (1, fwd)  # closing when walking south
                col_close[(a, c)] = (3, rev)  # closing when walking north
                paired.update({(a, c), (b, c)})
                in_col.update((r, c) for r in range(a + 1, b))
    for cell in sorted(ticks):
        if cell not in paired:
            raise LoadError("unpaired-backtick", *cell)
    return row_close, col_close, in_row, in_col
