"""Compare two pipe-shift interpretations. Run from littleman/ with PYTHONPATH=src."""
import inspect
import textwrap
from pathlib import Path

from lm import machine
from lm.harness import DEFAULT_CASES, load_board, load_cases, run_case, run_free
from lm.parser import parse_board

# Change only the vacancy test, on an in-memory copy of the reviewed step method.
source = textwrap.dedent(inspect.getsource(machine.Machine.step))
loop = "for i in range(len(vals) - 2, -1, -1):"
assert source.count(loop) == source.count("and vals[i + 1] is None:") == 1
source = source.replace(loop, "before = vals.copy()\n        " + loop)
source = source.replace("and vals[i + 1] is None:", "and before[i + 1] is None:")
variant = {}
exec(source, vars(machine), variant)

baseline = {}
for label, step in [("cascade", machine.Machine.step), ("snapshot", variant["step"])]:
    machine.Machine.step = step
    for name, board in [
        ("pipe-burst", load_board("conformance/pipe-burst.man")),
        ("consecutive sends", parse_board("+-----+   +-+\n|@1ssH|>->|O|\n+-----+   +-+")),
    ]:
        res = run_free(board, [])
        print(label, name, res.output, res.output_ticks, res.reason, res.tick)
    for task in ["reverse-a-list", "memory", "matmul"]:
        board = load_board("boards/" + task + ".man")
        cases = load_cases(DEFAULT_CASES, task)
        cases.extend(load_cases(Path(__file__).with_name(task + ".json"), task))
        results = [run_case(board, case, task) for case in cases]
        ticks = [result.tick for result in results]
        passed = sum(result.passed for result in results)
        print(label, task, f"{passed}/{len(cases)} passed", "max ticks", max(ticks))
        if label == "cascade":
            baseline[task] = ticks
        else:
            differences = sum(a != b for a, b in zip(baseline[task], ticks))
            print(task, "different finish ticks", differences)
        for result in results:
            if not result.passed:
                print(result.report())
