"""One test per instruction in language.md §3, with the edge cases written there."""

import unittest

from helpers import B, man, one_row, run

INT_MAX = (1 << 63) - 1
INT_MIN = -(1 << 63)


def regs(code: str):
    m = run(one_row(code))
    assert m.stop is not None and m.stop.kind == "halted", (code, m.stop)
    x = man(m)
    return x.A, x.B, x.BP


class TestFirstBoard(unittest.TestCase):
    def test_at_4_h(self):
        m = run(one_row("@4H"))
        x = man(m)
        self.assertEqual((x.A, x.status), (4, "halted"))
        self.assertEqual(m.output, [])
        self.assertEqual(m.tick, 3)
        self.assertEqual(m.stop.reason, "halted")

    def test_guide_board_turns(self):
        # the HTML guide's room: @4v / H< ; walks right, down, left, halts on H
        m = run(B("+---+", "|@4v|", "| H<|", "+---+"))
        x = man(m)
        self.assertEqual((x.r, x.c, x.A, x.status), (2, 2, 4, "halted"))


class TestRegisters(unittest.TestCase):
    def test_digits(self):
        for d in range(10):
            self.assertEqual(regs(f"@{d}H")[0], d)

    def test_M_copies_A_to_B(self):
        self.assertEqual(regs("@7MH")[:2], (7, 7))

    def test_W_swaps(self):
        self.assertEqual(regs("@7M3WH")[:2], (7, 3))

    def test_add_sub_mul(self):
        self.assertEqual(regs("@3M4+H")[0], 7)  # A=4, B=3
        self.assertEqual(regs("@3M4-H")[0], 1)
        self.assertEqual(regs("@3M4*H")[0], 12)

    def test_N_negates(self):
        self.assertEqual(regs("@7NH")[0], -7)

    def test_div_floored_with_remainder(self):
        self.assertEqual(regs("@2M7/H")[:2], (3, 1))  # 7 / 2
        self.assertEqual(regs("@7NM2W/H")[:2], (-4, 1))  # -7 / 2 -> -4 rem 1
        self.assertEqual(regs("@2NM7/H")[:2], (-4, -1))  # 7 / -2 -> -4 rem -1
        self.assertEqual(regs("@2NM7N/H")[:2], (3, -1))  # -7 / -2 -> 3 rem -1

    def test_div_by_zero(self):
        self.assertEqual(regs("@0M7/H")[:2], (0, 7))  # A=0, B keeps the dividend
        self.assertEqual(regs("@0M7N/H")[:2], (0, -7))

    def test_mod_sign_of_B(self):
        self.assertEqual(regs("@2M7N%H")[0], 1)  # -7 mod 2 = 1
        self.assertEqual(regs("@2NM7%H")[0], -1)  # 7 mod -2 = -1
        self.assertEqual(regs("@3M8%H")[0], 2)

    def test_mod_by_zero(self):
        self.assertEqual(regs("@0M7%H")[0], 0)

    def test_bitwise(self):
        self.assertEqual(regs("@3M6&H")[0], 2)
        self.assertEqual(regs("@3M6|H")[0], 7)
        self.assertEqual(regs("@3M6~H")[0], 5)
        self.assertEqual(regs("@1M1N&H")[0], 1)  # -1 & 1, two's complement

    def test_shift_left(self):
        self.assertEqual(regs("@3M1{H")[0], 8)
        self.assertEqual(regs("@`63`M1{H")[0], INT_MIN)  # into the sign bit, wraps
        self.assertEqual(regs("@`64`M1{H")[0], 0)  # B outside 0..63
        self.assertEqual(regs("@1NM1{H")[0], 0)  # B < 0

    def test_shift_right_arithmetic(self):
        self.assertEqual(regs("@1M8}H")[0], 4)
        self.assertEqual(regs("@1M5N}H")[0], -3)  # arithmetic floor
        self.assertEqual(regs("@1NM8}H")[0], 0)  # B < 0 gives 0
        self.assertEqual(regs("@`100`M5N}H")[0], -1)  # B > 63 sign-fills
        self.assertEqual(regs("@`100`M5}H")[0], 0)

    def test_wraparound(self):
        self.assertEqual(regs("@1M`9223372036854775807`+H")[0], INT_MIN)
        self.assertEqual(regs("@1M`9223372036854775807`N-H")[0], INT_MIN)  # -MAX - 1
        self.assertEqual(regs("@2M`9223372036854775807`*H")[0], -2)

    def test_div_overflow_wraps(self):
        # INT_MIN / -1 = 2**63 wraps to INT_MIN, remainder 0
        # A = -MAX, B = -MAX; A = 1; swap; A = -MAX - 1 = MIN; make B = -1; divide
        a, b, _ = regs("@`9223372036854775807`NM1W-WNW/H")
        self.assertEqual((a, b), (INT_MIN, 0))

    def test_backpack(self):
        self.assertEqual(regs("@7bH")[2], 7)
        self.assertEqual(regs("@7bmmH")[2], 5)
        self.assertEqual(regs("@0bmH")[2], -1)  # m does not clamp
        self.assertEqual(regs("@7b]H")[2], 3)
        self.assertEqual(regs("@7Nb]H")[2], -4)  # arithmetic

    def test_noops(self):
        self.assertEqual(regs("@5. .H")[0], 5)


class TestTurns(unittest.TestCase):
    def test_arrows(self):
        m = run(B("+----+", "|@1v |", "|  2 |", "|  H |", "+----+"))
        x = man(m)
        self.assertEqual((x.r, x.c, x.A, x.d), (3, 3, 2, 1))

    def test_V_heads_south(self):
        m = run(B("+---+", "|@V |", "| H |", "+---+"))
        self.assertEqual((man(m).r, man(m).c), (2, 2))

    def test_X_positive_clockwise(self):
        m = run(B("+-----+", "|@1X  |", "|  H  |", "+-----+"))
        self.assertEqual((man(m).r, man(m).c, man(m).status), (2, 3, "halted"))

    def test_X_negative_counter_clockwise(self):
        m = run(B("+-----+", "|   H |", "|@1NX |", "+-----+"))
        self.assertEqual((man(m).r, man(m).c, man(m).status), (1, 4, "halted"))

    def test_X_zero_straight(self):
        m = run(one_row("@0X H"))
        self.assertEqual(man(m).c, 5)

    def test_d_and_a(self):
        m = run(B("+-----+", "|@1bd |", "|   H |", "+-----+"))  # BP>0: clockwise
        self.assertEqual((man(m).r, man(m).c), (2, 4))
        m = run(B("+-----+", "|   H |", "|@1ba |", "+-----+"))  # BP>0: counter-clockwise
        self.assertEqual((man(m).r, man(m).c), (1, 4))
        self.assertEqual(man(run(one_row("@0bd H"))).c, 6)  # BP=0: straight on to H
        self.assertEqual(man(run(one_row("@0ba H"))).c, 6)

    def test_x_always_turns(self):
        m = run(B("+-----+", "|@1bx |", "|   H |", "+-----+"))  # odd: clockwise
        self.assertEqual((man(m).r, man(m).c), (2, 4))
        m = run(B("+-----+", "|   H |", "|@2bx |", "+-----+"))  # even: counter-clockwise
        self.assertEqual((man(m).r, man(m).c), (1, 4))

    def test_turn_applies_before_this_ticks_move(self):
        m = run(B("+---+", "|@v |", "|   |", "+---+"), max_ticks=2)
        # tick 1: @ -> v; tick 2: v turns south and he moves down in the same tick
        self.assertEqual((man(m).r, man(m).c), (2, 2))


class TestErrors(unittest.TestCase):
    def test_bad_op(self):
        m = run(one_row("@Z"))
        self.assertEqual(m.stop.reason, "runtime-error:bad-op@2,3")
        self.assertEqual((m.stop.man, m.stop.glyph), (0, "Z"))

    def test_wall(self):
        m = run(B("+--+", "|@ |", "+--+"))
        self.assertEqual(m.stop.reason, "runtime-error:wall@2,4")
        self.assertEqual(m.stop.tick, 2)
        self.assertEqual((m.stop.man_row, m.stop.man_col), (1, 2))

    def test_at_is_noop_when_walked_over(self):
        m = run(B("+---+", "|>@v|", "|^5<|", "+---+"), max_ticks=20)
        self.assertIsNone(m.stop)
        self.assertEqual(man(m).A, 5)

    def test_io_glyphs_inside_a_normal_room_are_bad_ops(self):
        self.assertTrue(run(one_row("@I")).stop.reason.startswith("runtime-error:bad-op"))


if __name__ == "__main__":
    unittest.main()
