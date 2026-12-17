"""Pipes (language.md §4) and I/O rooms (§7)."""

import os
import unittest

from helpers import B, ECHO, PIPE_TIMING, machine, man, run

from lm.harness import run_free
from lm.machine import Machine, Man
from lm.parser import LoadError, parse_board


class TestPipeParsing(unittest.TestCase):
    def test_simple_pipe(self):
        b = parse_board(PIPE_TIMING)
        self.assertEqual(len(b.pipes), 1)
        p = b.pipes[0]
        self.assertEqual(p.cells, [(1, 6), (1, 7), (1, 8), (1, 9)])
        self.assertEqual((p.src_side, p.dst_side, p.role), ("E", "W", "output"))

    def test_bent_pipe(self):
        b = parse_board(B(
            "+---+",
            "|@ s|>-v",
            "+---+  |",
            "       v",
            "     +---+",
            "     | O |",  # not an output room (5 wide), just a room
            "     +---+",
        ))
        p = b.pipes[0]
        self.assertEqual(p.cells, [(1, 5), (1, 6), (1, 7), (2, 7), (3, 7)])
        self.assertEqual((p.src_side, p.dst_side), ("E", "N"))

    def assertLoadError(self, text, what):
        with self.assertRaises(LoadError) as ctx:
            parse_board(text)
        self.assertEqual(ctx.exception.what, what, str(ctx.exception))

    def test_wrong_body_glyph(self):
        self.assertLoadError(B("+-+    +-+", "| |>|->| |", "+-+    +-+"), "wrong-pipe-body-glyph")

    def test_arrow_against_flow(self):
        self.assertLoadError(B("+-+    +-+", "| |>-<>| |", "+-+    +-+"), "pipe-arrow-against-flow")

    def test_one_cell_pipe(self):
        self.assertLoadError(B("+-+ +-+", "| |>| |", "+-+ +-+"), "pipe-one-cell-long")

    def test_body_into_wall(self):
        self.assertLoadError(B("+-+   +-+", "| |>--| |", "+-+   +-+"), "pipe-body-into-wall")

    def test_broken_pipe(self):
        self.assertLoadError(B("+-+     +-+", "| |>- ->| |", "+-+     +-+"), "broken-pipe")


class TestCornerEndpoints(unittest.TestCase):
    """Review finding 3: ordinary rooms take pipes at their corners; displays do not."""

    def assertLoadError(self, text, reason):
        with self.assertRaises(LoadError) as ctx:
            parse_board(text)
        self.assertEqual(ctx.exception.reason, reason, str(ctx.exception))

    def test_corner_to_corner_carries_a_value(self):
        text = B(
            "+----+>-->+---------+",
            "|@7sH|    |@.....rH |",
            "+----+    +---------+",
        )
        p = parse_board(text).pipes[0]
        self.assertEqual(p.cells, [(0, 6), (0, 7), (0, 8), (0, 9)])
        self.assertEqual((p.src_side, p.dst_side), ("E", "W"))
        m = run(text)
        self.assertEqual(m.stop.reason, "halted")
        self.assertEqual(man(m, 1).A, 7)

    def test_review_fixtures_load(self):
        # corner-source.man used to lose its pipe, corner-dest.man failed with pipe-into-corner
        src = parse_board(B("+---+>->+---+", "|@1s|   |@rH|", "+---+   +---+"))
        self.assertEqual([(p.src_side, p.dst_side) for p in src.pipes], [("E", "W")])
        dst = parse_board(B("        +---+", "+---+   |@rH|", "|@1s|>->+---+", "+---+"))
        self.assertEqual([(p.src_side, p.dst_side) for p in dst.pipes], [("E", "W")])

    def test_u_turns_away_from_the_side_a_corner_pipe_enters(self):
        # The pipe arrives heading south at the lower room's top-left corner: it enters the
        # north side, so U turns the receiver south, onto the H below it.
        text = B(
            "+----+",
            "|@7sH|>-v",
            "+----+  v",
            "        +-----+",
            "        |@ U  |",
            "        |  H  |",
            "        +-----+",
        )
        self.assertEqual(parse_board(text).pipes[0].dst_side, "N")
        m = run(text)
        x = man(m, 1)
        self.assertEqual((m.stop.reason, x.A, x.r, x.c), ("halted", 7, 5, 11))

    def test_display_corners_still_reject_pipes(self):
        self.assertLoadError(
            B("+---+>-->+==+", "|@1s|    :  :", "+---+    +==+"), "load-error:pipe-into-display-corner@1,9"
        )
        self.assertLoadError(
            B("+==+>-->+---+", ":  :    |@rH|", "+==+    +---+"), "load-error:pipe-from-display-corner@1,5"
        )


class TestPipeTiming(unittest.TestCase):
    def test_send_moves_next_tick_and_flushes_after_halt(self):
        m = run(PIPE_TIMING)
        # t3 send into cell 0, t4 cell 1 (and the man halts), t5 cell 2, t6 cell 3 + emitted
        self.assertEqual(m.output, [7])
        self.assertEqual(m.tick, 6)
        self.assertEqual(m.stop.reason, "halted")

    def test_tick_by_tick(self):
        m = machine(PIPE_TIMING)
        seen = []
        while not m.ended:
            m.step()
            seen.append((m.tick, list(m.pipes[0]), list(m.output)))
        self.assertEqual(seen[2], (3, [7, None, None, None], []))
        self.assertEqual(seen[3], (4, [None, 7, None, None], []))
        self.assertEqual(seen[5], (6, [None, None, None, None], [7]))

    def test_full_run_advances_together(self):
        b = parse_board(B("+-+     +-+", "| |>--->|O|", "+-+     +-+"))
        m = Machine(b)
        m.pipes[0][:] = [1, 2, 3, 4]
        m.pipe_count[0] = 4
        m.step()  # nothing can shift; 4 is emitted
        self.assertEqual((m.pipes[0], m.output), ([1, 2, 3, None], [4]))
        m.step()  # the whole run moves one cell, then 3 is emitted
        self.assertEqual((m.pipes[0], m.output), ([None, 1, 2, None], [4, 3]))

    def test_consecutive_send_probe(self):
        # conformance/consecutive-send.man (review finding 2). The whole run advances together,
        # so the second value is emitted one tick after the first. A rule that moves a value
        # only into a cell free at the start of the tick would emit it at tick 7 instead.
        path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "conformance", "consecutive-send.man")
        with open(path) as fh:
            text = fh.read()
        self.assertEqual(text, B("+-----+   +-+", "|@1ssH|>->|O|", "+-----+   +-+"))
        res = run_free(parse_board(text), [])
        self.assertEqual((res.output, res.output_ticks, res.reason, res.tick), ([1, 1], [5, 6], "halted", 6))

    def test_capacity_and_blocking_on_send(self):
        m = run(B(
            "+----------+   +-+",
            "|@1s2s3s4sH|>->| |",
            "+----------+   +-+",
        ))
        x = man(m)
        self.assertTrue(m.stalled)
        self.assertEqual(m.pipes[0], [3, 2, 1])
        self.assertEqual((x.c, x.A, x.blocked, x.status), (9, 4, True, "running"))
        self.assertEqual(m.state()["men"][0]["status"], "blocked")

    def test_blocking_on_receive(self):
        m = run(B("+-+  +----+", "|I|>>|@r H|", "+-+  +----+"))
        self.assertTrue(m.stalled)
        self.assertTrue(man(m).blocked)
        self.assertEqual(man(m).c, 7)
        m.feed([5])
        while not m.ended and m.tick < 50:
            m.step()
        self.assertEqual((man(m).A, man(m).status), (5, "halted"))


# A room with two outgoing pipes: one on the east wall (attach cell (1,7)) and one on the
# south wall (attach cell (4,2)).
TWO_OUT = B(
    "+-----+    +-+",
    "|@7S H|>-->| |",
    "|     |    +-+",
    "+-----+",
    "  v",
    "  |",
    "  v",
    " +-+",
    " | |",
    " +-+",
)


class TestNearestPipe(unittest.TestCase):
    def nearest(self, r, c):
        m = machine(TWO_OUT)
        return m._nearest(Man(0, r, c, 0, m.men[0].room), True)

    def test_distance_decides(self):
        self.assertEqual(self.nearest(1, 1), 1)  # south pipe: 3+1=4 < east: 6
        self.assertEqual(self.nearest(1, 5), 0)  # east pipe: 2 < south: 6

    def test_tie_goes_to_reading_order(self):
        # (2,4): east |2-1|+|4-7| = 4, south |2-4|+|4-2| = 4 -> east (row 1 comes first)
        self.assertEqual(self.nearest(2, 4), 0)

    def test_no_pipe_side_is_an_error(self):
        # an `r` in a room that has only an outgoing pipe
        m = run(B("+----+   +-+", "|@r H|>->| |", "+----+   +-+"))
        self.assertEqual(m.stop.reason, "runtime-error:no-pipe@2,3")


class TestSendAllReceiveAny(unittest.TestCase):
    def test_S_is_all_or_nothing(self):
        m = machine(TWO_OUT)
        m.pipes[1][:] = [97, 98, 99]  # the south pipe is full and cannot shift
        m.pipe_count[1] = 3
        for _ in range(4):
            m.step()
        x = man(m)
        self.assertTrue(x.blocked)
        self.assertEqual(m.pipes[0], [None, None, None, None])  # the east pipe got nothing either
        m.pipes[1][:] = [None, None, None]
        m.pipe_count[1] = 0
        m.step()
        self.assertEqual((m.pipes[0][0], m.pipes[1][0]), (7, 7))

    def two_in(self, op, below):
        return B(
            "     +-+",
            "     | |",
            "     +-+",
            "      v",
            "      v",
            "+-+  +----+",
            f"| |>>|@{op}H |",
            f"+-+  |{below}|",
            "     +----+",
        )

    def prime(self, m, north=None, west=None):
        # pipe 0 is the north pipe (its first arrowhead comes first in reading order)
        if north is not None:
            m.pipes[0][-1] = north
            m.pipe_count[0] += 1
        if west is not None:
            m.pipes[1][-1] = west
            m.pipe_count[1] += 1

    def test_R_takes_reading_order_first(self):
        m = machine(self.two_in("R", "    "))
        self.assertEqual(m.board.pipes[0].dst_side, "N")
        self.prime(m, north=11, west=22)
        while not m.ended and m.tick < 20:
            m.step()
        self.assertEqual((man(m).A, man(m).status), (11, "halted"))
        self.assertEqual(m.pipes[1][-1], 22)

    def test_R_takes_whichever_is_ready(self):
        m = machine(self.two_in("R", "    "))
        self.prime(m, west=22)
        while not m.ended and m.tick < 20:
            m.step()
        self.assertEqual(man(m).A, 22)

    def test_U_turns_away_from_the_side(self):
        # value from the north pipe: he turns south onto the H below the U
        m = machine(B(
            "     +-+",
            "     | |",
            "     +-+",
            "      v",
            "      v",
            "+-+  +----+",
            "| |>>|@U  |",
            "+-+  | H  |",
            "     +----+",
        ))
        self.prime(m, north=11, west=22)
        while not m.ended and m.tick < 20:
            m.step()
        self.assertEqual((man(m).A, man(m).r, man(m).c, man(m).status), (11, 7, 7, "halted"))

    def test_U_from_west_heads_east(self):
        m = machine(self.two_in("U", "    "))
        self.prime(m, west=22)
        while not m.ended and m.tick < 20:
            m.step()
        self.assertEqual((man(m).A, man(m).d, man(m).status), (22, 0, "halted"))

    def test_q_counts_values_in_nearest_incoming_pipe(self):
        m = machine(B("+-+    +-----+", "| |>-->|@ qH |", "+-+    +-----+"))
        m.pipes[0][:] = [None, 5, None, 6]
        m.pipe_count[0] = 2
        while not m.ended and m.tick < 20:
            m.step()
        self.assertEqual(man(m).BP, 2)


class TestIORooms(unittest.TestCase):
    def test_echo(self):
        m = run(ECHO, [3, -4, 1000000])
        self.assertEqual(m.output, [3, -4, 1000000])
        self.assertTrue(m.stalled)

    def test_io_room_without_pipe_is_legal(self):
        text = B("+-+ +-+ +--+", "|I| |O| |@H|", "+-+ +-+ +--+")
        b = parse_board(text)
        self.assertEqual([r.kind for r in b.rooms], ["input", "output", "normal"])
        self.assertIsNone(b.input_pipe)
        self.assertEqual(run(text).stop.reason, "halted")

    def assertLoadError(self, text, what):
        with self.assertRaises(LoadError) as ctx:
            parse_board(text)
        self.assertEqual(ctx.exception.what, what, str(ctx.exception))

    def test_second_input_room(self):
        self.assertLoadError(B("+-+ +-+", "|I| |I|", "+-+ +-+"), "second-input-room")

    def test_second_output_room(self):
        self.assertLoadError(B("+-+ +-+", "|O| |O|", "+-+ +-+"), "second-output-room")

    def test_pipe_into_input_room(self):
        self.assertLoadError(B("+---+  +-+", "|@sH|>>|I|", "+---+  +-+"), "pipe-into-input-room")

    def test_pipe_out_of_output_room(self):
        self.assertLoadError(B("+-+  +---+", "|O|>>|@rH|", "+-+  +---+"), "pipe-out-of-output-room")

    def test_second_pipe_on_input_room(self):
        self.assertLoadError(B(
            "+-+  +---+",
            "|I|>>|@rH|",
            "+-+  +---+",
            " v",
            " v",
            "+---+",
            "|@rH|",
            "+---+",
        ), "second-pipe-on-input-room")

    def test_input_is_consumed_in_order(self):
        m = run(ECHO, [1, 2, 3, 4, 5, 6])
        self.assertEqual(m.output, [1, 2, 3, 4, 5, 6])
        self.assertEqual(m.consumed, 6)


if __name__ == "__main__":
    unittest.main()
