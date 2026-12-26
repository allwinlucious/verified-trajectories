"""The model's torques against virtual work, the bounds behind the limits, and the check of a planned move.

    examples/run.sh delta --test
"""
import sys
import unittest
from pathlib import Path

import numpy as np
import pinocchio as pin

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from delta.bounds import check, slopes, terms  # noqa: E402
from delta.demo import LIMITS_OF, cycle_moves, plan_move  # noqa: E402
from delta.robot import ARM, BASE, PAYLOAD, PLATFORM, ROD, TORQUE, Model, inverse  # noqa: E402
from shared.planner import VerifiedPlanner  # noqa: E402
from shared.scene import MENAGERIE  # noqa: E402

MODEL = MENAGERIE / "irb360"

random = np.random.default_rng(1)


def poses(n):
    for _ in range(n):
        yield inverse(random.uniform((-0.35, -0.35, -1.0), (0.35, 0.35, -0.75)))


class Delta(unittest.TestCase):
    @unittest.skipUnless(MODEL.is_dir(), "the model irb360 is not downloaded: examples/run.sh delta --test fetches it")
    def test_the_lengths_are_those_of_the_model_that_is_drawn(self):
        model = pin.buildModelFromUrdf(str(MODEL / "urdf" / "irb360_mimic.urdf"))
        place = {name: model.jointPlacements[model.getJointId(name)].translation
                 for name in ("joint_1", "joint_1_1_1")}
        self.assertAlmostEqual(np.linalg.norm(place["joint_1"][:2]), BASE, 5)
        self.assertAlmostEqual(np.linalg.norm(place["joint_1_1_1"][[0, 2]]), ARM, 5)
        rod = model.inertias[model.getJointId("joint_1_1_3")].lever           # its centre of mass is its middle
        self.assertAlmostEqual(2 * np.linalg.norm(rod), ROD, 5)
        data = model.createData()
        pin.forwardKinematics(model, data, pin.neutral(model))
        ends = [model.getJointId(f"joint_1_{i}_3") for i in (1, 2)]           # the two rods of an arm, on the platform
        middle = np.mean([data.oMi[j].act(2 * model.inertias[j].lever) for j in ends], axis=0)
        self.assertAlmostEqual(np.linalg.norm(middle[:2]), PLATFORM, 5)

    def test_the_model_agrees_with_virtual_work(self):
        for load in (0.0, PAYLOAD):
            model = Model(load)
            for q in poses(100):
                dq, ddq = random.uniform(-10, 10, 3), random.uniform(-300, 300, 3)
                # s = 0 of a move with d = dq gives c; with d = ddq it gives m.
                _, c, g = terms(q, dq, 0.0, load)
                m = terms(q, ddq, 0.0, load)[0]
                np.testing.assert_allclose(model.torques(q, dq, ddq), m + c + g, atol=1e-8)

    def test_the_slopes_bound_the_changes(self):
        move = cycle_moves()[2]
        for s in random.uniform(0.001, 0.999, 200):
            half = 2.5e-4
            *most, _ = slopes(move.q0, move.d, s, half, PAYLOAD)
            before, after = terms(move.q0, move.d, s - half, PAYLOAD), terms(move.q0, move.d, s + half, PAYLOAD)
            for a, b, bound in zip(before, after, most):
                self.assertTrue((np.abs(b - a) <= 2 * half * bound).all())

    def test_the_check_fails_when_the_torque_limit_is_a_little_too_low(self):
        move, model = cycle_moves()[2], Model(PAYLOAD)
        planner = VerifiedPlanner(Path(__file__).with_name("answers.json"))
        motion = plan_move(planner, LIMITS_OF["from the torque limits"](move))
        _, torques, bound = check(move, motion, model, TORQUE)
        needed = np.abs(torques).max()
        self.assertLess(bound.max() - needed, 0.02 * needed)            # the margin is small
        for limit in (0.999 * needed, (needed + bound.max()) / 2):      # the second is above every sample
            with self.assertRaisesRegex(AssertionError, "may need"):
                check(move, motion, model, limit)

    def test_the_bound_holds_between_samples_that_are_far_apart(self):
        move, model = cycle_moves()[2], Model(PAYLOAD)
        planner = VerifiedPlanner(Path(__file__).with_name("answers.json"))
        motion = plan_move(planner, LIMITS_OF["from the torque limits"](move))
        fine = np.abs(check(move, motion, model, np.inf)[1]).max(axis=0)
        _, coarse, bound = check(move, motion, model, np.inf, step=0.02)
        self.assertTrue((np.abs(coarse).max(axis=0) < fine).any(), "the coarse samples miss no peak")
        self.assertTrue((bound >= fine).all())


if __name__ == "__main__":
    unittest.main()
