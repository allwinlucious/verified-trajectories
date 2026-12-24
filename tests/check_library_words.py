"""Tests that the shared library refuses words that are not a trajectory.

    MOTION_LIBRARY=rattle/bazel-bin/ffi/motion_shared python3 tests/check_library_words.py

`sample` and `duration` take any words. A word of infinity or NaN, a row that is not one of the
seven, or a flip other than 0 or 1 is not a trajectory, and both must answer InvalidInput for it (`specs.Wellformed` in
rattle/motion/specs/Lib.antt). Before that rule the exact arithmetic read such a word as a number of
size 2^1024 or more and returned made-up finite values. Trajectories that `plan` made must still be
sampled.
"""
import ctypes
import math
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
import motion  # noqa: E402

WORDS = ("p0", "v0", "a0", "pf", "vf", "af", "j", "lim", "w0", "w1", "w2", "w3", "w4")
INF = 0x7FF0000000000000
NAN = 0x7FF8000000000000
SIGN = 0x8000000000000000
# Infinity and NaNs of either sign, quiet and signalling, and the last NaN.
BAD = {"+inf": INF, "-inf": INF | SIGN, "nan": NAN, "-nan": NAN | SIGN, "snan": INF | 1,
       "last-nan": 0x7FFFFFFFFFFFFFFF, "-last-nan": 0xFFFFFFFFFFFFFFFF}


def bits(x):
    return struct.unpack("<Q", struct.pack("<d", x))[0]


def forged(row=0, flip=0, **words):
    raw = motion._Trajectory()
    raw.row, raw.flip = row, flip
    for name, value in words.items():
        raw.words[WORDS.index(name)] = value
    return motion.Trajectory(raw)


def copy(trajectory):
    raw = motion._Trajectory()
    ctypes.memmove(ctypes.byref(raw), ctypes.byref(trajectory._raw), ctypes.sizeof(raw))
    return motion.Trajectory(raw)


def answer(call):
    """The value, or the name of the error."""
    try:
        return call()
    except motion.Error as error:
        return type(error).__name__


def refused(trajectory):
    """Both functions refuse the words."""
    return [f"{name} answered {got!r}"
            for name, got in (("duration", answer(lambda: trajectory.duration)),
                              ("sample(0)", answer(lambda: trajectory.sample(0.0))),
                              ("sample(1)", answer(lambda: trajectory.sample(1.0))))
            if got != "InvalidInput"]


def planned():
    """One motion of every row."""
    inf = math.inf
    return {
        0: motion.plan((0, 0, 0), (0, 1, 0), 1, 1, inf, "velocity"),
        1: motion.plan((0, 0, 0.25), (0, 1, 0), 1, 1, 1, "velocity"),
        2: motion.plan((0, 0.5, 0), (1, 0, 0), 1, 1, inf),
        3: motion.plan((0, 0, 0.25), (1, 0, 0), 1, 1, 1),
        4: motion.plan((0, 0, 0), (1, 0, 0), 1, 1, 1),
        5: motion.plan((0, 0, 0), (1, 0, 0), 1, 1, inf),
        6: motion.plan((0, 0, 0), (0, 1, 0), 1, 1, 1, "velocity"),
    }


def check():
    failures = []
    checked = 0

    def expect(name, problems):
        nonlocal checked
        checked += 1
        failures.extend(f"{name}: {problem}" for problem in problems)

    # The forged words of the review.
    expect("row 0, j = inf, w1 = inf", refused(forged(j=INF, w1=INF)))
    expect("row 0, j = 4, w1 = inf", refused(forged(j=bits(4.0), w1=INF)))
    expect("row 0, j = 4, w1 = nan", refused(forged(j=bits(4.0), w1=NAN)))
    expect("row 0, j = nan", refused(forged(j=NAN)))

    plans = planned()
    for row, trajectory in plans.items():
        if trajectory._raw.row != row:
            expect(f"planned row {row}", [f"plan used row {trajectory._raw.row}"])
        # What plan made is sampled, before and after the end.
        answers = [answer(lambda: (trajectory.duration,))]
        answers += [answer(lambda: trajectory.sample(t)) for t in (0.0, 0.5, 1e3)]
        expect(f"planned row {row}",
               [f"answered {got!r}" for got in answers
                if isinstance(got, str) or not all(map(math.isfinite, got))])
        # One word of it changed to infinity or NaN is refused, whichever word.
        for index, name in enumerate(WORDS):
            for kind, word in BAD.items():
                broken = copy(trajectory)
                broken._raw.words[index] = word
                expect(f"row {row}, {name} = {kind}", refused(broken))
        # So is a row that does not exist.
        for other in (7, 8, 99, 2**31, 2**32 - 1):
            broken = copy(trajectory)
            broken._raw.row = other
            expect(f"row {row} relabelled {other}", refused(broken))
        # And a flip that is neither 0 nor 1.
        for flip in (2, 3, 2**31, 2**32 - 1):
            broken = copy(trajectory)
            broken._raw.flip = flip
            expect(f"row {row}, flip = {flip}", refused(broken))

    for failure in failures:
        print(failure)
    print(f"{checked} checks, {len(failures)} failures")
    return 1 if failures or not checked else 0


if __name__ == "__main__":
    sys.exit(check())
