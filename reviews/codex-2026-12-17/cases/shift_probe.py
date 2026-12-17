"""Compare two pipe-shift interpretations. Run from littleman/ with PYTHONPATH=src."""
import inspect
import textwrap
from pathlib import Path

from lm import machine
from lm.harness import load_board, load_cases, run_case, run_free
from lm.parser import parse_board

# Change only the vacancy test, on an in-memory copy of the reviewed step method.
source = textwrap.dedent(inspect.getsource(machine.Machine.step))
loop = "for i in range(len(vals) - 2, -1, -1):"
assert source.count(loop) == source.count("and vals[i + 1] is None:") == 1
source = source.replace(loop, "before = vals.copy()\n        " + loop)
source = source.replace("and vals[i + 1] is None:", "and before[i + 1] is None:")
variant = {}
exec(source, vars(machine), variant)

for label, step in [("cascade", machine.Machine.step), ("snapshot", variant["step"])]:
    machine.Machine.step = step
    for name, board in [
        ("pipe-burst", load_board("conformance/pipe-burst.man")),
        ("consecutive sends", parse_board("+-----+   +-+\n|@1ssH|>->|O|\n+-----+   +-+")),
    ]:
        res = run_free(board, [])
        print(label, name, res.output, res.output_ticks, res.reason, res.tick)
    for task in ["reverse-a-list", "memory", "matmul"]:
        cases = load_cases(Path(__file__).with_name(task + ".json"), task)
        res = run_case(load_board("boards/" + task + ".man"), cases[0], task)
        print(label, task, res.reason, res.tick)
