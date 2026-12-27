"""tests/checks/stop_accuracy.py counts a stop past any limit and refuses missing rows and wrong refusals."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checks"))
from common import INVALID
from stop_accuracy import answers, replay

STATE = (1.0, 0.0, 1.0, 1.0, 4.0)  # v0, a0, a_max, j, v_max: the least stop lasts 2 s
STOP = (1.0, -1.0, 0.0, 0.0, 1.0, 1.0, 0.0, 0.0, 0.0, 0.0)


def row(name, status, fields):
    return " ".join([name, status, *map(repr, fields)])


class StopAccuracy(unittest.TestCase):
    def kept(self, state, *phases):
        fields = [x for phase in phases for x in phase] + [0.0] * (10 - 2 * len(phases))
        return replay((state, fields))[2]

    def test_the_least_stop(self):
        self.assertEqual(replay((STATE, STOP)), (0.0, 0.0, True))

    def test_every_limit(self):
        self.assertTrue(self.kept(STATE, (1.0, -1.0), (0.0, 0.0), (1.0, 1.0)))
        # Each breaks only the named limit.
        self.assertFalse(self.kept(STATE, (0.5, -2.0), (0.5, 0.0), (0.5, 2.0)), "jerk")
        self.assertFalse(self.kept(STATE, (1.0, -1.0), (-0.5, 0.0), (1.0, 1.0)), "negative time")
        self.assertFalse(self.kept(STATE, (3.0, -1.0), (0.0, 0.0), (1.0, 1.0)), "acceleration")
        self.assertFalse(self.kept(STATE, (0.0, 0.0), (7.0, 0.0)), "duration")

    def test_velocity_inside_a_phase(self):
        # From 0.9 with acceleration 1, the velocity peaks at 1.4 after 1 s and is back at 0.9 after 2 s.
        self.assertFalse(self.kept((0.9, 1.0, 1.0, 1.0, 1.0), (2.0, -1.0)))
        self.assertTrue(self.kept((0.9, 1.0, 1.0, 1.0, 1.5), (2.0, -1.0)))

    def read(self, cases, results):
        with tempfile.TemporaryDirectory() as folder:
            files = Path(folder, "cases"), Path(folder, "results")
            for file, lines in zip(files, (cases, results)):
                file.write_text("".join(line + "\n" for line in lines))
            return answers(*files)

    def test_rows(self):
        good, bad = row("a", "brake", STATE), row("b", "brake", (9.0, *STATE[1:]))
        stop, refusal = row("a", "ok", STOP), row("b", INVALID, [0.0] * 10)
        self.assertEqual(self.read(["# comment", good, bad], [stop, refusal]), [(STATE, STOP)])
        for reason, results in {
            "2 cases, but 1 result": [stop],
            "expected the row of a": [refusal, stop],
            "a: expected ok": [row("a", INVALID, [0.0] * 10), refusal],
            "b: expected ErrorInvalidInput": [stop, row("b", "ok", STOP)],
            "expected 12 columns": [row("a", "ok", STOP[:-1]), refusal],
            "nonfinite": [row("a", "ok", (float("nan"), *STOP[1:])), refusal],
        }.items():
            with self.subTest(reason), self.assertRaisesRegex(ValueError, reason):
                self.read([good, bad], results)
        with self.assertRaisesRegex(ValueError, "no stop"):
            self.read([bad], [refusal])


if __name__ == "__main__":
    unittest.main()
