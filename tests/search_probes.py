"""How many numbers a search of the solvers can try, counted on a model of its probe rule.

    docker compose run --rm py python tests/search_probes.py            # the largest counts
    docker compose run --rm py python tests/search_probes.py compare    # is the pattern's search still the shipped one?

Every search over binary64 words keeps a bracket (lo, hi) and ends at hi == lo + 1. The next probe is the guess
when it lies inside, else a growing step from the end that the guess lies beyond, else the midpoint (`pick` in
rattle/ramps/src/motion.rt, and its copies; docs/determinism-and-running-time.md lists them). The step grows
eightfold up to a cap in most crates.

`worst` is the largest number of probes over every answer and every guess, by recursion on the rule. `count`
follows one answer. Both run the model below, not the compiled code. The counted search of
rattle/determinism_and_steps proves a bound for the eightfold rule, and tests/test_search_probes.py checks the
model against that package. `compare` prints whether the package's `pick` and `search` still have the text of
the ones in rattle/ramps, but for the counter of steps that only the shipped `search` has; it never fails, since the search of ramps may change.
"""
import re
import struct
import sys
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHIPPED = ROOT / "rattle" / "ramps" / "src" / "motion.rt"
COUNTED = ROOT / "rattle" / "determinism_and_steps" / "src" / "counted.rt"
EIGHTFOLD = (8, 2 ** 59)  # factor, and the step from which it no longer grows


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
    ("multi_axis, a duration factor: (0, word of 1e9)", word(1e9), EIGHTFOLD),
    ("multi_axis, a stretch: (0, word of 8192)", word(8192.0), EIGHTFOLD),
    ("multi_axis, a path speed: (word of 1e-6, word of 1e9)", word(1e9) - word(1e-6), EIGHTFOLD),
]


def body(text, name):
    """The body of the function `name`, without comments, with single spaces; None if there is none."""
    text = re.sub(r"//[^\n]*", "", text)
    start = re.search(rf"\bfn {name}\b", text)
    opening = start and re.search(r"\n\{\n", text[start.start():])
    if not opening:
        return None
    i = first = opening.start() + start.start() + 1
    depth = 0
    while i < len(text):
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        i += 1
        if depth == 0:
            return " ".join(text[first:i].split())
    return None


def uncounted(text):
    """A body of the shipped search without its counter of steps, which the counted copy does not have: the line that adds
    one for a probe, and `work` as the last argument of a call."""
    if text is None:
        return None
    return text.replace("*work = work.saturating_add(1); ", "").replace(", work)", ")")


def same_text(shipped, counted):
    """Lines that say how the counted copy differs from the shipped search; none when it does not."""
    lines = []
    if body(shipped, "pick") is None or body(shipped, "search") is None:
        return ["the shipped file has no `pick` or no `search`"]
    if body(counted, "pick") != body(shipped, "pick"):
        lines.append("`pick` of the counted copy is not the text of the shipped `pick`")
    if body(counted, "search") != uncounted(body(shipped, "search")):
        lines.append("`search` of the counted copy is not the text of the shipped `search`")
    return lines


def main(arguments=()):
    if list(arguments) == ["compare"]:
        lines = same_text(SHIPPED.read_text(), COUNTED.read_text())
        for line in lines:
            print(line)
        print(f"{len(lines)} differences between {COUNTED.relative_to(ROOT)} and {SHIPPED.relative_to(ROOT)}")
        return 0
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
    sys.exit(main(sys.argv[1:]))
