"""Test fixture for the strict profile checker. Reads cases on stdin.

This high-precision reference only generates known-good test data.
"""

import argparse
import math
import sys
from decimal import Decimal as D, localcontext
from fractions import Fraction as Q


def decimal(value):
    return D(value.numerator) / D(value.denominator)


def ramp_fields(amount, limit, slope, requested):
    if amount == 0:
        return float(requested), 0.0, 0.0
    if requested:
        # Decide feasibility exactly, independently of the numerical root.
        midpoint = min(slope * requested / 2, limit)
        if midpoint * (requested - midpoint / slope) < amount:
            return None
    d, m, k, t = map(decimal, (amount, limit, slope, requested))
    if requested:
        r = 2*d / (k * (t + max(D(0), t*t - 4*d/k).sqrt()))
    elif amount * slope <= limit**2:
        r = (d/k).sqrt()
        t = 2*r
    else:
        r = m/k
        t = d/m + r
    return float(t), min(float(r), float(t)*0.5), float(k)


def scurve_error(v0, vf, a_max, j_max, t_f):
    if not all(map(math.isfinite, (v0, vf, a_max, j_max))) or not all(1e-6 <= x < 1e9 for x in (a_max, j_max)):
        return "ErrorInvalidInput"
    if t_f != 0 and not (math.isfinite(t_f) and t_f >= 1e-9):
        return "ErrorInvalidInput"
    change, a, j = abs(Q(vf) - Q(v0)), Q(a_max), Q(j_max)
    ramp = min(Q(3500), a / j)
    if t_f > 7e3 or change > j * ramp * (7000 - ramp):
        return "ErrorTrajectoryDuration"
    return None


def ramp_profile(program, inputs):
    position = program == "position"
    if not position and (error := scurve_error(*inputs)):
        return error, 0, 0, 0, 0, 0
    x, y, a, j, requested = map(Q, inputs)
    fields = ramp_fields(x, y, a, requested) if position else ramp_fields(abs(y-x), a, j, requested)
    if fields is None:
        return "none", 0, 0, 0, 0, 0
    t, r, k = fields
    if not position and y < x:
        k = -k
    change = (k*r)*(t-r)
    return "ok", t, r, k, change if position else inputs[0] + change, 0


def position_jerk_profile(inputs):
    distance, v_max, a_max, j_max = map(D.from_float, inputs[:4])
    if not distance:
        return "ok", 0, 0, 0, 0, 0, 0, 0
    ramp_at_limit = a_max/j_max
    r = min(ramp_at_limit, (v_max/j_max).sqrt())
    h = max(D(0), v_max/a_max-r)
    rise = 2*r+h
    if distance >= v_max*rise:
        c = distance/v_max-rise
    elif distance <= 2*a_max**3/j_max**2:
        r = (distance/(2*j_max)) ** (D(1)/3)
        h = c = D(0)
    else:
        r = ramp_at_limit
        rise = (r + (r*r + 4*distance/a_max).sqrt()) / 2
        h = rise - 2*r
        c = D(0)
    r, h, c, k = map(float, (r, h, c, j_max))
    return "ok", r, h, c, k, ((k*r)*(r+h))*((2*r+h)+c), 0, 0


def round_down(value):
    rounded = float(value)
    return math.nextafter(rounded, 0) if D.from_float(rounded) > value else rounded


def brake_profile(inputs):
    v0, a0, limit, jerk, _ = map(Q, inputs)
    remainder = v0 + a0*abs(a0)/(2*jerk)
    if remainder == 0:
        opposite_jerk = -jerk if a0 > 0 else jerk if a0 < 0 else Q(0)
        phases = [round_down(decimal(abs(a0)/jerk)), float(opposite_jerk), 0, 0, 0, 0, 0, 0]
    else:
        direction = -1 if remainder > 0 else 1
        b = direction*a0
        square = -direction*jerk*v0 + b*b/2
        peak = decimal(min(square, limit**2)).sqrt()
        if b >= 0:
            up = decimal((min(square, limit**2) - b*b)/jerk) / (peak + decimal(b))
        else:
            up = (peak - decimal(b)) / decimal(jerk)
        hold = decimal(max(Q(0), square-limit**2)/(jerk*limit))
        down = peak / decimal(jerk)
        k = float(direction*jerk)
        phases = [round_down(up), k, round_down(hold), 0, round_down(down), -k, 0, 0]
    v, a = inputs[:2]
    for d, j in zip(phases[::2], phases[1::2]):
        next_a = a + j*d
        v = v + (a + next_a)*(d*0.5)
        a = next_a
    return "ok", *phases, v, a


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("program", choices=("position", "scurve", "position_jerk", "brake"))
    args = parser.parse_args()
    with localcontext() as ctx:
        ctx.prec = 100
        for line in sys.stdin:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            case_id, _, *values = line.split()
            inputs = tuple(map(float, values))
            if args.program == "position_jerk":
                result = position_jerk_profile(inputs)
            elif args.program == "brake":
                result = brake_profile(inputs)
            else:
                result = ramp_profile(args.program, inputs)
            print(case_id, *result)


if __name__ == "__main__":
    main()
