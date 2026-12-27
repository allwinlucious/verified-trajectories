"""What the job slower of rattle.yml refuses: judge() and verdict() of tools/library_speed.py."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import library_speed  # noqa: E402


def side(instructions=1000, ns=(100, 101, 140), answers=("a", "b"), all_refused=False):
    return {"instructions": instructions, "ns": list(ns), "answers": list(answers), "all_refused": all_refused}


class Slower(unittest.TestCase):
    def test_instructions(self):
        self.assertIsNone(library_speed.judge(side(), side(1020)))
        self.assertIsNone(library_speed.judge(side(), side(500)))
        self.assertEqual(library_speed.judge(side(), side(1021)), "more instructions")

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


if __name__ == "__main__":
    unittest.main()
