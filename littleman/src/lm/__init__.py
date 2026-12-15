"""Local Littleman interpreter, harness and visualizer.

Layers (kept apart on purpose):
- ``lm.parser``  : board text -> Board (rooms, men, pipes, literals) or LoadError
- ``lm.machine`` : Machine(board), feed(), step(), output, tick, state()
- ``lm.harness`` : cases, rounds, comparison, failure reports
- ``lm.cli`` / ``lm.viewer`` : thin layers on top
"""

__all__ = ["parse_board", "Machine", "LoadError"]

from .parser import LoadError, parse_board  # noqa: E402
from .machine import Machine  # noqa: E402
