"""docs/determinism-and-running-time.md covers every C function of include/, and `check` searches at most once. The numbers of
steps in spec/motion.md are those that statements/ records.

The searches themselves are counted by reading the code; the page says how many each function runs. This test keeps the
list of functions whole, and the one number that follows from a single call site.
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PAGE = (ROOT / "docs" / "determinism-and-running-time.md").read_text()
NUMBERS = dict(enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
                         "sixteen seventeen eighteen nineteen twenty twenty-one twenty-two twenty-three twenty-four "
                         "twenty-five twenty-six twenty-seven twenty-eight twenty-nine thirty thirty-one thirty-two thirty-three thirty-four thirty-five "
                         "thirty-six thirty-seven thirty-eight thirty-nine".split()))
# The C functions whose name is not the one of the function that they wrap.
WRAPS = {"motion_controller_init": "controller", "motion_controller_update": "update",
         "motion_controller_update_timed": "update_timed", "motion_controller_set_cycle": "set_cycle",
         "motion_controller_stop": "protective_stop", "motion_controller_release": "release",
         "motion_joints_controller_init": "several.controller", "motion_joints_controller_update": "several.update",
         "motion_joints_controller_set_cycle": "several.set_cycle", "motion_joints_controller_stop": "several.protective_stop", "motion_joints_controller_release": "several.release"}


def functions():
    names = [name for header in sorted((ROOT / "include").glob("*.h"))
             for name in re.findall(r"^uint32_t (motion_\w+)\(", header.read_text(), re.M)]
    return {name: WRAPS.get(name, name.removeprefix("motion_")) for name in names}


def contract(crate, function):
    """The recorded clauses of a public function."""
    text = (ROOT / "statements" / f"{crate}.txt").read_text()
    found = re.findall(rf"^#\[total\] pub fn {function}\b.*?(?=^#\[|^== |^pub |^const |^ghost )", text, re.M | re.S)
    if len(found) != 1:
        raise AssertionError(f"{crate} {function}: {len(found)} functions")
    return found[0]


def bound(crate, function, clause, form):
    """The number at the place of N in the text of a clause."""
    body = re.search(rf"ensures {clause}\s*\{{(.*?)\}}\s*(?=ensures|$)", contract(crate, function), re.S)
    pattern = r"\s+".join(map(re.escape, form.split())).replace("N", r"(\d+)")
    found = body and re.fullmatch(pattern, body.group(1).strip())
    if not found:
        raise AssertionError(f"{crate} {function}: {clause} is not {form}")
    return int(found.group(1))


def controller_bounds(name):
    """What a definition of the controller's contract says of a motion of its own and of a shared one."""
    text = (ROOT / "statements" / "controller.txt").read_text()
    return [int(n) for n in re.search(
        rf"^{name} \(Own tr\) =\s+(\d+)\n{name} \(Shared m\) =\s+(\d+)$", text, re.M).groups()]


def expected_work():
    """The rows of the table in spec/motion.md: its cells as they have to be written, the call with its
    conditions, the steps, the numbers tried and the words."""
    text = (ROOT / "statements" / "controller.txt").read_text()
    follow = contract("controller", "follow_counted")
    if "ensures steps { result.3 ≤ specs.steps-of c.now }" not in follow or "ensures limbs { result.2 ≤ specs.longest-of c.now }" not in follow:
        raise AssertionError("controller follow_counted has other clauses")
    own, shared = controller_bounds("steps-as")
    short, long = controller_bounds("longest-as")
    back = int(re.search(r"^steps-of c =\s+cond \(eqb c\.motion\.lead\.kind 0\) \(steps-as c\.motion\.main\) "
                         r"\(steps-as c\.motion\.main \+ (\d+)\)$", text, re.M).group(1))
    tried = bound("controller", "follow_counted", "most", "result.1 ≤ N")

    def sample(crate):
        return [bound(crate, "sample_cycle_counted", clause, f"result.{i} ≤ N")
                for clause, i in (("steps", 3), ("most", 1), ("limbs", 2))]

    def stop(clause, form):
        return bound("motion", "stop_counted", clause, form)

    searchless = stop("searchless", "Ordinary limits.now → Counted state.now limits.now → work.new ≤ work.old + N")
    any_stop = stop("steps", "tried.new ≤ tried.old + N")
    for clause, form in (("none", "even_as limits.now ≡ true → Inside state.now limits.now → tried.new ≡ tried.old"),
                         ("counted", "Ordinary limits.now → Counted state.now limits.now → tried.new ≡ tried.old")):
        if f"ensures {clause} {{ {form} }}" not in " ".join(contract("motion", "stop_counted").split()):
            raise AssertionError(f"motion stop_counted: {clause}")
    rows = [
        ("a cycle of a controller for one joint that follows a motion", own, tried, short),
        ("the same, planned with a timing", shared, tried, long),
        ("the same two for a motion with a way back", f"{back:,} more", tried, "as above"),
        ("a sample at a cycle, one joint", *sample("motion")),
        ("a sample at a cycle, a joint in a group in motion", *sample("shared_motion")),
        ("a `stop` under equal limits from within them, all three finite and none of them 0",
         searchless, 0, ""),
        ("one under equal limits with a finite `a_max`, where neither `a_max` nor `j_max` is 0: from `a0 = 0`, or without a jerk limit",
         searchless, 0, ""),
        ("the same limits, from any other state without a way back", stop("work", "Ordinary limits.now → work.new ≤ work.old + N"),
         stop("single", "Ordinary limits.now → tried.new ≤ tried.old + N"), ""),
        ("one under equal limits with an `a_max` that is `∞` or 0, or a `j_max` of 0", "none", any_stop, ""),
        ("a `stop` under limits per direction", "none", any_stop, ""),
        ("a `stop` with a way back, and every call that plans", "none", "none", ""),
    ]
    return [[c if isinstance(c, str) else f"{c:,}" for c in row] for row in rows]


class WorkInTheSpec(unittest.TestCase):
    def setUp(self):
        self.section = (ROOT / "spec" / "motion.md").read_text().split("### Promise: the work is bounded")[1].split("\n### ")[0]

    def test_the_table_has_the_numbers_of_the_contracts(self):
        rows = [[c.strip() for c in line.strip("|").split("|")] for line in self.section.splitlines() if line.startswith("|")][2:]
        wanted = expected_work()
        self.assertEqual(len(rows), len(wanted))
        for row, cells in zip(rows, wanted):
            with self.subTest(call=cells[0]):
                self.assertEqual(row, cells)

    def test_what_a_cycle_took_is_what_the_cycle_test_expects(self):
        checker = (ROOT / "tests" / "checks" / "check_cycle_cost.py").read_text()
        most = max(int(n) for n in re.findall(r'^    \("loop-[^"]*", "(?:follow|timed)"\): (\d+),$', checker, re.M))
        said = re.search(r"took at most\s+([\d,]+)\s+steps in the tests", self.section).group(1)
        self.assertEqual(said, f"{most:,}")


class RunningTimePage(unittest.TestCase):
    def test_the_functions_meant_are_all_that_c_can_call(self):
        meant = re.search(r"The functions meant are.*?that wrap them\.", PAGE, re.S).group()
        wrapped = functions()
        self.assertGreater(len(wrapped), 8)
        self.assertIn(f"the {NUMBERS[len(wrapped)]} C functions", " ".join(meant.split()))
        for name in wrapped.values():
            with self.subTest(name=name):
                self.assertIn(f"`{name}`", meant)

    def test_the_table_of_numbers_has_a_row_for_each(self):
        table = PAGE.split("### The numbers")[1].split("\n\n")[2]
        rows = [line.split("|")[1] for line in table.splitlines()[2:]]
        for name in functions().values():
            with self.subTest(name=name):
                self.assertTrue(any(re.search(rf"`{name}\b", row) for row in rows), rows)

    def test_check_searches_once_before_its_loop(self):
        source = re.sub(r"//[^\n]*", "", (ROOT / "rattle/motion/src/reason.rt").read_text())
        for name in ("settled", "applying"):
            calls = re.findall(rf"(?<!fn )\b{name}\(", source)
            self.assertEqual(len(calls), 1, name)
        broken = re.search(r"\nfn broken\(.*?\n}\n", source, re.S).group()
        self.assertLess(broken.index("applying("), broken.index("while"))
        row = next(line for line in PAGE.splitlines() if line.startswith("| `check` |"))
        self.assertIn("at most 1 on exact numbers (88)", row)


if __name__ == "__main__":
    unittest.main()
