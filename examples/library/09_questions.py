"""Questions about a motion: how far it goes, when it is at a position, and when it turns."""
import motion

# the joint moves away from its target at first, so it has to turn back
move = motion.plan(current=(0, 1, 0), target=(-0.5, 0, 0), v_max=1, a_max=3, j_max=20)

least, least_at, greatest, greatest_at = move.extrema()  # over all times, not only sampled ones
print(f"from {least:.4f} m (at {least_at:.4f} s) to {greatest:.4f} m (at {greatest_at:.4f} s)")
print(f"turns at {move.first_time_at_speed(0):.4f} s")
print(f"at 0.1 m: {move.first_time_at(0.1):.4f} s, and again {move.first_time_at(0.1, after=greatest_at):.4f} s")
print("at 0.3 m:", "never" if move.first_time_at(0.3) is None else "yes")
