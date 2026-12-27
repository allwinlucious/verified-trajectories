"""Exactly the limits of the hardware: other limits downwards, no jerk limit, and a start outside the limits."""
import motion

# speeds up at 3 m/s² but brakes at 1 m/s² only; a_min is the limit in the negative direction
lift = motion.plan((0, 0, 0), (1, 0, 0), v_max=1, a_max=3, j_max=20, a_min=-1)
print(f"a limit per direction: {lift.duration:.3f} s")
# no j_max: no jerk limit. v_max and a_max may be math.inf too.
free = motion.plan((0, 0, 0), (1, 0, 0), v_max=1, a_max=3)
print(f"no jerk limit: {free.duration:.3f} s")
# already at 2 m/s where the limit is 1 m/s: first back within the limits, then on to the target
fast = motion.plan((0, 2, 0), (3, 0, 0), v_max=1, a_max=2, j_max=20)
print(f"a start outside: within the limits after {fast.recovery:.3f} s, there after {fast.duration:.3f} s")
