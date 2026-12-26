"""The demos' recorded answers of the verified binaries: within limits, on target, and never replaced silently."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "examples"), str(ROOT / "tests")]

from check_moving_axes_general import check_line as check_moving  # noqa: E402
from check_multi_axis import check_line  # noqa: E402

from shared.planner import JointMotion, Limits, State, VerifiedPlanner  # noqa: E402
from shared.timeline import Move, Timeline  # noqa: E402

ANSWERS = ROOT / "examples" / "rail" / "answers.json"


def problem(line):
    """The move a recorded request line describes, starting at 0."""
    kind, distance, *rest = line.split()
    numbers = list(map(float, rest))
    if kind == "position":
        v0, vf, bounds = 0.0, 0.0, numbers[:3]
    else:                      # `pjgeneral`: the two accelerations between are 0
        v0, _, vf, _, *bounds = numbers
    return State((0.0,), (v0,)), State((float(distance),), (vf,)), Limits(*[(b,) for b in bounds])


class RecordedAnswers(unittest.TestCase):
    def setUp(self):
        self.recorded = json.loads(ANSWERS.read_text())
        self.lines = [(p, line) for p, rows in self.recorded["answers"].items() for line in rows]

    def check(self, planner, line):
        start, target, limits = problem(line)
        return Timeline(planner, start, [Move(target)], limits).check([(-10, 10)])

    def test_every_answer_is_within_limits_and_on_target(self):
        self.assertEqual({p for p, _ in self.lines}, {"position_jerk", "position_jerk_general"})
        for program, line in self.lines:
            with self.subTest(program=program, line=line):
                self.check(VerifiedPlanner(ANSWERS), line)

    def test_answers_come_from_the_measured_binaries(self):
        measured = json.loads((ROOT / "docs" / "readme-figures.json").read_text())["programs"]
        self.assertEqual(self.recorded["sha256"].keys(), self.recorded["answers"].keys(), "an answer without its binary")
        # A row without `binary` is from before 2026-12-26, when each kind of case had a binary of its own name. Until the
        # figures are measured again, position_jerk_general is not among them; from then on it is compared too.
        digests = {row.get("binary", name): row["sha256"] for name, row in measured.items()}
        old = "binary" not in measured["position_jerk_state"]
        self.assertEqual(self.recorded["sha256"].keys() - digests.keys(), {"position_jerk_general"} if old else set())
        for program, digest in self.recorded["sha256"].items():
            if program in digests:
                self.assertEqual(digest, digests[program])

    def test_a_changed_answer_is_rejected(self):
        # A rise, the cruise, and the jerk or the second rise.
        fields = {"position_jerk": (1, 3, 4), "position_jerk_general": (2, 6, 3)}
        for index in range(3):
            planner = VerifiedPlanner(ANSWERS)
            for program, line in self.lines:
                field = fields[program][index]
                words = planner.answers[program][line].split()
                if float(words[field]) == 0:
                    continue
                words[field] = repr(float(words[field]) * 1.001)
                planner.answers[program][line] = " ".join(words)
                with self.subTest(program=program, line=line, field=field), self.assertRaises(AssertionError):
                    self.check(planner, line)

    def test_a_missing_answer_or_a_second_joint_is_an_error(self):
        with tempfile.TemporaryDirectory() as folder:
            planner = VerifiedPlanner(Path(folder) / "none.json")
            with self.assertRaises(LookupError):
                planner.plan(State((0,)), State((1,)), Limits((1,), (1,), (1,)))
            with self.assertRaises(LookupError):
                planner.plan(State((0, 0)), State((1, 1)), Limits((1, 1), (1, 1), (1, 1)))
            with self.assertRaises(LookupError):
                planner.plan(State((0, 0)), State((1, 1), (0, 1)), Limits((1, 1), (1, 1), (1, 1)))
            straight = VerifiedPlanner(Path(folder) / "none.json", straight=True)
            with self.assertRaises(NotImplementedError):
                straight.plan(State((0, 0)), State((1, 1), (0, 1)), Limits((1, 1), (1, 1), (1, 1)))

    def test_every_answer_for_several_joints_keeps_the_specs_guarantees(self):
        for name, mode in (("two_joint_arm", "together"), ("franka", "together"), ("humanoid", "straight")):
            recorded = json.loads((ROOT / "examples" / name / "answers.json").read_text())["answers"]["multi_axis"]
            for line, answer in recorded.items():
                asked, count, *numbers = line.split()
                numbers = list(map(float, numbers))
                axes = [tuple(numbers[4 * i:4 * i + 4]) for i in range(int(count))]
                with self.subTest(demo=name, line=line[:40]):
                    self.assertEqual(asked, mode)
                    self.assertEqual(check_line(mode, axes, answer.split()), "ok")

    def test_every_answer_for_moving_joints_keeps_the_specs_guarantees(self):
        path = ROOT / "examples" / "gantry" / "answers.json"
        recorded = json.loads(path.read_text())["answers"]["moving_axes_general"]
        self.assertGreater(len(recorded), 9)
        for line, answer in recorded.items():
            _, count, *numbers = line.split()
            numbers = list(map(float, numbers))
            joints = [tuple(numbers[8 * i:8 * i + 8]) for i in range(int(count))]
            with self.subTest(line=line[:60]):
                self.assertEqual(check_moving(joints, answer.split()), "ok")
            d, v0, _, vf, _, v, a, j = zip(*joints)
            limits = Limits(v, a, j)
            plan = lambda planner: Timeline(planner, State((0,) * len(d), v0), [Move(State(d, vf))], limits)
            plan(VerifiedPlanner(path)).check([(-10, 10)] * len(d))
            changed = VerifiedPlanner(path)
            words = answer.split()
            words[2] = repr(float(words[2]) * 1.001)       # another duration changes every cruise
            changed.answers["moving_axes_general"][line] = " ".join(words)
            with self.assertRaises(AssertionError):
                plan(changed).check([(-10, 10)] * len(d))

    def test_a_negative_phase_is_an_error(self):
        with self.assertRaisesRegex(ValueError, "negative"):
            JointMotion(0.0, 0.0, [(1.0, 0.0), (-1.0, 0.0)])
        path = ROOT / "examples" / "gantry" / "answers.json"
        planner = VerifiedPlanner(path)
        line, answer = next(iter(planner.answers["moving_axes_general"].items()))
        words = answer.split()
        words[2] = "0.001"                                  # less than the ramps take, so the cruise is negative
        planner.answers["moving_axes_general"][line] = " ".join(words)
        _, _, *numbers = line.split()
        d, v0, _, vf, _, *limits = zip(*[map(float, numbers[i:i + 8]) for i in range(0, len(numbers), 8)])
        with self.assertRaisesRegex(ValueError, "negative"):
            planner.plan(State((0,) * len(d), v0), State(d, vf), Limits(*limits))

    def test_backward_moves_mirror_forward_ones(self):
        line = next(line for p, line in self.lines if p == "position_jerk")
        _, target, limits = problem(line)
        planner, there = VerifiedPlanner(ANSWERS), target.position[0]
        forward = planner.plan(State((0,)), target, limits).sample([0.4])
        backward = planner.plan(State((there,)), State((0,)), limits).sample([0.4])
        self.assertAlmostEqual(forward[0, 0, 0], there - backward[0, 0, 0], places=12)
        self.assertEqual(list(forward[1:, 0, 0]), list(-backward[1:, 0, 0]))


if __name__ == "__main__":
    unittest.main()
