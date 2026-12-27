"""The exact arithmetic of a motion given as phases of constant jerk, for the checkers.

It states no limit and no tolerance: each checker demands its own of what `integrate` hands it.
"""
from fractions import Fraction as Q

HALF, SIXTH = Q(1, 2), Q(1, 6)


def integrate(phases, x, v, a):
    """Drives (duration, jerk) pairs from (x, v, a) exactly. Every number is an int or a Fraction.

    For each phase: (duration, jerk, x, v, a, turn), with the state at its end. `turn` is the speed where the
    acceleration passes zero strictly inside the phase, its only extreme there, or None."""
    for t, jerk in phases:
        zero = Q(-a, jerk) if jerk else 0                  # when the acceleration passes zero
        turn = v + a*zero*HALF if 0 < zero < t else None
        x += t*(v + t*(a*HALF + t*jerk*SIXTH))
        v += t*(a + t*jerk*HALF)
        a += jerk*t
        yield t, jerk, x, v, a, turn
