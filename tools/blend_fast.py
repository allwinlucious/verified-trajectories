"""The fastest blend through a zone the turn fits in, for any corner angle (spec/blend.md, scenario 1).

Units V = A = 1. The extra time over the straight-line time (L1 + L2 - 2r + 2 r cos(θ/2)) / V is (V/A) * D(θ):

- θ <= 120°: full-speed arc - straight - arc, D = θ - 2 sin(θ/2).
- θ > 120°: in velocity space the optimal curve brakes on AB to speed q0, follows a catenary of the cost
  (1 - v_x)|dv|, 1 - v_x = C cosh((v_y - y0)/C), joins the full-speed circle tangentially at angle φ1 from the
  bisector, and runs along it to full speed on the bisector; then the mirror image. Four equations fix
  (q0, φ1, C, y0): the catenary passes through the start and is tangent to the circle at φ1, and the start
  satisfies the transversality condition for the braking cost (1 - q0)^2 / 2.

Stopping doesn't pay. The natural stop-and-go plan (brake to rest at P, speed up along the bisector, turn onto BC
at full speed) costs 1 + θ/2 - sin(θ/2), more than D(θ) at every angle; and the direct numerical optimum
(tools/blend_ocp.py) never comes near rest in a zone the turn fits in.

    docker compose run --rm py python tools/blend_fast.py
"""
import numpy as np
from scipy.optimize import fsolve


def _resid(z, th):
    q0, phi1, C, y0 = z
    c, s = np.cos(th / 2), np.sin(th / 2)
    e_start, e_touch = (-q0 * s - y0) / C, (-np.sin(phi1) - y0) / C
    t = np.array([-np.sinh(e_start), 1.0])
    t /= np.linalg.norm(t)
    return [1 - q0 * c - C * np.cosh(e_start),
            1 - np.cos(phi1) - C * np.cosh(e_touch),
            -np.sinh(e_touch) - np.tan(phi1),
            (1 - q0 * c) * (t @ np.array([c, -s])) + (1 - q0)]


def _cost(z, th):
    q0, phi1, C, y0 = z
    F = lambda y: C * ((y - y0) / 2 + C / 4 * np.sinh(2 * (y - y0) / C))  # ∫ w ds along the catenary
    return 2 * ((1 - q0) ** 2 / 2 + F(-np.sin(phi1)) - F(-q0 * np.sin(th / 2)) + (phi1 - np.sin(phi1)))


def catenary_table(degrees):
    """D(θ) and the curve's parameters for θ > 120°, by continuation from a solution at 165°."""
    out, z = {}, np.array([0.9301, np.radians(40.74), 0.1836, -0.5095])
    up = sorted(d for d in degrees if d >= 165)
    down = sorted((d for d in degrees if d < 165), reverse=True)
    for branch in (up, down):
        z_b, prev = z.copy(), 165.0
        for deg in branch:
            for step in np.linspace(prev, deg, max(2, int(abs(deg - prev) / 0.25) + 1))[1:]:
                z_b = fsolve(_resid, z_b, args=(np.radians(step),))
            prev = deg
            th = np.radians(deg)
            if not (0 < z_b[0] < 1 and 0 < z_b[1] < th / 2 and z_b[2] > 0):
                raise RuntimeError(f"no catenary solution at {deg}°")
            out[deg] = (_cost(z_b, th), *z_b)
    return out


def main():
    degs = [121, 125, 130, 140, 150, 160, 165, 170, 175, 178]
    table = catenary_table(degs)
    print("θ      D (fastest)   D (full speed)   saved     q0      φ1")
    for deg in degs:
        th = np.radians(deg)
        D, q0, phi1, C, y0 = table[deg]
        full = th - 2 * np.sin(th / 2)
        print(f"{deg:4d}°  {D:.6f}      {full:.6f}         {(full - D):.2e}  {q0:.4f}  {np.degrees(phi1):5.2f}°")
    assert all(table[d][0] < 1 + np.radians(d) / 2 - np.sin(np.radians(d) / 2) for d in degs), "stop-and-go would be faster"


if __name__ == "__main__":
    main()
