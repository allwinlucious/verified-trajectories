"""What demo.py does around its steps: the checks of the plan and of the platform's path, the moves joined into one
timeline, the printed table with checks.json, and the planner's requests for examples/run.sh --solve."""
import json
from types import SimpleNamespace

import numpy as np

from delta.robot import SPEED, TORQUE, forward
from shared.planner import Limits, State, VerifiedPlanner

REST_AT_0, REST_AT_1 = State((0,)), State((1,))


def planner_limits(numbers):
    """(speed, acceleration, jerk) of s as the planner takes them."""
    return Limits(*[(x,) for x in numbers])


def planner_requests(cycle_moves, limits_of_each_run, answers):
    """The planner, and what it is asked for every move of every run."""
    planner, moves = VerifiedPlanner(answers), cycle_moves()
    lines = [planner.request(REST_AT_0, REST_AT_1, planner_limits(limits_of(move)))[1]
             for limits_of in limits_of_each_run.values() for move in moves]
    return SimpleNamespace(planner=planner), {"position_jerk": lines}


def check_plan(name, move, motion, numbers):
    """Raises if the planned s passes a limit or misses its end, or if it may turn a motor too fast."""
    for peak, limit in zip(motion.peaks(), numbers):
        assert float(peak) <= limit * (1 + 1e-12), f"{name}: the plan passes a limit"
    assert abs(motion.sample(motion.duration)[0] - 1) < 1e-8, f"{name}: the plan misses its end"
    assert numbers[0] * np.abs(move.d).max() <= SPEED * (1 + 1e-12), f"{name}: a motor is too fast"


def join_into_timeline(checked):
    """One run from its moves: (move, motion, load [kg], pause after it [s], what `check` returned) for each."""
    clock, pieces, times, torques, bound = 0.0, [], [], [], np.zeros(3)
    for move, motion, load, pause, (t, torque, most) in checked:
        pieces.append((clock, motion, move, load, pause))
        times.append(clock + t)
        torques.append(torque)
        bound = np.maximum(bound, most)
        clock += motion.duration
        if pause:                                  # standing still: the last sample's torque, then the next move's
            times.append(np.array([clock, clock + pause]))
            torques.append(np.repeat(torque[-1:], 2, axis=0))
            clock += pause
    return SimpleNamespace(pieces=pieces, duration=clock, times=np.concatenate(times),
                           torques=np.concatenate(torques), bound=bound)


def check_platform_path(moves, box_below_m, table_m):
    """The platform's largest distance from a straight line, and the lowest the box's bottom can be above the table [m].
    Both hold between the samples too: the platform moves at most platform_speed * half between them. Raises if the box
    may meet the table."""
    bend, lowest = 0.0, np.inf
    for move in moves:
        s = np.concatenate([[0], move.s, [1]])
        p = np.array([forward(move.q0 + x * move.d) for x in s])
        line = p[-1] - p[0]
        along = np.clip((p - p[0]) @ line / (line @ line), 0, 1)
        between = move.half * move.platform_speed
        bend = max(bend, np.linalg.norm(p - p[0] - along[:, None] * line, axis=1).max() + between)
        lowest = min(lowest, p[:, 2].min() - between - box_below_m - table_m)
    assert lowest > 0, "the box meets the table"
    return float(bend), float(lowest)


def print_and_save_results(results, bend_m, lowest_m, file):
    """Prints the table of the runs and writes checks.json."""
    numbers = {"largest_distance_from_straight_line_m": round(bend_m, 6),
               "smallest_height_above_table_m": round(lowest_m, 6)}
    print(f"{'acceleration limits':28}{'cycle time':>12}{'largest torque':>18}{'bound at every moment':>24}")
    for name, result in results.items():
        share, bound = float(np.abs(result.torques).max() / TORQUE), float(result.bound.max() / TORQUE)
        print(f"{name:28}{result.duration:10.3f} s{share:17.1%} {bound:23.1%}")
        numbers[name] = {"cycle_time_s": round(result.duration, 6), "largest_torque_share": round(share, 6),
                         "bound_share": round(bound, 6)}
    print(f"the platform leaves a straight line by at most {1000 * bend_m:.1f} mm, "
          f"and the box stays {1000 * lowest_m:.1f} mm or more above the table")
    file.write_text(json.dumps(numbers, indent=1) + "\n")
