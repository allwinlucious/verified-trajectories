"""Velocity control: a belt speeds up to 0.5 m/s, wherever it is then."""
import motion

# only the velocity and acceleration of the target count; v_max is not read here
belt = motion.plan(current=(0, 0, 0), target=(0, 0.5, 0), v_max=1, a_max=2, j_max=10, control="velocity")

print(f"at speed after {belt.duration:.4f} s")
for t in (0.2, belt.duration, belt.duration + 1):  # from its end on it keeps its speed
    p, v, _ = belt.sample(t)
    print(f"at {t:.4f} s: {p:.4f} m, {v:.4f} m/s")
