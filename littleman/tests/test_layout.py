"""Room layout and spawn placement (language.md §1). Review finding 6."""

import unittest

from helpers import B, run

from lm.parser import LoadError, parse_board


class TestRoomLayout(unittest.TestCase):
    def assertLoadError(self, text, reason):
        with self.assertRaises(LoadError) as ctx:
            parse_board(text)
        self.assertEqual(ctx.exception.reason, reason, str(ctx.exception))

    def test_nested_room_is_a_load_error(self):
        # the review's nested.man: it used to run and halt at tick 2
        self.assertLoadError(
            B(
                "+---------+",
                "|@H       |",
                "|  +---+  |",
                "|  |   |  |",
                "|  +---+  |",
                "+---------+",
            ),
            "load-error:nested-room@3,4",
        )

    def test_rooms_sharing_a_wall_overlap(self):
        # the second room's corners and left wall are the first room's right wall
        self.assertLoadError(B("+--+--+", "|@H|@H|", "+--+--+"), "load-error:overlapping-rooms@1,4")

    def test_touching_rooms_with_their_own_walls_are_fine(self):
        b = parse_board(B("+---++---+", "|@H ||@H |", "+---++---+"))
        self.assertEqual((len(b.rooms), len(b.spawns)), (2, 2))

    def test_plus_instructions_inside_a_room_are_not_rooms(self):
        # `+` `-` `|` are instructions; only a closed rectangle counts as a room
        m = run(B("+-------+", "|@1M+-|H|", "|  +-   |", "+-------+"))
        self.assertEqual(m.stop.reason, "halted")

    def test_spawn_outside_every_room(self):
        # the review's runner_edges.py: a lone `@` used to halt at tick 1 with no men
        self.assertLoadError(B("@"), "load-error:spawn-outside-room@1,1")
        self.assertLoadError(B("+--+", "|@H|", "+--+ @"), "load-error:spawn-outside-room@3,6")


if __name__ == "__main__":
    unittest.main()
