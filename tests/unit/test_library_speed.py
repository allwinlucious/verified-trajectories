"""What the job slower of rattle.yml refuses: judge(), verdict() and guard() of tools/library_speed.py."""
import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import library_speed  # noqa: E402


def side(instructions=1000, ns=(100, 101, 140), answers=("a", "b"), all_refused=False):
    return {"instructions": instructions, "ns": list(ns), "answers": list(answers), "all_refused": all_refused}


class Record(unittest.TestCase):
    def test_rounds_stay_with_their_row(self):
        data = {"next_to_ruckig": [{"ns": [1, 2]}, {"ns": [3, 4]}],
                "c_library": [{"kinds": {"slow": {"cases": 1}, "rest": {"cases": 2}}, "attempt": 1}]}
        text = library_speed.record(data)
        self.assertEqual(json.loads(text), data)
        self.assertIn('{"ns":[1,2]},\n{"ns":[3,4]}', text)
        self.assertIn('"slow": {"cases":1},\n"rest": {"cases":2}', text)


class Slower(unittest.TestCase):
    def test_instructions(self):
        self.assertIsNone(library_speed.judge(side(), side(1020)))
        self.assertIsNone(library_speed.judge(side(), side(500)))
        self.assertEqual(library_speed.judge(side(), side(1021)), "more instructions")

    def test_a_limit_that_main_does_not_move(self):
        self.assertIsNone(library_speed.judge(side(5000), side(4000), 4000))
        self.assertEqual(library_speed.judge(side(5000), side(4001), 4000), "over the limit")
        for allowed in (False, True):
            self.assertEqual(library_speed.verdict([None, "over the limit"], allowed)[0], 1)

    def test_a_time_counts_only_if_every_round_is_slower(self):
        self.assertEqual(library_speed.judge(side(), side(ns=(141, 150, 160))), "more time")
        self.assertIsNone(library_speed.judge(side(), side(ns=(139, 150, 160))))
        self.assertIsNone(library_speed.judge(side(ns=(100, 101, 102)), side(ns=(124, 150, 160))))

    def test_other_answers_do_not_fail(self):
        self.assertIsNone(library_speed.judge(side(), side(answers=("a", "c"))))

    def test_nothing_measured_is_never_a_pass(self):
        for missing in (dict(instructions=0), dict(ns=()), dict(answers=()), dict(all_refused=True)):
            for pair in ((side(), side(**missing)), (side(**missing), side())):
                self.assertEqual(library_speed.judge(*pair), "not compared")
        for allowed in (False, True):
            self.assertEqual(library_speed.verdict([], allowed)[0], 1)
            self.assertEqual(library_speed.verdict([None, "not compared"], allowed)[0], 1)

    def test_only_the_label_lets_a_slower_library_pass(self):
        for fault in ("more instructions", "more time"):
            for allowed, code in ((False, 1), (True, 0)):
                got, sentence = library_speed.verdict([None, fault], allowed)
                self.assertEqual(got, code)
                self.assertIn("slower-on-purpose", sentence)
        self.assertEqual(library_speed.verdict([None, None], False)[0], 0)


class Guard(unittest.TestCase):
    """guard(MAIN, HERE), with a stand-in for the compiler, valgrind and the program that they run."""

    def compare(self, main, here, allowed=False):
        """The exit code and the table. Each side: its instructions per call, its refused calls of 10, and whether the tool builds."""
        with tempfile.TemporaryDirectory() as folder:
            about = {}
            for name, values in (("main", main), ("here", here)):
                (Path(folder) / name).mkdir()
                (Path(folder) / name / "libmotion.so").write_text(name)
                about[str((Path(folder) / name).resolve())] = {"instructions": 400, "refused": 0, "builds": True, **values}
            headers = {}

            def run(command, env=None, **_):
                if command[0] == "g++":
                    include = next(word[2:] for word in command if word.startswith("-I")).removesuffix("/include")
                    self.assertIn(f"{include}/libmotion.so", command)
                    self.assertEqual("-DOF_MAIN" in command, include.endswith("/main"))
                    headers[command[-1]] = include
                    return subprocess.CompletedProcess(command, not about[include]["builds"], "", "")
                counted = command[0] == "valgrind"
                library = env["LD_LIBRARY_PATH"]
                self.assertEqual(headers[command[4 if counted else 0]], library)
                it = about[library]
                out = {"calls": 10, "refused": it["refused"], "ns": [] if counted else [100.0], "answers": ["a"]}
                return subprocess.CompletedProcess(command, 0, json.dumps(out), f"Collected : {10 * it['instructions']}")

            text = io.StringIO()
            with mock.patch.object(library_speed.subprocess, "run", run), contextlib.redirect_stdout(text), \
                    contextlib.redirect_stderr(io.StringIO()):
                code = library_speed.guard([Path(folder) / "main", Path(folder) / "here"], allowed, 2, 1)
            return code, text.getvalue()

    def test_the_second_folder_is_the_one_that_may_not_be_slower(self):
        self.assertEqual(self.compare({}, {})[0], 0)
        code, text = self.compare({}, {"instructions": 440})
        self.assertEqual(code, 1)
        self.assertIn("| 400 | 440 | +10.00% |", text)
        self.assertIn("Slower than main in 58 of 58", text)
        self.assertEqual(self.compare({}, {"instructions": 440}, allowed=True)[0], 0)
        self.assertEqual(self.compare({"instructions": 440}, {})[0], 0)

    def test_plans_of_one_joint_have_a_limit_of_their_own(self):
        self.assertLessEqual(set(library_speed.MOST), {kind for kind, _ in library_speed.guarded()})
        code, text = self.compare({"instructions": 9000}, {"instructions": 9000}, allowed=True)
        self.assertEqual((code, text.count("**over the limit**")), (1, 8))

    def test_another_interface_needs_the_label(self):
        for allowed, wanted in ((False, 1), (True, 0)):
            code, text = self.compare({"builds": False}, {}, allowed)
            self.assertEqual(code, wanted)
            self.assertIn("Not compared: the interface differs", text)
            self.assertIn("slower-on-purpose", text)
            with self.assertRaises(SystemExit):
                self.compare({}, {"builds": False}, allowed)

    def test_newly_refused_calls_are_shown(self):
        code, text = self.compare({}, {"refused": 9, "instructions": 100})
        self.assertEqual(code, 0)
        self.assertIn("refused calls: 0 on main, 9 here", text)
        self.assertIn("refuse different numbers of calls", text)
        self.assertNotIn("refused", self.compare({"refused": 2}, {"refused": 2})[1])


if __name__ == "__main__":
    unittest.main()
