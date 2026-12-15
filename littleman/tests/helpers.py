import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from lm.machine import Machine  # noqa: E402
from lm.parser import parse_board  # noqa: E402


def B(*lines: str) -> str:
    """Board text from lines (keeps the layout exactly as written)."""
    return "\n".join(lines) + "\n"


def one_row(code: str) -> str:
    """A single-row room around `code`."""
    return B("+" + "-" * len(code) + "+", "|" + code + "|", "+" + "-" * len(code) + "+")


def machine(text: str, inputs=()) -> Machine:
    m = Machine(parse_board(text))
    m.feed(list(inputs))
    return m


def run(text: str, inputs=(), max_ticks: int = 2000) -> Machine:
    m = machine(text, inputs)
    while not m.ended and m.tick < max_ticks and not m.stalled:
        m.step()
    return m


def man(m: Machine, index: int = 0):
    alive = [x for x in m.men if x.status != "dead"]
    return alive[index]


# Echo: every input value is sent to the output. Never halts.
ECHO = B(
    "+-+  +----+  +-+",
    "|I|>>|>rsv|>>|O|",
    "+-+  |^@ <|  +-+",
    "     +----+",
)

# Running sum: outputs the sum of all inputs so far (state lives in B). Never halts.
RUNNING_SUM = B(
    "+-+  +------+  +-+",
    "|I|>>|>r+Msv|>>|O|",
    "+-+  |^@   <|  +-+",
    "     +------+",
)

# One value through a 4-cell output pipe, sender halts at once.
PIPE_TIMING = B(
    "+----+    +-+",
    "|@7sH|>-->|O|",
    "+----+    +-+",
)

# An endless loop that never blocks.
SPIN = B(
    "+---+",
    "|>@v|",
    "|^ <|",
    "+---+",
)
