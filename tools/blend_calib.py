"""Checks the velocity-space calibration of spec/blend.md on a fine grid (units V = A = 1):

    G(q, phi) = q^2 (2 - q)^2 Kt(phi) + q^2 (1 - q)^2 Mt(phi),
    Kt from K = phi - sin(phi), Mt from M = K (cos(phi) - 1/2): the profile between the knees -am and ap,
    constant out to ±pi/2, then linear to a common value at ±pi.

Zone:  (dG/dq)^2 + (dG/dphi / q)^2 <= (1 - q cos phi)^2   for q in [0, 1], phi in [-pi, pi]
Legs:  |dG/dq| <= 1 - q

    docker compose run --rm py python tools/blend_calib.py
"""
import numpy as np


def K(x):
    return x - np.sin(x)


def M(x):
    return K(x) * (np.cos(x) - 0.5)


def dM(x):
    return (1 - np.cos(x)) * (np.cos(x) - 0.5) - K(x) * np.sin(x)


def make(f, df, ap, am):
    kp, km = f(ap), -f(am)
    m, h2 = (kp + km) / 2, np.pi / 2
    sp, sm = (m - kp) / h2, (km - m) / h2

    def val(x):
        return np.where(x > h2, kp + sp * (x - h2), np.where(x > ap, kp,
               np.where(x < -h2, km + sm * (x + h2), np.where(x < -am, km, f(x)))))

    def der(x):
        return np.where(x > h2, sp, np.where(x > ap, 0.0,
               np.where(x < -h2, sm, np.where(x < -am, 0.0, df(x)))))
    return val, der


def main():
    q = np.linspace(0, 1, 1001)[:, None]
    phi = np.linspace(-np.pi, np.pi, 2001)[None, :]
    dh, hq = 4 * q * (2 - q) * (1 - q), q * (2 - q) ** 2
    dm, mq = 2 * q * (1 - q) * (1 - 2 * q), q * (1 - q) ** 2
    knees = np.radians(np.linspace(0, 60, 61))
    worst = legs = -np.inf
    for ap in knees:
        for am in knees:
            kt, dkt = make(K, lambda x: 1 - np.cos(x), ap, am)
            mt, dmt = make(M, dM, ap, am)
            radial = dh * kt(phi) + dm * mt(phi)
            excess = (np.hypot(radial, hq * dkt(phi) + mq * dmt(phi)) - (1 - q * np.cos(phi))).max()
            worst = max(worst, excess)
            legs = max(legs, (np.abs(radial) - (1 - q)).max())
    print(f"zone: largest excess over {len(knees)**2} knee pairs in [0°, 60°]: {worst:.3g} (must be <= 0)")
    print(f"legs: largest excess: {legs:.3g} (must be <= 0)")
    assert worst <= 1e-12 and legs <= 1e-12


if __name__ == "__main__":
    main()
