"""spec/determinism-and-running-time.md covers every C function of include/, and `check` searches at most once.

The searches themselves are counted by reading the code; the spec says how many each function runs. This test keeps the
list of functions whole, and the one number that follows from a single call site.
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = (ROOT / "spec" / "determinism-and-running-time.md").read_text()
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


class RunningTimeSpec(unittest.TestCase):
    def test_the_functions_meant_are_all_that_c_can_call(self):
        meant = re.search(r"The functions meant are.*?that wrap them\.", SPEC, re.S).group()
        wrapped = functions()
        self.assertGreater(len(wrapped), 8)
        self.assertIn(f"the {NUMBERS[len(wrapped)]} C functions", " ".join(meant.split()))
        for name in wrapped.values():
            with self.subTest(name=name):
                self.assertIn(f"`{name}`", meant)

    def test_the_table_of_numbers_has_a_row_for_each(self):
        table = SPEC.split("### The numbers")[1].split("\n\n")[2]
        rows = [line.split("|")[1] for line in table.splitlines()[2:]]
        for name in functions().values():
            with self.subTest(name=name):
                self.assertTrue(any(re.search(rf"`{name}\b", row) for row in rows), rows)

    def test_check_searches_once_before_its_loop(self):
        source = re.sub(r"//[^\n]*", "", (ROOT / "rattle/motion/src/reason.rt").read_text())
        for name in ("settled", "applying"):
            calls = re.findall(rf"(?<!fn )\b{name}\(", source)
            self.assertEqual(len(calls), 1, name)
        broken = re.search(r"\nfn broken<?.*?\n}\n", source, re.S).group()
        self.assertLess(broken.index("applying("), broken.index("while"))
        row = next(line for line in SPEC.splitlines() if line.startswith("| `check` |"))
        self.assertIn("at most 1 on exact numbers (88)", row)


if __name__ == "__main__":
    unittest.main()
