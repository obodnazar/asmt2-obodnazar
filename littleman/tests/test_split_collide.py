"""Split (§6), touching men, end of run and the display room (§8, §9)."""

import unittest

from helpers import B, machine, one_row, run

import lm.machine as machine_mod
from lm.machine import Man, UnsupportedFeature
from lm.parser import LoadError, parse_board

SPLIT = B(
    "+---+",
    "| H |",
    "|@Y |",
    "| H |",
    "+---+",
)


class TestSplit(unittest.TestCase):
    def test_textbook_split(self):
        m = machine(SPLIT)
        m.step()  # @ -> Y
        m.step()  # Y: copies born, original gone; copies do not move this tick
        alive = [x for x in m.men if x.status != "dead"]
        self.assertEqual([(x.id, x.r, x.c, x.d) for x in alive], [(0, 3, 2, 1), (1, 1, 2, 3)])
        self.assertEqual(m.live, 2)
        m.step()  # each copy executes the H it was born on
        self.assertTrue(m.ended)
        self.assertEqual((m.stop.reason, m.tick), ("halted", 3))

    def test_copies_carry_registers(self):
        m = run(B("+----+", "|  H |", "|@7Y |", "|  H |", "+----+"))
        self.assertTrue(all(x.A == 7 for x in m.men if x.status != "dead"))

    def test_right_copy_takes_original_place_left_copy_is_newest(self):
        m = machine(SPLIT)
        m.men.append(Man(m._new_id(), 3, 1, 0, m.men[0].room))  # a later man, id 1
        m.live += 1
        # keep the extra man out of the way: it sits on a space and walks into H at (3,2)
        m.step()
        m.step()
        ids = [x.id for x in m.men if x.status != "dead"]
        self.assertEqual(ids[0], 0)  # right copy (south) took the original's slot
        self.assertEqual(ids[-1], 2)  # left copy is the newest man

    def test_birth_on_another_man_kills_both(self):
        m = machine(SPLIT)
        other = Man(m._new_id(), 1, 2, 0, m.men[0].room)
        m.men.append(other)
        m.live += 1
        m.step()  # the extra man runs the H at (1,2) and halts there
        self.assertEqual(other.status, "halted")
        m.step()  # split: the north copy is born on the halted man
        north = [x for x in m.men if x.status != "dead" and x.r == 1 and x is not other][0]
        self.assertEqual(north.status, "halted")
        self.assertEqual(other.status, "halted")

    def test_wall_on_birth_cell(self):
        m = run(one_row("@YH"))
        # both birth cells are walls; the right-hand one (south of an east-facing man) is checked first
        self.assertEqual(m.stop.reason, "runtime-error:wall@3,3")

    def test_too_many_men(self):
        old = machine_mod.MAX_MEN
        machine_mod.MAX_MEN = 1
        try:
            m = run(SPLIT)
            self.assertTrue(m.stop.reason.startswith("runtime-error:too-many-men"))
        finally:
            machine_mod.MAX_MEN = old


class TestStartupMenLimit(unittest.TestCase):
    """Review finding 10: the live-men limit also holds for the men spawned at the start."""

    @staticmethod
    def rooms(count):
        # `count` separate one-man rooms, 256 per strip, in reading order
        lines = []
        for first in range(0, count, 256):
            n = min(256, count - first)
            lines += [" ".join([row] * n) for row in ("+--+", "|@H|", "+--+")] + [""]
        return "\n".join(lines)

    def test_65536_men_load(self):
        self.assertEqual(len(parse_board(self.rooms(65536)).spawns), 65536)

    def test_65537_men_are_a_load_error_at_the_last_spawn(self):
        with self.assertRaises(LoadError) as ctx:
            parse_board(self.rooms(65537))
        # the 65,537th '@' is the first room of strip 257: file row 4*256 + 2, column 2
        self.assertEqual(ctx.exception.reason, "load-error:too-many-men@1026,2")


class TestTouching(unittest.TestCase):
    def test_same_cell(self):
        m = machine(one_row("@    "))
        m.men.append(Man(m._new_id(), 1, 5, 2, m.men[0].room))
        m.live += 1
        m.step()
        m.step()
        self.assertEqual([(x.c, x.status) for x in m.men], [(3, "halted"), (3, "halted")])
        self.assertTrue(m.ended)
        self.assertEqual(m.stop.reason, "halted")

    def test_swap(self):
        m = machine(one_row("@    "))
        m.men.append(Man(m._new_id(), 1, 2, 2, m.men[0].room))
        m.live += 1
        m.step()
        self.assertEqual([(x.c, x.status) for x in m.men], [(2, "halted"), (1, "halted")])

    def test_walking_into_a_halted_man(self):
        m = machine(one_row("@  H "))
        m.men.append(Man(m._new_id(), 1, 5, 2, m.men[0].room))
        m.live += 1
        for _ in range(5):
            m.step()
        self.assertEqual([x.status for x in m.men], ["halted", "halted"])


class TestEndOfRun(unittest.TestCase):
    def test_no_men(self):
        m = run(one_row("   "))
        self.assertEqual(m.stop.reason, "halted")

    def test_tick_cap_is_not_an_end(self):
        from helpers import SPIN

        m = run(SPIN, max_ticks=500)
        self.assertFalse(m.ended)
        self.assertFalse(m.stalled)
        self.assertEqual(m.tick, 500)

    def test_display_room_loads_but_is_unsupported(self):
        text = B("+==+  +---+", ":  :  |@H |", "+==+  +---+")
        b = parse_board(text)
        self.assertEqual(len(b.display_rooms), 1)
        with self.assertRaises(UnsupportedFeature):
            machine(text)


if __name__ == "__main__":
    unittest.main()
