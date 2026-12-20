"""Numerical ground truth for the zone blend with the jerk limit everywhere (spec/blend.md).

Point mass with |v| <= V, |a| <= A, |j| <= J (units V = A = 1, so J is in A^2/V). On AB until the circle of radius r
around B, free inside it, then on BC. Cruise at full speed with zero acceleration at A and C. Acceleration is
continuous everywhere, including at the circle.

    docker compose run --rm py python tools/blend_ocp_jerk.py [theta_deg r J] ...
"""
import sys

import casadi as ca
import numpy as np


def solve(theta, r, J, L=None, n1=50, n2=160, n3=50):
    c, s = np.cos(theta / 2), np.sin(theta / 2)
    u0, u1 = np.array([c, -s]), np.array([c, s])
    L = L if L is not None else r + 4.0
    P, Q = -r * u0, r * u1
    o = ca.Opti()
    T1, T2, T3 = o.variable(), o.variable(), o.variable()

    def line(n, T):
        S, Qs, As, Js = o.variable(n + 1), o.variable(n + 1), o.variable(n + 1), o.variable(n)
        h = T / n
        for k in range(n):
            o.subject_to(S[k + 1] == S[k] + h * Qs[k] + h * h / 2 * As[k] + h ** 3 / 6 * Js[k])
            o.subject_to(Qs[k + 1] == Qs[k] + h * As[k] + h * h / 2 * Js[k])
            o.subject_to(As[k + 1] == As[k] + h * Js[k])
        o.subject_to(o.bounded(-J, Js, J))
        o.subject_to(o.bounded(-1, As, 1))
        o.subject_to(o.bounded(0, Qs, 1))
        return S, Qs, As, Js

    S1, Q1, A1, J1 = line(n1, T1)
    S3, Q3, A3, J3 = line(n3, T3)
    X, Vv, Ac, Jc = o.variable(2, n2 + 1), o.variable(2, n2 + 1), o.variable(2, n2 + 1), o.variable(2, n2)
    h = T2 / n2
    for k in range(n2):
        o.subject_to(X[:, k + 1] == X[:, k] + h * Vv[:, k] + h * h / 2 * Ac[:, k] + h ** 3 / 6 * Jc[:, k])
        o.subject_to(Vv[:, k + 1] == Vv[:, k] + h * Ac[:, k] + h * h / 2 * Jc[:, k])
        o.subject_to(Ac[:, k + 1] == Ac[:, k] + h * Jc[:, k])
        o.subject_to(ca.sumsqr(Jc[:, k]) <= J * J)
    for k in range(n2 + 1):
        o.subject_to(ca.sumsqr(Vv[:, k]) <= 1)
        o.subject_to(ca.sumsqr(Ac[:, k]) <= 1)
        o.subject_to(ca.sumsqr(X[:, k]) <= r * r * (1 + 1e-9))
    o.subject_to([S1[0] == 0, Q1[0] == 1, A1[0] == 0, S1[-1] == L - r])
    o.subject_to([X[:, 0] == P, Vv[:, 0] == Q1[-1] * u0, Ac[:, 0] == A1[-1] * u0])
    o.subject_to([X[:, -1] == Q, Vv[:, -1] == Q3[0] * u1, Ac[:, -1] == A3[0] * u1])
    o.subject_to([S3[0] == 0, S3[-1] == L - r, Q3[-1] == 1, A3[-1] == 0])
    o.subject_to([T1 >= 1e-6, T2 >= 1e-6, T3 >= 1e-6])
    o.minimize(T1 + T2 + T3)
    q = min(1.0, np.sqrt(r / np.tan(theta / 2)))
    o.set_initial(T1, (L - r) / max(q, 0.3) + 1)
    o.set_initial(T3, (L - r) / max(q, 0.3) + 1)
    o.set_initial(T2, max(theta * q, 2 * r * c / q) + 1)
    o.set_initial(S1, np.linspace(0, L - r, n1 + 1))
    o.set_initial(S3, np.linspace(0, L - r, n3 + 1))
    o.set_initial(Q1, np.linspace(1, q, n1 + 1))
    o.set_initial(Q3, np.linspace(q, 1, n3 + 1))
    tt = np.linspace(0, 1, n2 + 1)
    o.set_initial(X, (P[:, None] + (Q - P)[:, None] * tt) * 0.95)
    phi = -theta / 2 + theta * tt
    o.set_initial(Vv, q * np.vstack([np.cos(phi), np.sin(phi)]))
    o.solver("ipopt", {"print_time": False}, {"print_level": 0, "max_iter": 5000, "tol": 1e-9})
    sol = o.solve()
    T = sol.value(T1 + T2 + T3)
    speeds = np.linalg.norm(sol.value(Vv), axis=0)
    return T, L, sol.value(Q1)[-1], speeds.min()


def no_jerk_bound(theta, r, L):
    """The proved speed-and-acceleration time (zone_isLeast), a lower bound when it applies."""
    return 2 * (L - r) + 2 * r * np.cos(theta / 2) + theta - 2 * np.sin(theta / 2)


def main():
    a = sys.argv[1:]
    cases = [(float(a[i]), float(a[i + 1]), float(a[i + 2])) for i in range(0, len(a), 3)] or [
        (60, 2.0, 1.0), (60, 2.0, 4.0), (60, 2.0, 20.0), (90, 3.0, 1.0), (90, 3.0, 4.0), (90, 3.0, 20.0),
        (90, 0.5, 4.0), (150, 6.0, 4.0)]
    print("theta  r     J      T_jerk     T_noJerk   extra    q_in   q_min")
    for deg, r, J in cases:
        th = np.radians(deg)
        T, L, qin, qmin = solve(th, r, J)
        nj = no_jerk_bound(th, r, L) if r >= np.tan(th / 2) else float("nan")
        print(f"{deg:5.0f} {r:5.2f} {J:6.2f} {T:10.5f} {nj:10.5f} {T - nj:+8.4f} {qin:6.3f} {qmin:6.3f}")


if __name__ == "__main__":
    main()
