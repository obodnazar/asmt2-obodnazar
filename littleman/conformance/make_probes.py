"""Write the conformance probe boards and run each one locally.

    python3 conformance/make_probes.py          # write probes + print local results (markdown rows)

Each probe is tiny (one to three rooms, well under 100 ticks) so a mismatch with the contest
editor points at one rule. The facts to read off in the editor are listed per probe.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

from lm.harness import run_free  # noqa: E402
from lm.parser import LoadError, parse_board  # noqa: E402


def row_room(code: str, out_pipe: str | None = ">>") -> str:
    """One-row room running `code`; optionally an output pipe to a 3x3 O room."""
    w = len(code)
    top = "+" + "-" * w + "+"
    mid = "|" + code + "|"
    if out_pipe:
        gap = " " * len(out_pipe)
        top += gap + "+-+"
        mid += out_pipe + "|O|"
    return "\n".join([top, mid, top]) + "\n"


PROBES = {}

# 1. movement + arithmetic: 7/2, -7/2 (floored), 7 mod -2, 3*4, 4-3 -> outputs
PROBES["move-arith"] = (
    row_room("@2M7/sWs2M7N/sWs2NM7%s3M4*s3M4-sH"),
    "walk, digits, M W / % N * -; output values in order: 7/2 q, rem, -7/2 q, rem, 7 mod -2, 3*4, 4-3",
)

# 2. one value through a 4-cell pipe to the output room
PROBES["pipe-timing"] = (
    row_room("@7sH", ">-->"),
    "send at tick 3; output tick pins shift -> I/O -> execute order and the flush after the halt",
)

# 3. four values back to back into a 3-cell pipe; the receiver waits 10 ticks, then takes all
PROBES["pipe-burst"] = (
    "\n".join([
        "+----------+   +-------------------+  +-+",
        "|@1s2s3s4sH|>->|@.........rsrsrsrsH|>>|O|",
        "+----------+   +-------------------+  +-+",
    ]) + "\n",
    "blocking on a full pipe and draining it: output ticks (the receiver's gaps let values catch up, "
    "so this does not settle OPEN 1)",
)

# 4. literals walked east, west and south; inner digits and opening ticks must be no-ops
PROBES["literal-walks"] = (
    "\n".join([
        "+--------+  +-+",
        "|@`123`sv|>>|O|",
        "|vs`4 5`<|  +-+",
        "|`       |",
        "|7       |",
        "|8       |",
        "|`       |",
        "|>sH     |",
        "+--------+",
    ]) + "\n",
    "OPEN 4: expected 123 (east), 54 (west, space ignored), 78 (south)",
)

# 5. a value in a long output pipe after the only man halts must still come out
PROBES["flush"] = (
    row_room("@5sH", ">--------->"),
    "send at tick 3, halt at tick 4; output must still appear (tick = 3 + pipe length - 1)",
)

# 6. a man walking back over his own @
PROBES["at-revisit"] = (
    "\n".join([
        "+---+  +-+",
        "|>@v|>>|O|",
        "|^ 7|  +-+",
        "|^s<|",
        "+---+",
    ]) + "\n",
    "OPEN 5: he crosses @ again at tick 8; no error expected; outputs 7 every 8 ticks (never halts)",
)

# 7. r in a room that only has an outgoing pipe
PROBES["no-pipe-side"] = (
    row_room("@rH"),
    "OPEN 6: expected runtime error no-pipe at the r, tick 2",
)

# 8. split: copies born on digits, both send into the one output pipe -> creation order
PROBES["split"] = (
    "\n".join([
        "+---+  +-+",
        "| H |>>|O|",
        "| s |  +-+",
        "| 1 |",
        "|@Y |",
        "| 2 |",
        "| s |",
        "| H |",
        "+---+",
    ]) + "\n",
    "split order: the right-hand (south) copy should send first -> outputs 2 then 1",
)

# 9. two split copies walking onto the same cell
PROBES["collision"] = (
    "\n".join([
        "+---+",
        "| >v|",
        "|@Y |",
        "| >^|",
        "+---+",
    ]) + "\n",
    "OPEN 3: both copies land on the same cell at tick 4; expected both stop, run ends, no error",
)

# 10. spawn order: two men hit a bad op in the same tick; the reported one is the first created
PROBES["spawn-order"] = (
    "\n".join([
        "      +--+",
        "      |@Z|",
        "      +--+",
        "+--+",
        "|@Z|",
        "+--+",
    ]) + "\n",
    "OPEN 2: both execute Z at tick 2; reading order reports the top-right room's man (row 2, col 9)",
)

# 11. OPEN 1, shift order (from the Codex review of 17 Dec 2026): two sends on consecutive ticks
# into a 3-cell output pipe. If the whole run advances together, the second value follows one
# tick behind the first (outputs at 5 and 6); if a value moves only into a cell that was free at
# the start of the tick, it falls two ticks behind (5 and 7).
PROBES["consecutive-send"] = (
    row_room("@1ssH", ">->"),
    "OPEN 1: second output at tick 6 if a full run advances together, at tick 7 if only into cells free at the start of the tick",
)


def main() -> int:
    os.chdir(HERE)
    rows = []
    for name, (text, what) in PROBES.items():
        Path(f"{name}.man").write_text(text)
        try:
            board = parse_board(text)
        except LoadError as err:
            rows.append((name, what, f"load error {err}"))
            continue
        res = run_free(board, [], 30 if name == "at-revisit" else 1000)
        facts = (
            f"out [{' '.join(map(str, res.output))}] at ticks [{' '.join(map(str, res.output_ticks))}]; "
            f"end: {res.reason} at tick {res.tick}"
        )
        if res.detail and res.reason.startswith("runtime-error"):
            facts += f" ({res.detail})"
        rows.append((name, what, facts))
    for name, what, facts in rows:
        print(f"| `{name}` | {what} | {facts} |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
