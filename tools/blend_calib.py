"""Checks the velocity-space calibration of spec/blend.md on a fine grid (units V = A = 1):

    G(q, phi) = q^2 (2 - q)^2 Kt(phi),
    Kt = phi - sin(phi) between the knees -am and ap, constant out to ±pi/2, then linear to a common value at ±pi.

Zone:  (4q(2-q)(1-q) Kt)^2 + (q(2-q)^2 Kt')^2 <= (1 - q cos phi)^2   for q in [0, 1], phi in [-pi, pi]
Legs:  4 q(2-q) |Kt| <= 1                                            (so |dG/dq| <= 1 - q)

    docker compose run --rm py python tools/blend_calib.py
"""
import numpy as np


def K(x):
    return x - np.sin(x)


def make(ap, am):
    kp, km = K(ap), -K(am)
    m, h2 = (kp + km) / 2, np.pi / 2
    sp, sm = (m - kp) / h2, (km - m) / h2

    def kt(f):
        return np.where(f > h2, kp + sp * (f - h2), np.where(f > ap, kp,
               np.where(f < -h2, km + sm * (f + h2), np.where(f < -am, km, K(f)))))

    def dkt(f):
        return np.where(f > h2, sp, np.where(f > ap, 0.0,
               np.where(f < -h2, sm, np.where(f < -am, 0.0, 1 - np.cos(f)))))
    return kt, dkt


def main():
    q = np.linspace(0, 1, 2001)[:, None]
    phi = np.linspace(-np.pi, np.pi, 4001)[None, :]
    dh, hq = 4 * q * (2 - q) * (1 - q), q * (2 - q) ** 2
    knees = np.radians(np.linspace(0.5, 59.5, 60))
    worst = -np.inf
    for ap in knees:
        for am in knees:
            kt, dkt = make(ap, am)
            excess = (np.hypot(dh * kt(phi), hq * dkt(phi)) - (1 - q * np.cos(phi))).max()
            worst = max(worst, excess)
    legs = 4 * K(np.pi / 3)
    print(f"zone: largest excess over {len(knees)**2} knee pairs in [0.5°, 59.5°]: {worst:.3g} (must be <= 0)")
    print(f"legs: 4 K(60°) = {legs:.4f} (must be <= 1)")
    assert worst <= 1e-12 and legs <= 1


if __name__ == "__main__":
    main()
