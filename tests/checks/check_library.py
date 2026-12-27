"""Tests the shared library of rattle/ffi through python/motion, against its own spec and Ruckig.

    docker compose run --rm py python tests/checks/check_library.py cases > build/library_cases.txt
    docker compose run --rm -T ruckig < build/library_cases.txt > build/library_ruckig.txt
    docker compose run --rm rattle python3 tests/checks/check_library.py check build/library_ruckig.txt

The library is loaded from MOTION_LIBRARY, or build/libmotion.so. Every planned motion is
sampled and checked: it starts at the current state, stays within the limits and ends on the
target. Durations are compared with Ruckig, used through its public interface. A case may be refused
only where its solver's spec asks for that error, and every case needs its row from Ruckig.
"""
import math
import random
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "python"))
import common  # noqa: E402
import motion  # noqa: E402

KINDS = ("fastest", "jerk", "vstate", "pstate", "position", "pjstate", "pjgeneral", "shifted")
PER_KIND = 150
SAMPLES = 97


def between(rng, low, high):
    return math.exp(rng.uniform(math.log(low), math.log(high)))


def cases():
    """(id, kind, arguments of motion.plan); p is 0 at the start, except for "shifted"."""
    rng = random.Random(20261223)
    for kind in KINDS:
        for i in range(PER_KIND):
            v, a, j = between(rng, 0.1, 20), between(rng, 0.1, 50), between(rng, 1, 500)
            d = rng.choice((-1, 1)) * between(rng, 1e-3, 100)
            v0, vf = rng.uniform(-v, v), rng.uniform(-v, v)
            a0, af = 0.0, 0.0
            if kind in ("vstate", "pjgeneral"):
                a0, af = rng.uniform(-a, a) * 0.5, rng.uniform(-a, a) * 0.5
                # Speeds that the accelerations cannot carry past the limit.
                v0 = rng.uniform(-1, 1) * max(0.0, v - a0 * a0 / (2 * j))
                vf = rng.uniform(-1, 1) * max(0.0, v - af * af / (2 * j))
            if kind == "position":
                v0 = vf = 0.0
            jerk = math.inf if kind in ("fastest", "pstate") else j
            if kind == "position" and i % 2:
                jerk = math.inf
            control = "velocity" if kind in ("fastest", "jerk", "vstate") else "position"
            p0 = 0.0
            if kind == "shifted":
                # A start away from zero: the difference of the positions is exact in binary64
                # for some cases and not for others. Every second one is rest to rest.
                p0 = rng.choice((rng.uniform(-100, 100), float(rng.randrange(-100, 100))))
                jerk = math.inf if i % 4 < 2 else j
                if i % 2:
                    v0 = vf = 0.0
            target_p = p0 + d if control == "position" else 0.0
            yield f"{kind}-{i}", kind, dict(
                current=(p0, v0, a0), target=(target_p, vf, af),
                v_max=v, a_max=a, j_max=jerk, control=control)


def oracle_line(name, kind, c):
    (p0, v0, a0), (pf, vf, af), v, a, j = c["current"], c["target"], c["v_max"], c["a_max"], c["j_max"]
    d = pf - p0
    if kind == "shifted":
        if v0 == vf == 0:
            kind = "position"
        else:
            kind = "pstate" if math.isinf(j) else "pjstate"
    if kind == "fastest":
        values = (v0, vf, a, -a, 0)
    elif kind == "jerk":
        values = (v0, vf, a, j, 0)
    elif kind == "vstate":
        values = (v0, a0, vf, af, a, j)
    elif kind == "pstate":
        values = (d, v0, vf, v, a)
    elif kind == "position":
        values = (abs(d), v, a, 0 if math.isinf(j) else j, 0)
    elif kind == "pjstate":
        values = (d, v0, vf, v, a, j)
    else:
        values = (d, v0, a0, vf, af, v, a, j)
    return " ".join([name, kind] + [repr(float(x)) for x in values])


def expected_error(name, kind, c):
    """The error that the spec of the case's solver asks for, or None."""
    _, kind, *values = oracle_line(name, kind, c).split()
    x = tuple(map(float, values))
    if kind == "fastest":
        error = common.velocity_error(kind, *x)
    elif kind == "position" and x[3] == 0:
        error = common.position_error((*x[:3], 0.0))
    else:
        error = {"jerk": common.scurve_error, "vstate": common.velocity_state_error,
                 "pstate": common.position_state_error, "position": common.position_jerk_error,
                 "pjstate": common.position_jerk_state_error,
                 "pjgeneral": common.position_jerk_general_error}[kind](x)
    return {None: None, common.INVALID: motion.InvalidInput, common.TOO_LONG: motion.TrajectoryDuration}[error]


def read_oracle(path, names):
    """Ruckig's (result, duration) for each case, and what is wrong with the file."""
    oracle, wrong = {}, []
    for line in Path(path).read_text().splitlines():
        name, result, duration, *_ = line.split()
        if name in oracle or name not in names:
            wrong.append(f"{name}: a repeated or unknown row from Ruckig")
        oracle[name] = (int(result), float(duration))
        if not math.isfinite(oracle[name][1]):
            wrong.append(f"{name}: Ruckig's duration is {duration}")
    return oracle, wrong + [f"{name}: no row from Ruckig" for name in names if name not in oracle]


def checks(c, trajectory):
    """What is wrong with a planned motion, as a list of messages. Raises ValueError for a number that is not finite."""
    (p0, v0, a0), (pf, vf, af) = c["current"], c["target"]
    v, a, j, control = c["v_max"], c["a_max"], c["j_max"], c["control"]
    T = trajectory.duration
    if not (math.isfinite(T) and T >= 0):
        raise ValueError(f"the duration is {T}")

    def sample(t):
        state = trajectory.sample(t)
        if not all(map(math.isfinite, state)):
            raise ValueError(f"the sample at {t} is {state}")
        return state

    wrong = []
    start = sample(0.0)
    if start.p != p0 or start.v != v0:
        wrong.append(f"starts at {start}, not at {c['current']}")
    if not math.isinf(j) and start.a != a0:
        wrong.append(f"starts at acceleration {start.a}, not {a0}")
    # From a start outside the limits they hold from the recovery on. Until then the speed may rise while a0 is taken away.
    back = trajectory.recovery
    first = abs(v0) + (a0 * a0 / (2 * j) if back and not math.isinf(j) else 0)
    scale_v = max(v, first, abs(vf))
    previous, before = start, 0.0
    for k in range(1, SAMPLES + 1):
        t = T * k / SAMPLES
        s = sample(t)
        if abs(s.a) > (max(a, abs(a0)) if t <= back else a) * (1 + 1e-9):
            wrong.append(f"acceleration {s.a} past {a} at {t}")
        if control == "position" and abs(s.v) > (max(v, first) if t <= back else v) * (1 + 1e-9):
            wrong.append(f"speed {s.v} past {v} at {t}")
        # Consecutive samples agree with each other.
        step = t - before
        if abs(s.v - previous.v) > a * step * (1 + 1e-6) + 1e-9 * scale_v:
            wrong.append(f"velocity jumps at {t}")
        if not math.isinf(j) and abs(s.a - previous.a) > j * step * (1 + 1e-6) + 1e-9 * a:
            wrong.append(f"jerk past {j} at {t}")
        if control == "position" and abs(s.p - previous.p) > scale_v * step * (1 + 1e-6) + 1e-9 * max(1, abs(pf)):
            wrong.append(f"position jumps at {t}")
        # With |acceleration| <= a, the position is this close to going on at the last speed.
        drift = s.p - previous.p - previous.v * step
        if abs(drift) > a * step * step / 2 * (1 + 1e-6) + 1e-9 * max(1, abs(previous.p), abs(pf)):
            wrong.append(f"position does not follow the velocity at {t}")
        previous, before = s, t
    end = sample(T)
    after = sample(math.nextafter(T, math.inf) + 1e-9)
    tolerance = 1e-6 * max(1.0, a)
    if abs(end.v - vf) > 1e-6 * max(1.0, scale_v) or abs(after.v - vf) > 1e-6 * max(1.0, scale_v):
        wrong.append(f"ends at velocity {end.v}, {after.v}, not {vf}")
    if not math.isinf(j) and max(abs(end.a - af), abs(after.a - af)) > tolerance:
        wrong.append(f"ends at acceleration {end.a}, {after.a}, not {af}")
    if control == "position" and abs(end.p - pf) > 1e-6 * max(1.0, abs(pf), scale_v * T):
        wrong.append(f"ends at position {end.p}, not {pf}")
    return wrong[:3]


def refusals():
    """Inputs that have no answer, each with the error that says so."""
    ok = dict(current=(0, 0, 0), target=(1, 0, 0), v_max=1, a_max=1, j_max=1)
    bad = motion.InvalidInput
    yield dict(ok, v_max=0), motion.NoMotion
    yield dict(ok, v_max=math.inf, a_max=math.inf, j_max=math.inf), motion.Unbounded
    yield dict(ok, target=(1e15, 0, 0), v_max=math.inf, a_max=9e8, j_max=9e8), motion.LimitRange
    yield dict(ok, v_max=-1), bad
    yield dict(ok, v_max=1e9), bad
    yield dict(ok, a_max=-1), bad
    yield dict(ok, j_max=math.nan), bad
    yield dict(ok, a_max=1e9), bad
    yield dict(ok, target=(math.nan, 0, 0)), bad
    yield dict(ok, current=(math.inf, 0, 0)), bad
    yield dict(ok, target=(1, 2, 0)), bad
    yield dict(ok, current=(0, 1e5, 0)), motion.TrajectoryDuration  # the way back alone takes longer
    yield dict(ok, j_max=math.inf, target=(1, 0, 0.5)), bad
    yield dict(ok, target=(1e6, 0, 0), v_max=1e-3), motion.TrajectoryDuration


def check(oracle_path):
    todo = list(cases())
    oracle, failures = read_oracle(oracle_path, {name: None for name, _, _ in todo})
    tally, spent, calls = Counter(), Counter(), Counter()
    if not todo:
        failures.append("no cases")
    for name, kind, c in todo:
        expected = expected_error(name, kind, c)
        row = f"{c['control']}, {'no jerk limit' if math.isinf(c['j_max']) else 'jerk limit'}"
        try:
            started = time.perf_counter()
            trajectory = motion.plan(**c)
            spent[row, kind] += time.perf_counter() - started
            calls[row, kind] += 1
        except motion.Error as error:
            tally[f"{kind}: refused ({type(error).__name__})"] += 1
            if type(error) is not expected:
                failures.append(f"{name}: refused ({type(error).__name__}), but the spec asks for "
                                f"{expected.__name__ if expected else 'a motion'}")
            continue
        outside = trajectory.recovery > 0 and (reason := motion.check(**c)) is not None and reason.rule in (17, 18, 19)
        if (expected is motion.InvalidInput) != (trajectory.recovery > 0) or trajectory.recovery > 0 and not outside or expected is motion.TrajectoryDuration:
            failures.append(f"{name}: planned, but the spec asks for {expected.__name__ if expected else 'no recovery'}")
        try:
            failures += [f"{name}: {message}" for message in checks(c, trajectory)]
            this_time = trajectory.duration
        except ValueError as error:  # motion.Error is one
            failures.append(f"{name}: {type(error).__name__}: {error}")
            continue
        tally[f"{kind}: planned"] += 1
        if name not in oracle:
            continue
        result, expected = oracle[name]
        if result not in (0, 1):
            failures.append(f"{name}: Ruckig gave no motion to compare with ({result})")
            continue
        slack = 1e-7 * max(1.0, expected)
        if outside:  # tests/checks/check_outside.py compares these: the least time back and then the least time need not be the least sum
            tally[f"{kind}: from outside the limits"] += 1
        elif this_time > expected + slack:
            tally[f"{kind}: slower than Ruckig"] += 1
            failures.append(f"{name}: takes {this_time}, Ruckig {expected}")
        elif this_time < expected - slack:
            tally[f"{kind}: faster than Ruckig"] += 1
    for c, expected in refusals():
        try:
            motion.plan(**c)
            failures.append(f"accepted {c}")
        except expected:
            tally["refused as it should be"] += 1
        except motion.Error as error:
            failures.append(f"{c}: {type(error).__name__}, expected {expected.__name__}")
    for key, count in sorted(tally.items()):
        print(f"{count:5d}  {key}")
    print("mean time of motion.plan (ctypes included; meaningless under emulation):")
    for key in sorted(spent):
        print(f"  {key[0]:28s} {key[1]:10s} {1e6 * spent[key] / calls[key]:8.0f} µs")
    for failure in failures[:25]:
        print("FAIL", failure)
    print(f"{len(failures)} failures")
    return 1 if failures else 0


if __name__ == "__main__":
    if sys.argv[1:] == ["cases"]:
        for name, kind, c in cases():
            print(oracle_line(name, kind, c))
    elif len(sys.argv) == 3 and sys.argv[1] == "check":
        sys.exit(check(sys.argv[2]))
    else:
        sys.exit(__doc__)
