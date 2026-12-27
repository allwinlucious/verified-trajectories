"""Velocity control: from 0.5 m/s forwards to 0.8 m/s backwards. There is no target position."""
import motion

turn = motion.plan(current=(0, 0.5, 0), target=(0, -0.8, 0), v_max=1, a_max=2, j_max=10, control="velocity")
print(f"the new speed is reached after {turn.duration:.3f} s")
for t in (0, turn.duration / 2, turn.duration, turn.duration + 1):     # after the end it goes on at -0.8 m/s
    p, v, a = turn.sample(t)
    print(f"t = {t:.3f} s: p = {p:.3f}, v = {v:.3f}, a = {a:.3f}")
