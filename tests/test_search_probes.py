"""The probe counts that docs/determinism-and-running-time.md quotes, and that the counted search is the shipped one."""
import re
import unittest
from pathlib import Path

import search_probes

ROOT = Path(__file__).resolve().parents[1]
SHIPPED = ROOT / "rattle" / "ramps" / "src" / "motion.rt"
COUNTED = ROOT / "rattle" / "determinism_and_steps" / "src" / "counted.rt"
PROVED = 93  # the clause `probes` of `bracket` in the counted search


def body(path, name):
    """The body of the function `name`, without comments, with single spaces."""
    text = re.sub(r"//[^\n]*", "", path.read_text())
    start = re.search(rf"\bfn {name}\b", text).start()
    # The body is the first brace that opens a line after the header's clauses.
    opening = re.search(r"\n\{\n", text[start:]).start() + start + 1
    depth, i = 0, opening
    while True:
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        i += 1
        if depth == 0:
            return " ".join(text[opening:i].split())


class SearchProbes(unittest.TestCase):
    def test_the_worst_cases_of_the_table(self):
        found = [search_probes.worst(width, rule)[0] for _, width, rule in search_probes.RANGES]
        self.assertEqual(found, [85, 88, 84, 84, 78, 124, 126, 124])

    def test_the_model_agrees_with_every_answer_and_guess_on_small_brackets(self):
        for rule in ((8, 64), (2, 32), (8, 8)):
            for width in list(range(2, 40)) + [100, 257]:
                tried = max(search_probes.count(answer, guess, 0, width, rule)
                            for answer in range(width) for guess in range(width + 1))
                self.assertEqual(search_probes.worst(width, rule)[0], tried, (rule, width))

    def test_the_proved_bound_is_above_the_worst_case_and_close(self):
        worst = search_probes.worst(search_probes.word(2.0 ** 44), search_probes.EIGHTFOLD)[0]
        self.assertLessEqual(worst, PROVED)
        self.assertLessEqual(PROVED - worst, 8)
        self.assertIn(f"ensures probes {{ result.1 ≤ {PROVED} }}", COUNTED.read_text())

    def test_a_right_guess_takes_two_probes(self):
        top = search_probes.word(2.0 ** 44)
        for answer in (1, search_probes.word(1.0), top - 2):
            self.assertEqual(search_probes.count(answer, answer, 0, top, search_probes.EIGHTFOLD), 2)

    def test_the_model_has_the_constants_of_the_source(self):
        pick = body(SHIPPED, "pick")
        self.assertIn("if step < 576460752303423488 { step * 8 } else { step }", pick)
        self.assertEqual(search_probes.EIGHTFOLD, (8, 576460752303423488))
        self.assertIn("let top = 4805340802404319232;", SHIPPED.read_text())
        self.assertEqual(search_probes.word(2.0 ** 44), 4805340802404319232)

    def test_the_counted_pick_is_the_shipped_one(self):
        self.assertEqual(body(COUNTED, "pick"), body(SHIPPED, "pick"))

    def test_the_counted_search_is_the_shipped_one_with_a_count(self):
        counted = body(COUNTED, "search")
        for with_count, without in (
            ("return (lo, 0);", "return lo;"),
            ("let rest = if low {", "if low {"),
            ("}; (rest.0, rest.1 + 1) }", "} }"),
        ):
            self.assertEqual(counted.count(with_count), 1, with_count)
            counted = counted.replace(with_count, without)
        self.assertEqual(counted, body(SHIPPED, "search"))

    def test_a_changed_body_is_seen(self):
        self.assertNotEqual(body(SHIPPED, "pick"), body(SHIPPED, "pick").replace("step * 8", "step * 4"))
        self.assertNotEqual(body(SHIPPED, "search"), body(SHIPPED, "solve"))


if __name__ == "__main__":
    unittest.main()
