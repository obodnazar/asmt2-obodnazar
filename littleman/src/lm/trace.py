"""Record Machine.state() tick by tick for the visualizer.

The recorder only copies what the Machine reports; it never computes any rule itself.
Protocol used by the drivers in harness.py:
    start(machine, rounds=None)   once, before anything is fed
    fed(values, round_index)      whenever the driver feeds input
    frame(machine)                at tick 0 and after every step()
"""

from __future__ import annotations

SAFE = 1 << 53


def j(v):
    """JSON-safe integer: JS numbers lose precision beyond 2**53, so big values become strings."""
    if v is None:
        return None
    return v if -SAFE <= v <= SAFE else str(v)


class Recorder:
    def __init__(self, board, max_frames: int = 20000):
        self.board = board
        self.max_frames = max_frames
        self.frames: list[dict] = []
        self.inputs: list[int] = []  # every value fed, in order
        self.rounds: list[dict] = []
        self.truncated = False
        self.result: dict = {}
        self.machine = None

    def start(self, m, rounds=None) -> None:
        self.machine = m
        for r in rounds or []:
            self.rounds.append({"in": [j(v) for v in r["in"]], "out": [j(v) for v in r["out"]], "released": None})

    def fed(self, values, round_index=None) -> None:
        self.inputs.extend(int(v) for v in values)
        tick = self.machine.tick if self.machine else 0
        if round_index is not None:
            self.rounds[round_index]["released"] = tick
        if self.frames and self.frames[-1]["t"] == tick:
            self.frames[-1]["fed"] = len(self.inputs)

    def frame(self, m) -> None:
        if len(self.frames) >= self.max_frames:
            self.truncated = True
            return
        st = m.state()
        pipes = {}
        for pid, vals in enumerate(st["pipes"]):
            filled = [[i, j(v)] for i, v in enumerate(vals) if v is not None]
            if filled:
                pipes[str(pid)] = filled
        self.frames.append({
            "t": st["tick"],
            "men": [[x["id"], x["r"], x["c"], x["dir"], j(x["A"]), j(x["B"]), j(x["BP"]), x["status"]]
                    for x in st["men"]],
            "pipes": pipes,
            "fed": len(self.inputs),
            "consumed": st["consumed"],
            "emitted": len(st["output"]),
            "stop": st["stop"],
        })

    def to_json(self) -> dict:
        b = self.board
        out = self.machine.output if self.machine else []
        walls = ["".join("w" if (r, c) in b.wall_of_cell else "." for c in range(b.width)) for r in range(b.height)]
        return {
            "grid": b.grid,
            "walls": walls,
            "pipes": [
                {"id": p.id, "cells": [list(c) for c in p.cells], "role": p.role,
                 "src": p.src_room, "dst": p.dst_room}
                for p in b.pipes
            ],
            "inputs": [j(v) for v in self.inputs],
            "outputs": [j(v) for v in out],
            "rounds": self.rounds,
            "frames": self.frames,
            "truncated": self.truncated,
            "result": self.result,
        }
