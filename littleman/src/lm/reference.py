"""Plain-Python reference solutions and a seeded held-out case generator.

Expected outputs always come from these functions, never from a board. Every generated file
includes the edge cases listed in the verify skill, then random cases inside the bounds.
"""

from __future__ import annotations

import random

LIMIT = 1_000_000
TASKS = ("triangle", "reverse-a-list", "memory", "matmul")


# ---------------------------------------------------------------- reference solutions


def triangle(n: int) -> list[int]:
    return [n * (n + 1) // 2]


def reverse_round(values: list[int]) -> list[int]:
    return list(reversed(values))


def memory(tokens: list[int], cells: list[int] | None = None) -> list[int]:
    """Reads of one token stream. Pass `cells` to carry the 100 cells across rounds."""
    if cells is None:
        cells = [0] * 100
    out = []
    i = 0
    while i < len(tokens):
        if tokens[i] == 0:
            out.append(cells[tokens[i + 1]])
            i += 2
        else:
            cells[tokens[i + 1]] = tokens[i + 2]
            i += 3
    return out


def matmul(n: int, m: int, k: int, a: list[int], b: list[int]) -> list[int]:
    out = []
    for i in range(n):
        for j in range(k):
            total = 0
            for t in range(m):
                total += a[i * m + t] * b[t * k + j]
            out.append(total)
    return out


# ---------------------------------------------------------------- case builders


def tri_case(name: str, n: int) -> dict:
    return {"name": name, "rounds": [{"in": [n], "out": triangle(n)}]}


def rev_case(name: str, lists: list[list[int]]) -> dict:
    return {"name": name, "rounds": [{"in": [len(v)] + v, "out": reverse_round(v)} for v in lists]}


def mem_case(name: str, ops: list[tuple]) -> dict:
    tokens = [t for op in ops for t in op]
    return {"name": name, "rounds": [{"in": tokens, "out": memory(tokens)}]}


def mat_case(name: str, n: int, m: int, k: int, a: list[int], b: list[int]) -> dict:
    return {"name": name, "rounds": [{"in": [n, m, k] + a + b, "out": matmul(n, m, k, a, b)}]}


# ---------------------------------------------------------------- generators


def _gen_triangle(rng: random.Random, count: int) -> list[dict]:
    cases = [tri_case(f"edge n={n}", n) for n in (0, 1, 2, 999, 1000)]
    while len(cases) < count:
        n = rng.randint(0, 1000)
        cases.append(tri_case(f"random n={n} #{len(cases)}", n))
    return cases


def _rand_list(rng, n):
    return [rng.randint(-LIMIT, LIMIT) for _ in range(n)]


def _gen_reverse(rng: random.Random, count: int) -> list[dict]:
    cases = [
        rev_case("edge n=1", [[rng.randint(-LIMIT, LIMIT)]]),
        rev_case("edge n=16", [_rand_list(rng, 16)]),
        rev_case("edge all equal", [[7] * 9, [-3] * 16]),
        rev_case("edge extremes", [[LIMIT, -LIMIT, LIMIT, -LIMIT], [-LIMIT] * 3 + [LIMIT]]),
        rev_case("edge zeros", [[0] * 5, [0], [0] * 16]),
        rev_case("edge lengths 16,1,16", [_rand_list(rng, 16), _rand_list(rng, 1), _rand_list(rng, 16)]),
        rev_case("edge lengths 1,16,1", [_rand_list(rng, 1), _rand_list(rng, 16), _rand_list(rng, 1)]),
        rev_case("edge repeated identical round", [[5, -1, 9]] * 3),
    ]
    while len(cases) < count:
        rounds = [_rand_list(rng, rng.randint(1, 16)) for _ in range(rng.randint(1, 3))]
        cases.append(rev_case(f"random #{len(cases)} lens {[len(r) for r in rounds]}", rounds))
    return cases


def _rand_val(rng):
    return rng.randint(-LIMIT, LIMIT)


def _mem_random_ops(rng, max_tokens):
    ops, used = [], 0
    while True:
        if rng.random() < 0.5:
            op = (0, rng.randint(0, 99))
        else:
            op = (1, rng.randint(0, 99), _rand_val(rng))
        if used + len(op) > max_tokens:
            break
        ops.append(op)
        used += len(op)
    if not ops:
        ops = [(0, rng.randint(0, 99))]
    return ops


def _mem_longest(rng):
    """Exactly 1,000 tokens, reading every one of the 100 cells at least once."""
    reads = [(0, a) for a in range(100)]  # 200 tokens
    writes = [(1, rng.randint(0, 99), _rand_val(rng)) for _ in range(250)]  # 750 tokens
    extra = [(0, rng.randint(0, 99)) for _ in range(25)]  # 50 tokens
    ops = reads + writes + extra
    rng.shuffle(ops)
    assert sum(len(op) for op in ops) == 1000
    return ops


def _gen_memory(rng: random.Random, count: int) -> list[dict]:
    cases = [
        mem_case("edge read never written", [(0, 42)]),
        mem_case("edge addresses 0 and 99", [(1, 0, 11), (1, 99, -22), (0, 0), (0, 99), (0, 98), (0, 1)]),
        mem_case("edge overwrite then read", [(1, 50, 1), (1, 50, 2), (1, 50, -3), (0, 50)]),
        mem_case("edge negative values", [(1, 3, -LIMIT), (1, 4, -1), (0, 3), (0, 4), (1, 5, LIMIT), (0, 5)]),
        mem_case("edge read after neighbour write", [(1, 10, 5), (0, 11), (0, 9), (0, 10), (1, 98, 7), (0, 99)]),
        mem_case("edge writes only (empty output)", [(1, 1, 1), (1, 2, 2), (1, 99, -99)]),
        mem_case("edge write zero over value", [(1, 7, 9), (1, 7, 0), (0, 7)]),
        mem_case("edge longest stream 1000 tokens", _mem_longest(rng)),
    ]
    while len(cases) < count:
        ops = _mem_random_ops(rng, rng.randint(2, 1000))
        cases.append(mem_case(f"random #{len(cases)} ({sum(len(o) for o in ops)} tokens)", ops))
    return cases


def _mat(rng, rows, cols, lo=-99, hi=99):
    return [rng.randint(lo, hi) for _ in range(rows * cols)]


def _identity(n):
    return [1 if i == j else 0 for i in range(n) for j in range(n)]


def _gen_matmul(rng: random.Random, count: int) -> list[dict]:
    zero_rows = _mat(rng, 4, 3)
    zero_rows[3:6] = [0, 0, 0]
    cases = [
        mat_case("edge 2x2x2", 2, 2, 2, _mat(rng, 2, 2), _mat(rng, 2, 2)),
        mat_case("edge 16x16x16 all 99", 16, 16, 16, [99] * 256, [99] * 256),
        mat_case("edge 16x16x16 mixed signs", 16, 16, 16, _mat(rng, 16, 16), _mat(rng, 16, 16)),
        mat_case("edge 2x16x3", 2, 16, 3, _mat(rng, 2, 16), _mat(rng, 16, 3)),
        mat_case("edge 16x2x16", 16, 2, 16, _mat(rng, 16, 2), _mat(rng, 2, 16)),
        mat_case("edge zero row", 4, 3, 5, zero_rows, _mat(rng, 3, 5)),
        mat_case("edge identity 5", 5, 5, 5, _mat(rng, 5, 5), _identity(5)),
        mat_case("edge 16x16x16 all -99 by 99", 16, 16, 16, [-99] * 256, [99] * 256),
    ]
    while len(cases) < count:
        n, m, k = rng.randint(2, 16), rng.randint(2, 16), rng.randint(2, 16)
        cases.append(mat_case(f"random #{len(cases)} {n}x{m}x{k}", n, m, k, _mat(rng, n, m), _mat(rng, m, k)))
    return cases


GENERATORS = {
    "triangle": _gen_triangle,
    "reverse-a-list": _gen_reverse,
    "memory": _gen_memory,
    "matmul": _gen_matmul,
}


def generate(task: str, seed: int, count: int) -> dict:
    if task not in GENERATORS:
        raise KeyError(f"unknown task {task!r}; choose from {list(GENERATORS)}")
    rng = random.Random(f"{task}:{seed}")
    return {task: GENERATORS[task](rng, count)}


def check_case(task: str, case: dict) -> bool:
    """Recompute a case's expected output with the reference solution."""
    if task == "triangle":
        return all(r["out"] == triangle(r["in"][0]) for r in case["rounds"])
    if task == "reverse-a-list":
        return all(r["out"] == reverse_round(r["in"][1:]) and r["in"][0] == len(r["in"]) - 1 for r in case["rounds"])
    if task == "memory":
        # One 100-cell state per case; each round's reads must be that round's output.
        cells = [0] * 100
        for r in case["rounds"]:
            if r["out"] != memory(r["in"], cells):
                return False
        return True
    if task == "matmul":
        r = case["rounds"][0]["in"]
        n, m, k = r[:3]
        a, b = r[3 : 3 + n * m], r[3 + n * m : 3 + n * m + m * k]
        return case["rounds"][0]["out"] == matmul(n, m, k, a, b)
    raise KeyError(task)
