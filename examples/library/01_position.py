"""One joint to a position: from rest at 0 m to rest at 1 m, as fast as the limits allow."""
import motion

# a state is (position, velocity, acceleration)
move = motion.plan(current=(0, 0, 0), target=(1, 0, 0), v_max=1, a_max=3, j_max=20)
print(f"duration {move.duration:.3f} s")
for t in (0.1, 0.5, 1.0, 1.4):
    p, v, a = move.sample(t)
    print(f"t = {t:.3f} s: p = {p:.3f}, v = {v:.3f}, a = {a:.3f}")
