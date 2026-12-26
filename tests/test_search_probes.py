"""The probe counts of the search rule, by a model, and the model against the counted search of the pattern package.

Nothing here reads a shipped crate: `python tests/search_probes.py compare` prints whether the counted copy
still has the text of the search of rattle/ramps, without failing.
"""
import io
import re
import unittest
from contextlib import redirect_stdout

import search_probes
from search_probes import COUNTED, body, same_text

PICK = """
#[total]
fn pick(lo: u64, hi: u64) -> (u64, u64)
    ensures above { lo < result.0 }
{
    let wider = step * 8; // grows
    (lo + step, wider)
}
"""
COUNTING = """
pub fn search(lo: u64, hi: u64) -> (u64, u64)
    requires { lo < hi }
    ensures most { result.1 ≤ 93 }
{
    if hi == lo + 1 { return (lo, 0); }
    let rest = if low {
        search(mid, hi)
    } else {
        search(lo, mid)
    };
    (rest.0, rest.1 + 1)
}
"""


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


class Pattern(unittest.TestCase):
    """The model against the pattern package, which is this branch's own and proved."""

    def test_the_proved_bound_is_above_the_worst_case_and_close(self):
        worst = search_probes.worst(search_probes.word(2.0 ** 44), search_probes.EIGHTFOLD)[0]
        bounds = re.findall(r"ensures most \{ result\.1 ≤ (\d+) \}", COUNTED.read_text())
        self.assertEqual(len(bounds), 2)  # `search` for every bracket, and `bracket`
        for bound in bounds:
            self.assertLessEqual(worst, int(bound))
            self.assertLessEqual(int(bound) - worst, 8)

    def test_the_model_has_the_constants_of_the_counted_search(self):
        text = COUNTED.read_text()
        self.assertIn("if step < 576460752303423488 { step * 8 } else { step }", body(text, "pick"))
        self.assertEqual(search_probes.EIGHTFOLD, (8, 576460752303423488))
        self.assertIn("search(x, y, q, root, 0, 4805340802404319232, guess, 1)", body(text, "bracket"))
        self.assertEqual(search_probes.word(2.0 ** 44), 4805340802404319232)


class Texts(unittest.TestCase):
    def test_a_body_is_read_without_its_contract_and_comments(self):
        self.assertEqual(body(PICK, "pick"), "{ let wider = step * 8; (lo + step, wider) }")
        self.assertIsNone(body(PICK, "search"))

    def test_a_copy_with_another_contract_is_the_same_text(self):
        self.assertEqual(same_text(PICK + COUNTING.replace("    ensures most { result.1 ≤ 93 }\n", ""), PICK + COUNTING), [])

    def test_a_changed_pick_or_search_is_seen(self):
        self.assertEqual(same_text(PICK.replace("step * 8", "step * 4") + COUNTING, PICK + COUNTING),
                         ["`pick` of the counted copy is not the text of the shipped `pick`"])
        self.assertEqual(same_text(PICK + COUNTING.replace("search(mid, hi)", "search(mid + 1, hi)"), PICK + COUNTING),
                         ["`search` of the counted copy is not the text of the shipped `search`"])
        self.assertEqual(same_text(PICK + COUNTING, PICK + COUNTING.replace("rest.1 + 1", "rest.1")),
                         ["`search` of the counted copy is not the text of the shipped `search`"])

    def test_only_the_counter_of_steps_of_the_shipped_search_is_left_aside(self):
        counting = COUNTING.replace("search(mid, hi)", "search(mid, hi, work)")
        counting = counting.replace("    let rest", "    *work = work.saturating_add(1);\n    let rest")
        self.assertNotEqual(counting, COUNTING)
        self.assertEqual(same_text(PICK + counting, PICK + COUNTING), [])
        for other in (counting.replace("search(mid, hi, work)", "search(mid, hi, work + 1)"),
                      counting.replace("saturating_add(1)", "saturating_add(2)")):
            self.assertEqual(same_text(PICK + other, PICK + COUNTING),
                             ["`search` of the counted copy is not the text of the shipped `search`"])
        # And the files as they are.
        self.assertEqual(same_text(search_probes.SHIPPED.read_text(), search_probes.COUNTED.read_text()), [])

    def test_a_missing_function_is_seen(self):
        self.assertEqual(same_text(PICK, PICK + COUNTING), ["the shipped file has no `pick` or no `search`"])
        self.assertEqual(len(same_text(PICK + COUNTING, "")), 2)

    def test_compare_prints_and_does_not_fail(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(search_probes.main(["compare"]), 0)
        self.assertIn("differences between rattle/determinism_and_steps/src/counted.rt and", out.getvalue())


if __name__ == "__main__":
    unittest.main()
