"""Harness rules and CLI exit statuses (runner-contract.md)."""

import contextlib
import io
import json
import os
import tempfile
import unittest

from helpers import B, ECHO, RUNNING_SUM, SPIN, one_row

from lm import cli, harness
from lm.parser import parse_board
from lm.reference import check_case, generate
from lm.trace import Recorder
from lm.viewer import render_html


def write(path, text):
    with open(path, "w") as fh:
        fh.write(text)


def case(*rounds, name="c"):
    return {"name": name, "rounds": [{"in": list(i), "out": list(o)} for i, o in rounds]}


class TestRunCase(unittest.TestCase):
    def test_pass_without_halting(self):
        res = harness.run_case(parse_board(ECHO), case(([1, 2], [1, 2])))
        self.assertTrue(res.passed, res.report())
        self.assertEqual(res.exit_code, 0)

    def test_state_carries_between_rounds(self):
        b = parse_board(RUNNING_SUM)
        res = harness.run_case(b, case(([1], [1]), ([2], [3]), ([10], [13])))
        self.assertTrue(res.passed, res.report())

    def test_fresh_machine_per_case(self):
        b = parse_board(RUNNING_SUM)
        first = harness.run_case(b, case(([5], [5])))
        second = harness.run_case(b, case(([5], [5])))
        self.assertTrue(first.passed and second.passed, second.report())

    def test_next_round_is_withheld(self):
        b = parse_board(ECHO)
        rec = Recorder(b)
        res = harness.run_case(b, case(([4], [4]), ([9], [9])), recorder=rec)
        self.assertTrue(res.passed)
        emitted_at = next(f["t"] for f in rec.frames if f["emitted"] >= 1)
        self.assertEqual(rec.rounds[0]["released"], 0)
        self.assertEqual(rec.rounds[1]["released"], emitted_at)
        # before round 2 was released, only round 1's value had been fed
        self.assertTrue(all(f["fed"] == 1 for f in rec.frames if f["t"] < emitted_at))

    def test_withheld_input_cannot_be_read_early(self):
        # a board that reads two values before writing anything would stall on round 1
        # if round 2's input were withheld; the harness must not leak it.
        b = parse_board(B(
            "+-+  +------+  +-+",
            "|I|>>|>rWrsv|>>|O|",
            "+-+  |^@   <|  +-+",
            "     +------+",
        ))
        res = harness.run_case(b, case(([1], [1]), ([2], [2])))
        self.assertFalse(res.passed)
        self.assertEqual(res.reason, "tick-cap")
        self.assertIsNotNone(res.stalled_since)
        self.assertEqual((res.round, res.actual), (1, []))

    def test_round_with_no_expected_output_releases_the_next(self):
        res = harness.run_case(parse_board(RUNNING_SUM), case(([1], []), ([2], [1, 3])))
        # round 1 expects nothing, so round 2's input is released at once: outputs 1, 3
        self.assertTrue(res.passed, res.report())

    def test_all_rounds_empty_passes_at_once(self):
        res = harness.run_case(parse_board(ECHO), case(([1, 2], [])))
        self.assertTrue(res.passed)
        self.assertEqual(res.tick, 0)

    def test_wrong_output(self):
        res = harness.run_case(parse_board(ECHO), case(([1], [1]), ([2, 3], [2, 4]), name="x"))
        self.assertEqual((res.reason, res.round, res.expected, res.actual, res.mismatch), ("wrong-output", 2, [2, 4], [2, 3], 1))
        self.assertEqual(res.exit_code, 1)
        text = res.report()
        for needle in ("FAIL", "x", "round       : 2 of 2", "expected    : [2, 4]", "actual      : [2, 3]", "index 1", "tick"):
            self.assertIn(needle, text)

    def test_ended_before_output(self):
        res = harness.run_case(parse_board(one_row("@4H")), case(([], [4])))
        self.assertEqual((res.reason, res.exit_code, res.tick), ("ended-before-output", 1, 3))

    def test_runtime_error(self):
        res = harness.run_case(parse_board(one_row("@Z")), case(([], [1])))
        self.assertEqual((res.reason, res.exit_code), ("runtime-error:bad-op@2,3", 3))
        self.assertIn("man #0", res.detail)
        self.assertIn("'Z'", res.detail)

    def test_tick_cap(self):
        res = harness.run_case(parse_board(SPIN), case(([], [1])), max_ticks=300)
        self.assertEqual((res.reason, res.exit_code, res.tick, res.stalled_since), ("tick-cap", 4, 300, None))

    def test_load_error(self):
        try:
            parse_board(one_row("@`1H"))
        except Exception as err:  # noqa: BLE001
            res = harness.run_case(err, case(([], [1])))
        self.assertEqual((res.reason, res.exit_code), ("load-error:unpaired-backtick@2,3", 2))

    def test_unsupported_display(self):
        res = harness.run_case(parse_board(B("+==+  +---+", ":  :  |@H |", "+==+  +---+")), case(([], [1])))
        self.assertEqual((res.reason, res.exit_code), ("unsupported:display", 5))


class TestCli(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        d = self.dir.name
        self.echo = os.path.join(d, "echo.man")
        self.spin = os.path.join(d, "spin.man")
        self.bad = os.path.join(d, "bad.man")
        self.at4h = os.path.join(d, "at4h.man")
        write(self.echo, ECHO)
        write(self.spin, SPIN)
        write(self.bad, one_row("@`1H"))
        write(self.at4h, one_row("@4H"))
        self.cases = os.path.join(d, "cases.json")
        write(self.cases, json.dumps({"reverse-a-list": [case(([1, 2], [1, 2]), name="ok"), case(([1], [2]), name="bad")]}))

    def cli(self, *argv):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = cli.main(list(argv))
        return code, buf.getvalue()

    def test_run(self):
        code, out = self.cli("run", self.echo, "--input", "3 -8 2")
        self.assertIn("output: 3 -8 2", out)
        self.assertIn("stop reason: tick-cap", out)  # the echo board never halts; it stalls
        self.assertEqual(code, 4)
        code, out = self.cli("run", self.at4h)
        self.assertEqual(code, 0)
        self.assertIn("output: (none)", out)
        self.assertIn("ticks: 3", out)

    def test_exit_codes(self):
        self.assertEqual(self.cli("run", self.bad)[0], 2)
        self.assertEqual(self.cli("run", self.spin, "--max-ticks", "100")[0], 4)
        self.assertEqual(self.cli("case", self.echo, "--task", "reverse-a-list", "--case", "ok", "--cases", self.cases)[0], 0)
        self.assertEqual(self.cli("case", self.echo, "--task", "reverse-a-list", "--case", "bad", "--cases", self.cases)[0], 1)
        self.assertEqual(self.cli("case", self.bad, "--task", "reverse-a-list", "--case", "ok", "--cases", self.cases)[0], 2)

    def test_cases_batch(self):
        report = os.path.join(self.dir.name, "r.md")
        code, out = self.cli("cases", self.echo, "--task", "reverse-a-list", "--cases", self.cases, "--report", report)
        self.assertEqual(code, 1)
        self.assertIn("PASS  reverse-a-list / ok", out)
        self.assertIn("FAIL  reverse-a-list / bad", out)
        self.assertIn("1/2 passed", out)
        self.assertIn("% of cap", out)
        self.assertTrue(os.path.exists(report))

    def test_gen_matches_reference(self):
        out = os.path.join(self.dir.name, "g.json")
        self.assertEqual(self.cli("gen", "--task", "memory", "--seed", "3", "--count", "12", "-o", out)[0], 0)
        with open(out) as fh:
            data = json.load(fh)
        self.assertEqual(len(data["memory"]), 12)
        self.assertTrue(all(check_case("memory", c) for c in data["memory"]))
        self.assertEqual(generate("memory", 3, 12), data)  # same seed, same cases

    def test_view_at4h(self):
        out = os.path.join(self.dir.name, "v.html")
        code, _ = self.cli("view", self.at4h, "--input", "", "-o", out)
        self.assertEqual(code, 0)
        with open(out) as fh:
            html = fh.read()
        self.assertIn("<!DOCTYPE html>", html)
        self.assertNotIn("http://", html.split("<script id=\"trace\"")[0].replace("http://www.w3.org", ""))
        payload = html.split('<script id="trace" type="application/json">')[1].split("</script>")[0]
        trace = json.loads(payload)
        frames = trace["frames"]
        self.assertEqual([f["t"] for f in frames], [0, 1, 2, 3])
        self.assertEqual([f["men"][0][4] for f in frames], [0, 0, 4, 4])  # A
        self.assertEqual([f["men"][0][2] for f in frames], [1, 2, 3, 3])  # column
        self.assertEqual(frames[-1]["men"][0][7], "halted")
        self.assertEqual(frames[-1]["stop"], "halted")
        self.assertEqual(trace["outputs"], [])

    def test_view_case_marks_rounds(self):
        out = os.path.join(self.dir.name, "v.html")
        code, _ = self.cli("view", self.echo, "--task", "reverse-a-list", "--case", "ok", "--cases", self.cases, "-o", out)
        self.assertEqual(code, 0)

    def test_big_values_survive_json(self):
        b = parse_board(one_row("@`9223372036854775807`H"))
        rec = Recorder(b)
        harness.run_free(b, [], recorder=rec)
        html = render_html(rec.to_json(), "t")
        self.assertIn('"9223372036854775807"', html)


class TestMemoryReferenceCheck(unittest.TestCase):
    """Review finding 11: each round's reads are compared with that round's output."""

    def test_output_in_the_wrong_round_is_rejected(self):
        # Both rounds read an untouched cell, so each round must output [0].
        misplaced = case(([0, 10], []), ([0, 20], [0, 0]))
        self.assertFalse(check_case("memory", misplaced))
        self.assertTrue(check_case("memory", case(([0, 10], [0]), ([0, 20], [0]))))

    def test_cells_carry_across_rounds(self):
        self.assertTrue(check_case("memory", case(([1, 5, 42], []), ([0, 5], [42]))))
        self.assertFalse(check_case("memory", case(([1, 5, 42], []), ([0, 5], [0]))))

    def test_public_memory_cases_still_check(self):
        path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "littleman-public-cases.json")
        cases = harness.load_cases(path, "memory")
        self.assertTrue(cases)
        self.assertTrue(all(check_case("memory", c) for c in cases))


if __name__ == "__main__":
    unittest.main()
