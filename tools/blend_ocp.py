"""Numerical ground truth for the zone blend: the minimum-time motion A -> B -> C of a point mass with
|v| <= V and |a| <= A, on the segment AB until the circle of radius r around B, free inside it, then on BC.

Units: V = A = 1 (time in V/A, length in V^2/A). Symmetric corner, legs of length L, turn angle theta.
B is the origin, the bisector is the x-axis; AB arrives with heading -theta/2, BC leaves with +theta/2.
The motion starts at A at full speed along AB and ends at C with any speed.

    docker compose run --rm py python tools/blend_ocp.py [theta_deg r] ...
"""
import sys

import casadi as ca
import numpy as np


def solve(theta, r, L=None, n1=40, n2=120, n3=40, guess=None):
    c, s = np.cos(theta / 2), np.sin(theta / 2)
    u0, u1 = np.array([c, -s]), np.array([c, s])
    L = L if L is not None else r + 3.0
    P, Q = -r * u0, r * u1
    opti = ca.Opti()
    T1, T2, T3 = opti.variable(), opti.variable(), opti.variable()
    # Phase 1 and 3: 1D, state (distance, speed), control a in [-1, 1]
    S1, Q1, A1 = opti.variable(n1 + 1), opti.variable(n1 + 1), opti.variable(n1)
    S3, Q3, A3 = opti.variable(n3 + 1), opti.variable(n3 + 1), opti.variable(n3)
    # Phase 2: 2D, state (x, y, vx, vy), control (ax, ay)
    X, Vv, Ac = opti.variable(2, n2 + 1), opti.variable(2, n2 + 1), opti.variable(2, n2)

    def line(S, Qs, As, T, n):
        h = T / n
        for k in range(n):
            opti.subject_to(S[k + 1] == S[k] + h * (Qs[k] + Qs[k + 1]) / 2)
            opti.subject_to(Qs[k + 1] == Qs[k] + h * As[k])
        opti.subject_to(opti.bounded(-1, As, 1))
        opti.subject_to(opti.bounded(0, Qs, 1))

    line(S1, Q1, A1, T1, n1)
    line(S3, Q3, A3, T3, n3)
    h = T2 / n2
    for k in range(n2):
        opti.subject_to(X[:, k + 1] == X[:, k] + h * (Vv[:, k] + Vv[:, k + 1]) / 2)
        opti.subject_to(Vv[:, k + 1] == Vv[:, k] + h * Ac[:, k])
        opti.subject_to(ca.sumsqr(Ac[:, k]) <= 1)
    for k in range(n2 + 1):
        opti.subject_to(ca.sumsqr(Vv[:, k]) <= 1)
        opti.subject_to(ca.sumsqr(X[:, k]) <= r * r * (1 + 1e-9))
    opti.subject_to([S1[0] == 0, Q1[0] == 1, S1[-1] == L - r])
    opti.subject_to([X[:, 0] == P, Vv[:, 0] == Q1[-1] * u0])
    opti.subject_to([X[:, -1] == Q, Vv[:, -1] == Q3[0] * u1])
    opti.subject_to([S3[0] == 0, S3[-1] == L - r])
    opti.subject_to([T1 >= 1e-6, T2 >= 1e-6, T3 >= 1e-6])
    opti.minimize(T1 + T2 + T3)

    # Initial guess: brake to q, one arc of radius q^2 (or the full-speed arc-straight-arc), accelerate.
    q = min(1.0, np.sqrt(r / np.tan(theta / 2)))
    t_arc = theta * q
    opti.set_initial(T1, (L - r) / max(q, 0.3))
    opti.set_initial(T3, (L - r) / max(q, 0.3))
    opti.set_initial(T2, max(t_arc, 2 * r * c / q))
    opti.set_initial(S1, np.linspace(0, L - r, n1 + 1))
    opti.set_initial(S3, np.linspace(0, L - r, n3 + 1))
    opti.set_initial(Q1, np.linspace(1, q, n1 + 1))
    opti.set_initial(Q3, np.linspace(q, 1, n3 + 1))
    tt = np.linspace(0, 1, n2 + 1)
    chord = P[:, None] + (Q - P)[:, None] * tt
    opti.set_initial(X, chord * 0.95)
    phi = -theta / 2 + theta * tt
    opti.set_initial(Vv, q * np.vstack([np.cos(phi), np.sin(phi)]))
    if guess is not None:
        for var, val in zip((T1, T2, T3, S1, Q1, A1, S3, Q3, A3, X, Vv, Ac), guess):
            opti.set_initial(var, val)
    opti.solver("ipopt", {"print_time": False}, {"print_level": 0, "max_iter": 3000, "tol": 1e-10})
    sol = opti.solve()
    vals = [sol.value(v) for v in (T1, T2, T3, S1, Q1, A1, S3, Q3, A3, X, Vv, Ac)]
    return vals, L


def big_zone(theta, r, L):
    """Full-speed arc-straight-arc with radius 1, entering the turn at the circle."""
    c, s = np.cos(theta / 2), np.sin(theta / 2)
    return 2 * (L - r) + 2 * r * c - 2 * s + theta


def slow_arc(theta, r, L):
    """Brake to q, one arc of radius q^2 tangent at the circle, accelerate back."""
    q = np.sqrt(r / np.tan(theta / 2))
    brake = (1 - q * q) / 2
    return 2 * ((L - r - brake) + (1 - q)) + q * theta


def main():
    args = sys.argv[1:]
    pairs = [(float(args[i]), float(args[i + 1])) for i in range(0, len(args), 2)] or [
        (60, 2.0), (60, 1.0), (60, 0.5), (60, 0.2), (90, 2.0), (90, 1.0), (90, 0.5), (120, 3.0), (120, 1.0),
        (150, 1.0), (30, 0.1)]
    print("theta  r     T_opt      big_zone   slow_arc   q_in   q_min  q_out  regime")
    for deg, r in pairs:
        th = np.radians(deg)
        (T1, T2, T3, S1, Q1, A1, S3, Q3, A3, X, Vv, Ac), L = solve(th, r)
        T = T1 + T2 + T3
        speeds = np.linalg.norm(Vv, axis=0)
        fits = r >= np.tan(th / 2)
        ref = big_zone(th, r, L) if fits else slow_arc(th, r, L)
        print(f"{deg:5.0f} {r:5.2f} {T:10.6f} {big_zone(th, r, L) if fits else float('nan'):10.6f} "
              f"{slow_arc(th, r, L) if not fits else float('nan'):10.6f} {Q1[-1]:6.3f} {speeds.min():6.3f} "
              f"{Q3[0]:6.3f}  {'fits' if fits else 'tight'}  gap {T - ref:+.2e}")


if __name__ == "__main__":
    main()
