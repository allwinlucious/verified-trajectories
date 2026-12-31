"""One joint to a position: the fastest 1 m move within the limits, and its state at any time from its start on."""
import motion

# a state is (position, velocity, acceleration)
move = motion.plan(current=(0, 0, 0), target=(1, 0, 0), v_max=1, a_max=3, j_max=20)

print(f"the move takes {move.duration:.4f} s")
for t in (0.25, 0.5, 0.75):
    p, v, a = move.sample(t)
    print(f"at {t:.4f} s: {p:.4f} m, {v:.4f} m/s, {a:.4f} m/s^2")
