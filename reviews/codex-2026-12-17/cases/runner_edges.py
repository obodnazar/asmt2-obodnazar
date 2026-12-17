"""Small runner boundary checks. Run from littleman/ with PYTHONPATH=src."""
from lm.harness import run_free
from lm.machine import Machine
from lm.parser import parse_board
from lm.reference import check_case

outside = run_free(parse_board("@"), [])
print("outside spawn:", outside.reason, outside.tick)

code = "@`" + "0" * 4301 + "`H"
edge = "+" + "-" * len(code) + "+"
try:
    result = run_free(parse_board("\n".join([edge, "|" + code + "|", edge])), [])
    print("4301 zeros:", result.reason)
except ValueError as err:
    print("4301 zeros:", type(err).__name__, str(err))

# 256 by 256 separate rooms plus one more. All workers start inside their own room.
strip = [" ".join([row] * 256) for row in ["+--+", "|@H|", "+--+"]]
board = "\n".join((strip + [""]) * 256 + ["+--+", "|@H|", "+--+"])
machine = Machine(parse_board(board))
machine.step()
print("initial worker limit:", machine.tick, machine.live, machine.stop)

invalid_memory = {"rounds": [{"in": [0, 10], "out": []}, {"in": [0, 20], "out": [0, 0]}]}
print("misplaced Memory output accepted:", check_case("memory", invalid_memory))
