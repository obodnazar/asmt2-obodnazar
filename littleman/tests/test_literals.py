"""Numeric literals, language.md §5."""

import unittest

from helpers import B, man, one_row, run

from lm.parser import LoadError, parse_board


class TestLiterals(unittest.TestCase):
    def test_horizontal_east(self):
        self.assertEqual(man(run(one_row("@`123`H"))).A, 123)

    def test_reversed_when_walked_west(self):
        m = run(B("+-------+", "|@     v|", "|H`123`<|", "+-------+"))
        self.assertEqual((man(m).A, man(m).status), (321, "halted"))

    def test_spaces_are_ignored(self):
        self.assertEqual(man(run(one_row("@`1 2`H"))).A, 12)

    def test_vertical_south(self):
        m = run(B("+---+", "|@v |", "| ` |", "| 4 |", "| 2 |", "| ` |", "| H |", "+---+"))
        self.assertEqual(man(m).A, 42)

    def test_vertical_north_reads_upwards(self):
        m = run(B("+---+", "| H |", "| ` |", "| 4 |", "| 2 |", "| ` |", "|@^ |", "+---+"))
        self.assertEqual(man(m).A, 24)

    def test_inner_digits_and_opening_tick_are_noops_along_the_axis(self):
        # walking east through `57` must not leave A=5 or A=7 midway; A stays 9 until the closing tick
        m = run(one_row("@9`57`H"), max_ticks=4)  # tick 3 runs the opening tick, tick 4 the inner 5
        self.assertEqual(man(m).A, 9)
        m = run(one_row("@9`57`H"))
        self.assertEqual(man(m).A, 57)

    def test_digit_walked_across_a_literal_is_a_plain_load(self):
        # the man walks south over the `1` of a horizontal literal: ordinary one-digit load
        m = run(B("+-----+", "|@v   |", "|`1`  |", "| H   |", "+-----+"))
        # (1,2) v -> (2,2) is the digit 1 inside `1` walked vertically -> A=1 -> (3,2) H
        self.assertEqual((man(m).A, man(m).status), (1, "halted"))

    def test_tick_walked_across_its_axis_is_noop(self):
        m = run(B("+-----+", "|@5v  |", "| `3` |", "|  H  |", "+-----+"))
        # the man crosses the `3` literal's middle column vertically, digit 3 loads (not in a column literal)
        self.assertEqual(man(m).A, 3)
        m = run(B("+-----+", "|@5v  |", "| ` 3`|", "|  H  |", "+-----+"))
        # here he crosses a space inside the literal: A keeps 5
        self.assertEqual(man(m).A, 5)
        m = run(B("+-----+", "|@5 v |", "| ` 3`|", "|   H |", "+-----+"))
        # crossing the digit 3 vertically loads 3
        self.assertEqual(man(m).A, 3)
        m = run(B("+-----+", "|@5v  |", "|  `3`|", "|  H  |", "+-----+"))
        # crossing the opening tick of a horizontal literal vertically: no-op, A keeps 5
        self.assertEqual((man(m).A, man(m).status), (5, "halted"))

    def test_empty_literal_is_noop(self):
        self.assertEqual(man(run(one_row("@4``H"))).A, 4)

    def test_largest_literal_loads(self):
        self.assertEqual(man(run(one_row("@`9223372036854775807`H"))).A, (1 << 63) - 1)


class TestLiteralLoadErrors(unittest.TestCase):
    def assertLoadError(self, text, what):
        with self.assertRaises(LoadError) as ctx:
            parse_board(text)
        self.assertEqual(ctx.exception.what, what, str(ctx.exception))
        return ctx.exception

    def test_unpaired_backtick(self):
        err = self.assertLoadError(one_row("@`1H"), "unpaired-backtick")
        self.assertEqual(err.reason, "load-error:unpaired-backtick@2,3")

    def test_stacked_literals_pair_vertically_by_accident(self):
        # columns 1 and 3 each hold two ticks with a '>' between them: not a valid literal
        self.assertLoadError(B("+-----+", "|`1`  |", "|>v  @|", "|`2`  |", "+-----+"), "bad-literal-content")

    def test_stacked_literals_with_only_spaces_between_are_fine(self):
        parse_board(B("+-----+", "|`1`  |", "|    @|", "|`2`  |", "+-----+"))

    def test_too_large_either_way(self):
        self.assertLoadError(one_row("@`9223372036854775808`H"), "literal-too-large")
        # fine east, too large when read west
        self.assertLoadError(one_row("@`1000000000000000099`H"), "literal-too-large")

    def test_more_than_4300_zeros_load_as_zero(self):
        # Review finding 10: int() refuses strings over 4300 digits; zeros are not significant.
        m = run(one_row("@5`" + "0" * 4301 + "`H"), max_ticks=5000)
        self.assertEqual((man(m).A, man(m).status), (0, "halted"))

    def test_more_than_4300_digits_too_large_without_crashing(self):
        err = self.assertLoadError(one_row("@`1" + "0" * 4300 + "`H"), "literal-too-large")
        self.assertEqual(err.reason, "load-error:literal-too-large@2,3")
        # fits read east (leading zeros), too large read west
        self.assertLoadError(one_row("@`" + "0" * 4300 + "7`H"), "literal-too-large")

    def test_non_digit_inside(self):
        self.assertLoadError(one_row("@`1M2`H"), "bad-literal-content")


if __name__ == "__main__":
    unittest.main()
