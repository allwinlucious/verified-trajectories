"""Exactly the limits of the hardware: one per direction, none at all, and a start that is outside them."""
from math import inf

import motion

# a lift: up with 3 m/s^2, down with 1 m/s^2
lift = motion.plan(current=(0, 0, 0), target=(1, 0, 0), v_max=1, a_max=3, j_max=20, a_min=-1)
print(f"a limit per direction: {lift.duration:.4f} s")

# no speed limit
free = motion.plan(current=(0, 0, 0), target=(1, 0, 0), v_max=inf, a_max=3, j_max=20)
print(f"no speed limit: {free.duration:.4f} s, {free.sample(free.duration / 2).v:.4f} m/s half-way")

# at 1.5 m/s when the limit is lowered to 1 m/s: first back within the limits, then on to the target
fast = motion.plan(current=(0, 1.5, 0), target=(2, 0, 0), v_max=1, a_max=3, j_max=20)
print(f"a start outside: {fast.duration:.4f} s, within the limits after {fast.recovery:.4f} s")
