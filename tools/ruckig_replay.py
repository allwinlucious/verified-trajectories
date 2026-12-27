"""Second look at tools/ruckig_range.sh's cases: both sides' end states in exact arithmetic, Ruckig's limits in
exact arithmetic, and the large duration differences sorted by kind. Writes docs/data/ruckig-replay.json. Run after ruckig_range.sh (it reads build/ruckig-range/):

    docker compose -f examples/docker-compose.yml run --rm -T demo python tools/ruckig_replay.py [PROGRAM ...]

With programs named, only those are replayed and the other records are kept.

The comparison itself judges Ruckig's end state by the numbers Ruckig reports (floating point), and a binary's by
exact replay. Here Ruckig's returned phases are replayed exactly too, through its public Python package. The package
is not built from the harness's pinned commit, so a case counts only if both give the same duration, bit for bit.
"""
import json
import math
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction as Q
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tests" / folder) for folder in ("checks", "random")]
import range_test  # noqa: E402
from common import general_case  # noqa: E402

WORK = ROOT / "build" / "ruckig-range"
PROGRAMS = ("velocity", "position", "scurve", "position_jerk", "brake", "velocity_state", "position_state",
            "position_jerk_state")


def request(program, kind, x):
    """The InputParameter tests/ruckig/harness.cpp builds for this case line."""
    import ruckig
    i = ruckig.InputParameter(1)
    i.current_position, i.current_velocity, i.current_acceleration = [0.0], [0.0], [0.0]
    i.target_position, i.target_velocity, i.target_acceleration = [0.0], [0.0], [0.0]
    velocity_interface = program in ("velocity", "scurve", "brake", "velocity_state")
    if velocity_interface:
        i.control_interface = ruckig.ControlInterface.Velocity
        i.max_velocity = [1e300]
    if program == "velocity":
        i.current_velocity, i.target_velocity = [x[0]], [x[1]]
        i.max_acceleration, i.min_acceleration = [x[2]], [x[3]]
        if kind == "with_duration":
            i.minimum_duration = x[4]
    elif program == "scurve":
        i.current_velocity, i.target_velocity = [x[0]], [x[1]]
        i.max_acceleration, i.max_jerk = [x[2]], [x[3]]
    elif program == "brake":
        i.current_velocity, i.current_acceleration = [x[0]], [x[1]]
        i.max_acceleration, i.max_jerk = [x[2]], [x[3]]
    elif program == "velocity_state":
        i.current_velocity, i.current_acceleration = [x[0]], [x[1]]
        i.target_velocity, i.target_acceleration = [x[2]], [x[3]]
        i.max_acceleration, i.max_jerk = [x[4]], [x[5]]
    elif program == "position":
        i.target_position, i.max_velocity, i.max_acceleration = [x[0]], [x[1]], [x[2]]
    elif program == "position_jerk":
        i.target_position, i.max_velocity, i.max_acceleration, i.max_jerk = [x[0]], [x[1]], [x[2]], [x[3]]
    else:
        i.target_position, i.current_velocity, i.target_velocity = [x[0]], [x[1]], [x[2]]
        i.max_velocity, i.max_acceleration = [x[3]], [x[4]]
        if program == "position_jerk_state":
            i.max_jerk = [x[5]]
        elif len(x) > 5 and x[5] > 0:
            i.minimum_duration = x[5]
    return i


# Where the case line holds the velocity and the acceleration limit.
LIMITS = {"velocity": (None, None), "position": (1, 2), "scurve": (None, 2), "position_jerk": (1, 2),
          "brake": (None, 2), "velocity_state": (None, 4), "position_state": (3, 4), "position_jerk_state": (3, 4)}


def ruckig_replay(program, kind, x, duration):
    """({name: (end of Ruckig's phases replayed exactly, target)}, share past a limit), or why it can't be said."""
    import ruckig
    trajectory = ruckig.Trajectory(1)
    try:
        result = ruckig.Ruckig(1).calculate(request(program, kind, x), trajectory)
    except ruckig.RuckigError:
        return "the package differs from the harness"
    if result not in (ruckig.Result.Working, ruckig.Result.Finished) or trajectory.duration != duration:
        return "the package differs from the harness"
    profile = trajectory.profiles[0][0]
    times = list(profile.t)
    if abs(math.fsum(times) - duration) > 1e-9 * max(1.0, duration):
        return "has phases outside the profile"
    infinite_jerk = program in ("velocity", "position", "position_state")
    accelerations, jerks = list(profile.a), list(profile.j)
    v = Q({"velocity": x[0], "scurve": x[0], "brake": x[0], "velocity_state": x[0],
           "position_state": x[1], "position_jerk_state": x[1]}.get(program, 0.0))
    a = Q(x[1]) if program in ("brake", "velocity_state") else Q(0)
    p = Q(0)
    speed, acceleration = abs(v), abs(a)
    for k, t in enumerate(times):
        t, j = Q(t), Q(0) if infinite_jerk else Q(jerks[k])
        if t == 0:
            continue
        if infinite_jerk:  # the acceleration jumps between phases
            a = Q(accelerations[k])
        if j and 0 < -a / j < t:  # the velocity turns inside the phase
            speed = max(speed, abs(v - a * a / (2 * j)))
        acceleration = max(acceleration, abs(a))
        p, v, a = p + v * t + a * t * t / 2 + j * t**3 / 6, v + a * t + j * t * t / 2, a + j * t
        speed, acceleration = max(speed, abs(v)), max(acceleration, abs(a))
    excess = Q(0)
    for peak, column in zip((speed, acceleration), LIMITS[program]):
        if column is not None:
            excess = max(excess, peak / Q(x[column]) - 1)
    if program in ("velocity", "scurve"):
        ends = {"velocity": (v, Q(x[1]))}
    elif program in ("position", "position_jerk"):
        ends = {"position": (p, Q(x[0]))}
    elif program == "brake":
        ends = {"velocity": (v, Q(0)), "acceleration": (a, Q(0))}
    elif program == "velocity_state":
        ends = {"velocity": (v, Q(x[2])), "acceleration": (a, Q(x[3]))}
    else:
        ends = {"position": (p, Q(x[0])), "velocity": (v, Q(x[2]))}
    return ends, float(excess) if excess < 10**300 else math.inf


def near_direct_ramp(program, x):
    """Whether the target is within rounding of the one ramp that ends there, where T* jumps."""
    q = [Q(v) for v in x]
    if program == "position_state":
        d, v0, vf, _, a = q[:5]
        ramp, goal = (v0 + vf) * abs(vf - v0) / (2 * a), d
    elif program == "position_jerk_state":
        d, v0, vf, _, a, j = q[:6]
        w = abs(vf - v0)
        t = w / a + a / j if w > a * a / j else Q(2 * math.sqrt(float(w / j)))
        ramp, goal = (v0 + vf) / 2 * t, d
    elif program == "velocity_state":
        v0, a0, vf, af, _, j = q[:6]
        ramp, goal = (a0 + af) / 2 * abs(af - a0) / j, vf - v0
    else:
        return False
    return abs(goal - ramp) <= Q(1, 10**9) * max(abs(goal), abs(ramp))


def target_change(program, x):
    """The largest difference between the start and target states."""
    if program in ("velocity", "scurve"):
        return abs(x[1] - x[0])
    if program in ("position", "position_jerk"):
        return abs(x[0])
    if program == "brake":
        return max(abs(x[0]), abs(x[1]))
    if program == "velocity_state":
        return max(abs(x[2] - x[0]), abs(x[3] - x[1]))
    return max(abs(x[0]), abs(x[2] - x[1]))


def kind_of_difference(program, x, best, theirs):
    if theirs < best:
        if theirs == 0 and target_change(program, x) <= 1e-8:
            return "shorter: returns 0 for a change of at most 1e-8"
        if near_direct_ramp(program, x):
            return "shorter: target within rounding of a direct ramp, where T* jumps"
        return "shorter: other"
    if best <= 1e-8:
        return "longer: T* is at most 1e-8 s and Ruckig moves"
    if near_direct_ramp(program, x):
        return "longer: target within rounding of a direct ramp, where T* jumps"
    return "longer: other"


def ordinary(x):
    """Every nonzero number of the case is between 0.001 and 10000."""
    return all(v == 0 or 1e-3 <= abs(v) <= 1e4 for v in x)


def chunk(job):
    program, rows = job
    out = Counter()
    worst = {"binary end miss": 0.0, "Ruckig end miss": 0.0, "Ruckig past a limit": 0.0,
             "Ruckig longer than T*, relative": 0.0}
    examples = {}
    for case_id, kind, x, fields, status, theirs in rows:
        row = general_case(x) if program == "position_jerk_state" else x
        ours, ends = range_test.binary_answer(program, row, fields)
        ours = float(ours)
        best = x[4] if program == "velocity" and kind == "with_duration" else ours
        label = None
        if abs(theirs - best) > 1e-8 * max(1.0, best):
            label = kind_of_difference(program, x, best, theirs)
            out[label] += 1
            examples.setdefault(label, {"id": case_id, "x": x, "ours": ours, "theirs": theirs})
            if theirs > best:
                if theirs > 7000:
                    out["longer: of which Ruckig's duration is over 7000 s"] += 1
                else:
                    out["longer: of which on ordinary inputs"] += ordinary(x)
                    worst["Ruckig longer than T*, relative"] = max(worst["Ruckig longer than T*, relative"],
                                                                   (theirs - best) / max(best, 1e-8))
        if theirs > 7000:  # past Ruckig's documented range: counted above, its profile is not judged
            continue
        replay = ruckig_replay(program, kind, x, theirs)
        if isinstance(replay, str):
            out[replay] += 1
            continue
        their_ends, excess = replay
        out["replayed"] += 1
        mine, other = range_test.misses(ends), range_test.misses(their_ends)
        a, b = any(big for _, big in mine.values()), any(big for _, big in other.values())
        out["end misses: binary"] += a
        out["end misses: Ruckig"] += b
        out["end misses: binary only"] += a and not b
        out["end misses: Ruckig only"] += b and not a
        out["Ruckig past a limit by more than 1e-9 of it"] += excess > 1e-9
        worst["Ruckig past a limit"] = max(worst["Ruckig past a limit"], excess)
        if label and theirs < best:
            out["shorter, replayed"] += 1
            out["shorter, within the limits (1e-9) and ending within 1e-8 of the target"] += excess <= 1e-9 and not b
        if a:
            worst["binary end miss"] = max(worst["binary end miss"], *(m for m, big in mine.values() if big))
        if b:
            top = max(m for m, big in other.values() if big)
            if top > worst["Ruckig end miss"]:
                worst["Ruckig end miss"] = top
                examples["Ruckig end miss"] = {"id": case_id, "x": x, "ours": ours, "theirs": theirs, "miss": top}
        if excess > 1e-9 and excess >= worst["Ruckig past a limit"]:
            examples["Ruckig past a limit"] = {"id": case_id, "x": x, "theirs": theirs, "share": excess}
    return out, worst, examples


def main():
    record = ROOT / "docs" / "data" / "ruckig-replay.json"
    result = json.loads(record.read_text())
    with ProcessPoolExecutor() as pool:
        for program in sys.argv[1:] or PROGRAMS:
            rows = []
            for corpus in ("ci", "wide", "edges"):
                stem = WORK / f"{program}-{corpus}"
                cases = {r[0]: r for r in (line.split() for line in open(f"{stem}.txt")) if r and r[0][0] != "#"}
                answers = {r[0]: r for r in (line.split() for line in open(f"{stem}.ours"))}
                for line in open(f"{stem}.ruckig"):
                    i, status, duration, *_ = line.split()
                    mine = answers[i]
                    x = [float(v) for v in cases[i][2:]]
                    if program == "position_jerk_state":  # rows of position_jerk_general, with no acceleration at the ends
                        x = [x[0], x[1], x[3], *x[5:]]
                    timed = program in ("position", "scurve") and len(x) > 4 and x[4] != 0
                    if int(status) < 0 or mine[1] != "ok" or timed or not math.isfinite(float(duration)):
                        continue
                    rows.append((f"{corpus}:{i}", cases[i][1], x, [float(v) for v in mine[2:]], int(status),
                                 float(duration)))
            total, worst, examples, score = Counter(), {}, {}, {}
            for counts, w, e in pool.map(chunk, [(program, rows[k:k + 500]) for k in range(0, len(rows), 500)]):
                total += counts
                for name, value in w.items():
                    worst[name] = max(worst.get(name, 0.0), value)
                for name, example in e.items():  # keep the worst example of the kinds that have a size
                    size = example.get("miss", example.get("share", 0))
                    if name not in examples or size > score[name]:
                        examples[name], score[name] = example, size
            result[program] = {"cases": len(rows), "counts": dict(sorted(total.items())), "worst": worst,
                               "examples": examples}
            print(program, len(rows), dict(sorted(total.items())), worst, flush=True)
    record.write_text(json.dumps(result, indent=1) + "\n")


if __name__ == "__main__":
    main()
