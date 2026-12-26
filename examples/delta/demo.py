"""A pick-and-place delta robot, once with guessed acceleration limits and once with limits from the motors' torque.

    examples/run.sh delta            plan, check, print the table, draw the torques and render the clip
    examples/run.sh delta --check    only plan and check
    examples/run.sh delta --still 0.3 --theme dark    frames of the clip as PNGs
"""
import argparse
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from delta.bounds import STEP, Move, check  # noqa: E402
from delta.robot import JERK, PAYLOAD, SPEED, TORQUE, Model, forward, inverse  # noqa: E402
from shared.planner import Limits, State, VerifiedPlanner  # noqa: E402

OUTPUT = HERE.parents[1] / "build" / "examples" / "delta"

LOW, HIGH = -0.95, -0.85                             # the platform when it grips, and when it travels [m]
PICK, PLACE = (-0.28, -0.10), (0.24, 0.16)
HANGS = 0.09                                         # from the platform down to the bottom of the box
TABLE = LOW - HANGS - 0.005                          # the table's top
GRIP = 0.05                                          # the pause in which the gripper closes or opens [s]
GUESS = 200                                          # a motor acceleration that sounds harmless [rad/s^2]

A, B, C, D = (*PICK, HIGH), (*PICK, LOW), (*PLACE, HIGH), (*PLACE, LOW)
CYCLE = [("down", A, B, 0.0, GRIP), ("up, loaded", B, A, PAYLOAD, 0.0), ("across, loaded", A, C, PAYLOAD, 0.0),
         ("down, loaded", C, D, PAYLOAD, GRIP), ("up", D, C, 0.0, 0.0), ("back", C, A, 0.0, 0.0)]


def rounded(x):
    """Down to four digits, so that the planner's request is the same on every machine."""
    step = 10.0 ** (np.floor(np.log10(x)) - 3)
    return float(f"{np.floor(x / step) * step:.4g}")


def torque_limits(move):
    """(speed, acceleration, jerk) of s: of 40 speeds, the one that should take the least time."""
    farthest = np.abs(move.d).max()
    jerk = JERK / farthest
    best = None
    for speed in SPEED / farthest * np.arange(1, 41) / 40:
        acceleration = move.acceleration(speed, TORQUE)
        if acceleration <= 0:
            continue
        # Room for what the check adds between samples. At a smaller |s''| it adds no more than at this one.
        added = STEP / 2 * move.change(np.array([speed]), np.array([acceleration]), jerk)[0]
        acceleration = move.acceleration(speed, TORQUE - added)
        if acceleration <= 0:
            continue
        reached = min(speed, np.sqrt(acceleration))
        time = 1 / reached + reached / acceleration + acceleration / jerk
        if best is None or time < best[0]:
            best = time, speed, acceleration
    return tuple(map(rounded, (best[1], best[2], jerk)))


def guessed_limits(move):
    return tuple(rounded(x / np.abs(move.d).max()) for x in (SPEED, GUESS, JERK))


VARIANTS = {f"guessed: {GUESS} rad/s²": guessed_limits, "from the torque limits": torque_limits}


def moves():
    return [Move(inverse(np.array(a)), inverse(np.array(b)), load) for _, a, b, load, _ in CYCLE]


def plan(planner, limits):
    """s from 0 to 1 and rest to rest, within (speed, acceleration, jerk)."""
    return planner.plan(State((0,)), State((1,)), Limits(*[(x,) for x in limits])).joints[0]


def requests():
    """What the planner is asked, for examples/run.sh --solve."""
    planner, path = VerifiedPlanner(HERE / "answers.json"), moves()
    lines = [planner.request(State((0,)), State((1,)), Limits(*[(x,) for x in limits(move)]))[1]
             for limits in VARIANTS.values() for move in path]
    return SimpleNamespace(planner=planner), {"position_jerk": lines}


def run(path, limits, torque):
    """Plans and checks the cycle. Raises if a motor may pass `torque`, its speed limit or a planning limit."""
    planner, models = VerifiedPlanner(HERE / "answers.json"), {load: Model(load) for load in (0.0, PAYLOAD)}
    clock, pieces, times, torques, bound = 0.0, [], [], [], np.zeros(3)
    for (name, _, _, load, hold), move in zip(CYCLE, path):
        speed, acceleration, jerk = bounds = limits(move)
        motion = plan(planner, bounds)
        for peak, limit in zip(motion.peaks(), bounds):
            assert float(peak) <= limit * (1 + 1e-12), f"{name}: the plan passes a limit"
        assert abs(motion.sample(motion.duration)[0] - 1) < 1e-8, f"{name}: the plan misses its end"
        assert speed * np.abs(move.d).max() <= SPEED * (1 + 1e-12), f"{name}: a motor is too fast"
        t, tau, most = check(move, motion, models[load], torque)
        pieces.append((clock, motion, move, load, hold))
        times.append(clock + t)
        torques.append(tau)
        bound = np.maximum(bound, most)
        clock += motion.duration
        if hold:                                   # standing still: the last sample's torque, then the next move's
            times.append(np.array([clock, clock + hold]))
            torques.append(np.repeat(tau[-1:], 2, axis=0))
            clock += hold
    return SimpleNamespace(pieces=pieces, duration=clock, times=np.concatenate(times),
                           torques=np.concatenate(torques), bound=bound)


def clearance(path):
    """The platform's largest distance from a straight line, and the lowest the box's bottom can be above the table.
    Both hold between the samples too: the platform moves at most platform_speed * half between them."""
    bend, lowest = 0.0, np.inf
    for move in path:
        s = np.concatenate([[0], move.s, [1]])
        p = np.array([forward(move.q0 + x * move.d) for x in s])
        line = p[-1] - p[0]
        along = np.clip((p - p[0]) @ line / (line @ line), 0, 1)
        between = move.half * move.platform_speed
        bend = max(bend, np.linalg.norm(p - p[0] - along[:, None] * line, axis=1).max() + between)
        lowest = min(lowest, p[:, 2].min() - between - HANGS - TABLE)
    return float(bend), float(lowest)


def plot(results, themes):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from shared.theme import THEMES
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for theme in themes:
        colours = THEMES[theme]
        plt.rcParams.update({"text.color": colours["text"], "axes.titlecolor": colours["text"],
                             "axes.labelcolor": colours["text2"], "xtick.color": colours["text2"],
                             "ytick.color": colours["text2"], "axes.edgecolor": colours["faint"],
                             "axes.facecolor": colours["surface"], "figure.facecolor": colours["surface"]})
        fig, axes = plt.subplots(2, 1, figsize=(9, 6), sharex=True, sharey=True, layout="constrained")
        for ax, (name, result) in zip(axes, results.items()):
            for i, colour in enumerate(colours["series"][:3]):
                ax.plot(result.times, result.torques[:, i], color=colour, linewidth=1.4, label=f"motor {i + 1}")
            for sign in (1, -1):
                ax.axhline(sign * TORQUE, color=colours["limit"], linestyle="--", linewidth=1.1)
            ax.set_title(f"{name}: {result.duration:.3f} s", loc="left", fontsize=11)
            ax.set_ylabel("torque [N m]")
            ax.grid(True, axis="y", color=colours["grid"])
        axes[0].legend(loc="upper right", ncols=3, frameon=False, fontsize=9)
        axes[1].set_xlabel("time [s]     dashed: the torque limit")
        fig.savefig(OUTPUT / f"torques-{theme}.png", dpi=160)
        plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description="plan, check, plot and render the delta robot", allow_abbrev=False)
    parser.add_argument("--check", action="store_true", help="only plan and check")
    parser.add_argument("--still", type=float, nargs="+", help="only frames of the clip, at these times [s]")
    parser.add_argument("--theme", choices=["light", "dark", "both"], default="both")
    options = parser.parse_args()
    path = moves()
    guessed, limited = VARIANTS
    results = {guessed: run(path, VARIANTS[guessed], np.inf), limited: run(path, VARIANTS[limited], TORQUE)}
    bend, lowest = clearance(path)
    assert lowest > 0, "the box meets the table"
    report = {"largest_distance_from_straight_line_m": round(bend, 6), "smallest_height_above_table_m": round(lowest, 6)}
    print(f"{'acceleration limits':28}{'cycle time':>12}{'largest torque':>18}{'bound at every moment':>24}")
    for name, result in results.items():
        share, bound = float(np.abs(result.torques).max() / TORQUE), float(result.bound.max() / TORQUE)
        print(f"{name:28}{result.duration:10.3f} s{share:17.1%} {bound:23.1%}")
        report[name] = {"cycle_time_s": round(result.duration, 6), "largest_torque_share": round(share, 6),
                        "bound_share": round(bound, 6)}
    print(f"the platform leaves a straight line by at most {1000 * bend:.1f} mm, "
          f"and the box stays {1000 * lowest:.1f} mm or more above the table")
    (HERE / "checks.json").write_text(json.dumps(report, indent=1) + "\n")
    if options.check:
        return
    themes = ("light", "dark") if options.theme == "both" else (options.theme,)
    if not options.still:
        plot(results, themes)
    from delta import render
    render.clip(results[limited], OUTPUT, themes, options.still)


if __name__ == "__main__":
    main()
