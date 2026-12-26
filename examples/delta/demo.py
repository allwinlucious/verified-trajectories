"""A pick-and-place delta robot moves a box, once with guessed motor limits and once with limits from the torques.

Read it from top to bottom: the places, the limits, the plan, the check, the drawing. What the steps need besides is in
bounds.py and cycle.py. The robot's lengths, masses,
motors and payload are at the top of robot.py.

    examples/run.sh delta            plan, check, print the table and draw the clip into examples/media/
    examples/run.sh delta --check    only plan and check
    examples/run.sh delta --still 1.3 --theme dark    frames of the clip as PNGs, at these times of the clip [s]
"""
import argparse
import sys
from functools import partial
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from delta.bounds import Move, check, quickest_limits, round_down_to_4_digits  # noqa: E402
from delta.cycle import (REST_AT_0, REST_AT_1, check_plan, check_platform_path, join_into_timeline,  # noqa: E402
                         planner_limits, planner_requests, print_and_save_results)
from delta.robot import JERK, PAYLOAD, SPEED, TORQUE, Model, inverse  # noqa: E402
from shared.planner import VerifiedPlanner  # noqa: E402

ANSWERS = HERE / "answers.json"              # of the verified binary

# Made up for this demo. Heights are of the platform, from the shoulders down.
LOW_M, HIGH_M = -0.95, -0.85                 # when it grips, and when it travels
PICK_M, PLACE_M = (-0.28, -0.10), (0.24, 0.16)
BOX_BELOW_M = 0.09                           # from the platform down to the bottom of the box
TABLE_M = LOW_M - BOX_BELOW_M - 0.005        # the table's top
GRIP_S = 0.05                                # the pause in which the gripper closes or opens
GUESSED_ACCELERATION = 200                   # of a motor [rad/s^2]: sounds harmless

# The cycle: name, from, to, load carried [kg], pause after it [s].
A, B, C, D = (*PICK_M, HIGH_M), (*PICK_M, LOW_M), (*PLACE_M, HIGH_M), (*PLACE_M, LOW_M)
CYCLE = [("down", A, B, 0.0, GRIP_S), ("up, loaded", B, A, PAYLOAD, 0.0), ("across, loaded", A, C, PAYLOAD, 0.0),
         ("down, loaded", C, D, PAYLOAD, GRIP_S), ("up", D, C, 0.0, 0.0), ("back", C, A, 0.0, 0.0)]


# 1. The places
def cycle_moves():
    """Each move of the cycle as a straight line q0 + s d in the motor angles, s from 0 to 1."""
    return [Move(inverse(np.array(a)), inverse(np.array(b)), load) for _, a, b, load, _ in CYCLE]


# 2. The limits of a move are those of s: its speed [1/s], acceleration [1/s^2] and jerk [1/s^3].
def guessed_limits(move):
    return tuple(round_down_to_4_digits(x / np.abs(move.d).max()) for x in (SPEED, GUESSED_ACCELERATION, JERK))


def torque_limits(move):
    """The largest acceleration that keeps every motor within its torque, at the speed that should be fastest."""
    return quickest_limits(move, TORQUE, SPEED, JERK)


LIMITS_OF = {f"guessed: {GUESSED_ACCELERATION} rad/s²": guessed_limits, "from the torque limits": torque_limits}


# 3. The plan
def plan_move(planner, numbers):
    """s from 0 to 1, rest to rest, within (speed, acceleration, jerk): the verified binary position_jerk."""
    return planner.plan(REST_AT_0, REST_AT_1, planner_limits(numbers)).joints[0]


requests = partial(planner_requests, cycle_moves, LIMITS_OF, ANSWERS)     # for examples/run.sh --solve


# 4. The check
def run_cycle(moves, limits_of, torque_limit_Nm):
    """Plans and checks the cycle. Raises if a motor may pass the torque limit, its speed limit or a planning limit."""
    planner, models = VerifiedPlanner(ANSWERS), {load: Model(load) for load in (0.0, PAYLOAD)}
    checked = []
    for (name, _, _, load, pause), move in zip(CYCLE, moves):
        numbers = limits_of(move)
        motion = plan_move(planner, numbers)
        check_plan(name, move, motion, numbers)
        checked.append((move, motion, load, pause, check(move, motion, models[load], torque_limit_Nm)))
    return join_into_timeline(checked)


def main():
    parser = argparse.ArgumentParser(description="plan, check and draw the delta robot", allow_abbrev=False)
    parser.add_argument("--check", action="store_true", help="only plan and check")
    parser.add_argument("--still", type=float, nargs="+", help="only frames of the clip, at these times of it [s]")
    parser.add_argument("--theme", choices=["light", "dark", "both"], default="both")
    options = parser.parse_args()
    moves = cycle_moves()
    # The guessed limits are planned without a torque limit, so that the clip can show where they pass it.
    results = {name: run_cycle(moves, limits_of, TORQUE if limits_of is torque_limits else np.inf)
               for name, limits_of in LIMITS_OF.items()}
    print_and_save_results(results, *check_platform_path(moves, BOX_BELOW_M, TABLE_M), HERE / "checks.json")
    if options.check:
        return
    # 5. The drawing
    from delta.render import clip
    out = HERE.parents[1] / "build" / "examples" / "delta" if options.still else HERE.parent / "media"
    clip(results, ("light", "dark") if options.theme == "both" else (options.theme,), out, options.still)


if __name__ == "__main__":
    main()
