"""Tests for scripts/runlog.py. Run: python3 -m unittest discover -s plugins/littleman-loop/tests"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "runlog.py"


class RunlogTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.project = self.root / "littleman"
        self.project.mkdir()
        (self.project / "littleman-public-cases.json").write_text("{}")
        (self.project / "brief.md").write_text("Reverse a list.\n")
        (self.project / "board.man").write_text("+---+\n|@4H|\n+---+\n")

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *args, stdin=None, cwd=None):
        env = dict(os.environ, CLAUDE_PLUGIN_ROOT=str(SCRIPT.parents[1]))
        return subprocess.run([sys.executable, str(SCRIPT), *args], input=stdin, text=True,
                              capture_output=True, cwd=cwd or self.project, env=env)

    def hook(self, payload, cwd=None):
        payload.setdefault("cwd", str(cwd or self.project))
        payload.setdefault("session_id", "abcdef123456")
        return self.run_cli("hook", stdin=json.dumps(payload), cwd=cwd)

    def events(self, task):
        log = self.project / "runs" / task / "events.jsonl"
        return [json.loads(line) for line in log.read_text().splitlines()]

    def test_full_task_flow(self):
        self.assertEqual(self.run_cli("start", "Reverse a List", "--brief", "brief.md",
                                      "--goal", "all cases pass").returncode, 0)
        self.assertEqual((self.project / "runs" / "CURRENT").read_text().strip(), "reverse-a-list")
        self.hook({"hook_event_name": "UserPromptSubmit", "prompt": "use the 2-pipe idea"})
        self.hook({"hook_event_name": "PreToolUse", "tool_name": "Bash",
                   "tool_input": {"command": "uv run lm cases boards/reverse.man"}})
        self.hook({"hook_event_name": "PostToolUse", "tool_name": "Bash",
                   "tool_input": {"command": "uv run lm cases boards/reverse.man"},
                   "tool_response": {"stdout": "FAIL case 2 round 2", "stderr": "", "exit_code": 1}})
        self.run_cli("phase", "check", "--note", "public cases")
        ok = self.run_cli("verify", "--board", "board.man", "--label", "public cases",
                          "--", sys.executable, "-c", "print('8/8 passed')")
        self.assertEqual(ok.returncode, 0)
        bad = self.run_cli("verify", "--board", "board.man", "--label", "held-out",
                           "--", sys.executable, "-c", "import sys; print('1 failed'); sys.exit(3)")
        self.assertEqual(bad.returncode, 3, "verify must pass the check's exit status through")
        self.run_cli("decision", "--choice", "revise the round reset", "--because",
                     "round 2 failed only after round 1", "--evidence", "E4,V2")
        self.run_cli("human", "--kind", "hint", "--text", "try the 2-pipe idea")
        self.assertEqual(self.run_cli("finish", "--verdict", "accepted", "--summary", "done").returncode, 0)

        events = self.events("reverse-a-list")
        kinds = [e["kind"] for e in events]
        self.assertEqual(kinds, ["task_start", "human_prompt", "tool_start", "tool", "phase",
                                 "verify", "verify", "decision", "human", "finish"])
        self.assertEqual([e["id"] for e in events], [f"E{i}" for i in range(1, 11)])
        self.assertEqual(events[3]["exit_code"], 1)
        self.assertEqual(events[6]["exit_code"], 3)
        self.assertEqual(events[0]["plugin"]["name"], "littleman-loop")
        sha = events[5]["board_sha"]
        self.assertTrue((self.project / "runs" / "reverse-a-list" / "boards" / f"{sha[:12]}.man").exists())
        self.assertIn("8/8 passed", (self.project / "runs/reverse-a-list/verify/V1.txt").read_text())
        trace = (self.project / "runs/reverse-a-list/TRACE.md").read_text()
        self.assertIn("D1 · revise the round reset", trace)
        self.assertIn("Evidence `V2`: V2 held-out: exit 3", trace)
        self.assertIn("HUMAN hint", trace)
        self.assertFalse((self.project / "runs" / "CURRENT").exists())

    def test_failed_command_is_logged(self):
        self.run_cli("start", "triangle", "--brief", "brief.md")
        self.hook({"hook_event_name": "PostToolUseFailure", "tool_name": "Bash",
                   "tool_input": {"command": "uv run lm cases boards/triangle.man --task triangle"},
                   "error": "Exit code 1\nFAIL case 'four' round 1: expected [10], got [6]"})
        self.hook({"hook_event_name": "PostToolUse", "tool_name": "Bash",
                   "tool_input": {"command": "ls"}, "tool_response": {"stdout": "boards", "stderr": ""}})
        failed, ok = self.events("triangle")[-2:]
        self.assertTrue(failed["failed"])
        self.assertEqual(failed["exit_code"], 1)
        self.assertIn("expected [10]", failed["error"])
        self.assertEqual(ok["exit_code"], 0)
        status = (self.project / "runs/triangle/STATUS.md").read_text()
        self.assertIn("→ exit 1", status)

    def test_start_copies_the_invoking_prompt(self):
        self.hook({"hook_event_name": "SessionStart", "source": "startup"})
        self.hook({"hook_event_name": "UserPromptSubmit", "prompt": "/littleman-loop:workflow memory"})
        self.run_cli("start", "memory", "--brief", "brief.md")
        kinds = [e["kind"] for e in self.events("memory")]
        self.assertEqual(kinds, ["session_start", "human_prompt", "task_start"])
        self.assertEqual(self.events("memory")[1]["orig"], "_unassigned/E2")
        self.run_cli("finish", "--verdict", "accepted", "--summary", "ok")
        self.assertIn("/littleman-loop:workflow memory", (self.project / "runs/memory/TRACE.md").read_text())
        self.hook({"hook_event_name": "UserPromptSubmit", "prompt": "/littleman-loop:workflow matmul"})
        self.run_cli("start", "matmul", "--brief", "brief.md")
        texts = [e.get("text") for e in self.events("matmul") if e["kind"] == "human_prompt"]
        self.assertEqual(texts, ["/littleman-loop:workflow matmul"], "earlier prompts must not be copied twice")

    def test_long_command_shows_its_start(self):
        self.run_cli("start", "triangle", "--brief", "brief.md")
        command = "uv run lm cases boards/triangle.man --task triangle " + "x" * 300
        self.hook({"hook_event_name": "PostToolUse", "tool_name": "Bash",
                   "tool_input": {"command": command}, "tool_response": {"stdout": ""}})
        status = (self.project / "runs/triangle/STATUS.md").read_text()
        self.assertIn("ran `uv run lm cases boards/triangle.man", status)

    def test_agent_observation_is_not_a_human_intervention(self):
        self.run_cli("start", "runner", "--brief", "brief.md")
        self.run_cli("observe", "--source", "contest editor (in-app browser)",
                     "--text", "pipe-timing out [7] at tick 6")
        self.run_cli("decision", "--choice", "accept", "--because", "editor matches", "--evidence", "E2")
        self.run_cli("finish", "--verdict", "accepted", "--summary", "ok")
        trace = (self.project / "runs/runner/TRACE.md").read_text()
        humans = trace.split("## Human interventions")[1].split("## Timeline")[0]
        self.assertIn("**Zero** human messages", humans)
        self.assertIn("Evidence `E2`: OBSERVED by the agent via contest editor", trace)

    def test_launch_brief_and_subagent_report_are_not_human(self):
        launch = ("<system-reminder>\nLinked sessions now ...\n</system-reminder>\n\n"
                  "Background (from the session that started this one):\nFollow the workflow.\n\n"
                  "/littleman-loop:workflow triangle")
        report = ('<agent-message from="abc">\n[Subagent hand-back] model output\n'
                  '  VERDICT: NO BREAK FOUND\n</agent-message>')
        self.hook({"hook_event_name": "SessionStart", "source": "startup"})
        self.hook({"hook_event_name": "UserPromptSubmit", "prompt": launch})
        self.run_cli("start", "triangle", "--brief", "brief.md")
        self.hook({"hook_event_name": "UserPromptSubmit", "prompt": report})
        self.hook({"hook_event_name": "UserPromptSubmit", "prompt": "please also try n = 1000"})
        self.run_cli("finish", "--verdict", "accepted", "--summary", "ok")
        trace = (self.project / "runs/triangle/TRACE.md").read_text()
        humans = trace.split("## Human interventions")[1].split("## Timeline")[0]
        self.assertIn("Launch:", humans)
        self.assertIn("/littleman-loop:workflow triangle", humans)
        self.assertIn("HUMAN: please also try n = 1000", humans)
        self.assertNotIn("VERDICT", humans)
        self.assertIn("SUBAGENT REPORT (not a human)", trace)
        status = (self.project / "runs/triangle/STATUS.md").read_text()
        self.assertIn("human messages: 1", status)

    def test_overlapping_verify_runs_get_distinct_ids(self):
        import subprocess, sys, time
        self.run_cli("start", "matmul", "--brief", "brief.md")
        board = self.project / "b.man"
        board.write_text("@\n")
        script = Path(__file__).resolve().parents[1] / "scripts" / "runlog.py"
        slow = subprocess.Popen([sys.executable, str(script), "verify", "--board", str(board),
                                 "--label", "slow", "--", sys.executable, "-c", "import time; time.sleep(1.5)"],
                                cwd=self.project, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        time.sleep(0.5)
        self.run_cli("verify", "--board", str(board), "--label", "fast", "--", sys.executable, "-c", "pass")
        slow.communicate(timeout=30)
        ids = sorted(f.name for f in (self.project / "runs/matmul/verify").iterdir())
        self.assertEqual(ids, ["V1.txt", "V2.txt"])

    def test_second_start_of_a_task_gets_its_own_run_folder(self):
        self.run_cli("start", "memory", "--brief", "brief.md")
        self.run_cli("finish", "--verdict", "accepted", "--summary", "first run")
        self.run_cli("start", "memory", "--brief", "brief.md")
        self.run_cli("finish", "--verdict", "abandoned", "--summary", "replay")
        first = (self.project / "runs/memory/TRACE.md").read_text()
        second = (self.project / "runs/memory-run2/TRACE.md").read_text()
        self.assertIn("**Verdict: accepted** — first run", first)
        self.assertIn("**Verdict: abandoned** — replay", second)

    def test_prelude_only_copies_the_launching_session(self):
        self.hook({"hook_event_name": "SessionStart", "source": "startup", "session_id": "old"})
        self.hook({"hook_event_name": "UserPromptSubmit", "prompt": "old work", "session_id": "old"})
        self.hook({"hook_event_name": "SessionStart", "source": "startup", "session_id": "new"})
        self.hook({"hook_event_name": "UserPromptSubmit", "prompt": "old again", "session_id": "old"})
        self.hook({"hook_event_name": "UserPromptSubmit", "prompt": "new launch", "session_id": "new"})
        self.run_cli("start", "memory", "--brief", "brief.md")
        log = (self.project / "runs/memory/events.jsonl").read_text()
        self.assertIn("new launch", log)
        self.assertNotIn("old again", log)

    def test_verify_command_keeps_argument_boundaries(self):
        import sys
        self.run_cli("start", "matmul", "--brief", "brief.md")
        board = self.project / "b.man"
        board.write_text("@\n")
        self.run_cli("verify", "--board", str(board), "--label", "q", "--",
                     sys.executable, "-c", "print('2x2 warm up')")
        event = [json.loads(l) for l in (self.project / "runs/matmul/events.jsonl").read_text().splitlines()][-1]
        self.assertEqual(event["argv"][-1], "print('2x2 warm up')")
        self.assertIn("'print('\"'\"'2x2 warm up'\"'\"')'", event["command"])

    def test_status_shows_waiting(self):
        self.run_cli("start", "memory", "--brief", "brief.md")
        self.hook({"hook_event_name": "PreToolUse", "tool_name": "Bash",
                   "tool_input": {"command": "uv run lm run boards/memory.man"}})
        status = (self.project / "runs/memory/STATUS.md").read_text()
        self.assertIn("Waiting for: the command to finish", status)
        self.run_cli("wait", "Nazar to step conformance/pipe-shift.man in the contest editor")
        status = (self.project / "runs/memory/STATUS.md").read_text()
        self.assertIn("Waiting for: Nazar to step", status)

    def test_board_edit_records_hash(self):
        self.run_cli("start", "triangle", "--brief", "brief.md")
        self.hook({"hook_event_name": "PostToolUse", "tool_name": "Write",
                   "tool_input": {"file_path": str(self.project / "board.man")}, "tool_response": {}})
        event = self.events("triangle")[-1]
        self.assertEqual(event["path"], "littleman/board.man")
        self.assertEqual(len(event["board_sha"]), 64)

    def test_events_without_task_go_to_unassigned(self):
        self.hook({"hook_event_name": "Stop"})
        self.assertEqual(self.events("_unassigned")[0]["kind"], "turn_end")

    def test_hook_from_repo_root_finds_littleman(self):
        self.hook({"hook_event_name": "Stop"}, cwd=self.root)
        self.assertTrue((self.project / "runs" / "_unassigned" / "events.jsonl").exists())

    def test_hook_is_silent_outside_a_project(self):
        with tempfile.TemporaryDirectory() as other:
            result = self.hook({"hook_event_name": "Stop"}, cwd=Path(other))
            self.assertEqual(result.returncode, 0)
            self.assertEqual(result.stdout, "")
            self.assertFalse(any(Path(other).iterdir()))

    def test_hook_never_fails_on_bad_input(self):
        result = self.run_cli("hook", stdin="not json")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()
