"""How many numbers a search of the solvers can try, counted on a model of its probe rule.

    docker compose run --rm py python tests/search_probes.py

Every search over binary64 words keeps a bracket (lo, hi) and ends at hi == lo + 1. The next probe is the guess
when it lies inside, else a growing step from the end that the guess lies beyond, else the midpoint (`pick` in
rattle/ramps/src/motion.rt, and its copies; docs/determinism-and-running-time.md lists them). The step grows
eightfold up to a cap in most crates and doubles in fixed_duration and moving_axes.

`worst` is the largest number of probes over every answer and every guess, by recursion on the rule. `count`
follows one answer. Both run the model below, not the compiled code: tests/test_search_probes.py checks that the
model has the constants of the sources, and the counted search of rattle/determinism_and_steps proves a bound
for the eightfold rule.
"""
import struct
import sys
from functools import lru_cache

EIGHTFOLD = (8, 2 ** 59)  # factor, and the step from which it no longer grows
EIGHTFOLD_MULTI_AXIS = (8, 2 ** 60)
DOUBLING = (2, 2 ** 61)


def word(x):
    """The binary64 word of a number, as the searches count."""
    return struct.unpack("<Q", struct.pack("<d", x))[0]


def pick(lo, hi, guess, step, rule):
    factor, cap = rule
    wider = step * factor if step < cap else step
    if guess <= lo:
        return (lo + step, wider) if step < hi - lo else ((lo + hi) // 2, step)
    if guess >= hi:
        return (hi - step, wider) if step < hi - lo else ((lo + hi) // 2, step)
    return guess, step


def count(answer, guess, lo, hi, rule):
    """The probes of a search whose test holds up to the word `answer` (lo <= answer < hi)."""
    probes, step = 0, 1
    while hi != lo + 1:
        mid, step = pick(lo, hi, guess, step, rule)
        probes += 1
        if mid <= answer:
            lo = mid
        else:
            hi = mid
    assert lo == answer
    return probes


def worst(width, rule):
    """(probes, answer, guess) of the longest search over a bracket (0, width) with the first step 1."""
    factor, cap = rule

    @lru_cache(maxsize=None)
    def outside(w, step):
        """Longest search once the guess is at or beyond an end: (probes, how far the answer is from that end)."""
        if w == 1:
            return 0, 0
        wider = step * factor if step < cap else step
        if step < w:
            on, far = outside(w - step, wider)  # the answer is beyond the probe
            back, near = halving(step)  # it is before the probe
            return (1 + on, step + far) if on >= back else (1 + back, near)
        return halving(w)

    @lru_cache(maxsize=None)
    def halving(w):
        """Longest run of midpoints over w words: (probes, offset of the answer from the low end)."""
        if w == 1:
            return 0, 0
        low, high = w // 2, w - w // 2
        a, b = halving(low), halving(high)
        return (1 + b[0], low + b[1]) if b[0] >= a[0] else (1 + a[0], a[1])

    # The guess at the low end, the high end, or one word inside either end.
    best = (outside(width, 1)[0], outside(width, 1)[1], 0)
    inner = outside(width - 1, 1)
    if 1 + inner[0] > best[0] and width > 2:
        best = (1 + inner[0], 1 + inner[1], 1)
    probes, answer, guess = best
    assert count(answer, guess, 0, width, rule) == probes, (probes, answer, guess)
    return probes, answer, guess


# The brackets of the first call of each search: name, width in words, rule.
RANGES = [
    ("ramps, position_jerk_state, position_jerk_general: (0, word of 2^44)", word(2.0 ** 44), EIGHTFOLD),
    ("motion sample and duration: (0, word of infinity)", word(float("inf")), EIGHTFOLD),
    ("multi_axis, a duration factor: (0, word of 1e9)", word(1e9), EIGHTFOLD_MULTI_AXIS),
    ("multi_axis, a stretch: (0, word of 8192)", word(8192.0), EIGHTFOLD_MULTI_AXIS),
    ("multi_axis, a path speed: (word of 1e-6, word of 1e9)", word(1e9) - word(1e-6), EIGHTFOLD_MULTI_AXIS),
    ("fixed_duration: (0, word of 2^52)", word(2.0 ** 52), DOUBLING),
    ("fixed_duration: (0, twice the word of 2^52)", 2 * word(2.0 ** 52) - 1, DOUBLING),
    ("moving_axes: (0, word of 7000, plus 1)", word(7000.0) + 1, DOUBLING),
]


def main():
    print(f"{'bracket of the first call':70s} {'probes':>6s}  answer (word), guess")
    for name, width, rule in RANGES:
        probes, answer, guess = worst(width, rule)
        print(f"{name:70s} {probes:6d}  {answer}, {guess}")
    one = word(1.0)
    print(f"a duration of 1 s in (0, word of 2^44) with a guess of 0: {count(one, 0, 0, word(2.0 ** 44), EIGHTFOLD)}"
          f" probes; with the right guess: {count(one, one, 0, word(2.0 ** 44), EIGHTFOLD)};"
          f" with a guess one word off: {count(one, one + 1, 0, word(2.0 ** 44), EIGHTFOLD)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
