"""The probe counts of the search rule, by a model, and the model against the counted search of rattle/ramps."""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checks"))
import search_probes

SHIPPED = Path(__file__).resolve().parents[2] / "rattle" / "ramps" / "src" / "motion.rt"


class Model(unittest.TestCase):
    def test_the_worst_cases_of_the_table(self):
        found = [search_probes.worst(width, rule)[0] for _, width, rule in search_probes.RANGES]
        self.assertEqual(found, [85, 88, 84, 84, 78])

    def test_the_model_agrees_with_every_answer_and_guess_on_small_brackets(self):
        for rule in ((8, 64), (2, 32), (8, 8)):
            for width in list(range(2, 40)) + [100, 257]:
                tried = max(search_probes.count(answer, guess, 0, width, rule)
                            for answer in range(width) for guess in range(width + 1))
                self.assertEqual(search_probes.worst(width, rule)[0], tried, (rule, width))

    def test_a_right_guess_takes_two_probes(self):
        top = search_probes.word(2.0 ** 44)
        for answer in (1, search_probes.word(1.0), top - 2):
            self.assertEqual(search_probes.count(answer, answer, 0, top, search_probes.EIGHTFOLD), 2)

    def test_no_bracket_that_the_counted_search_accepts_takes_more_than_its_bound(self):
        # Sampled widths up to the widest, with a first step of 1: the model stays within 93.
        top = search_probes.word(2.0 ** 44)
        for width in (2, 3, 1000, 2 ** 40, 2 ** 59, 2 ** 60 + 1, top // 2, top - 1, top):
            self.assertLessEqual(search_probes.worst(width, search_probes.EIGHTFOLD)[0], 93, width)


class Shipped(unittest.TestCase):
    """The model against the search of rattle/ramps, which is proved."""

    def test_the_proved_bound_is_above_the_worst_case_and_close(self):
        worst = search_probes.worst(search_probes.word(2.0 ** 44), search_probes.EIGHTFOLD)[0]
        bounds = re.findall(r"ensures most \{ result\.1 ≤ (\d+) \}", SHIPPED.read_text())
        self.assertEqual(len(bounds), 1)
        self.assertLessEqual(worst, int(bounds[0]))
        self.assertLessEqual(int(bounds[0]) - worst, 8)

    def test_the_model_has_the_constants_of_the_shipped_search(self):
        text = SHIPPED.read_text()
        self.assertIn("if step < 576460752303423488 { step * 8 } else { step }", text)
        self.assertEqual(search_probes.EIGHTFOLD, (8, 576460752303423488))
        self.assertIn("let top = 4805340802404319232;", text)
        self.assertIn("search(b, j, m, false, 0, top, guess.0, 1, work)", text)
        self.assertEqual(search_probes.word(2.0 ** 44), 4805340802404319232)


if __name__ == "__main__":
    unittest.main()
