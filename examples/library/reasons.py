"""Why an input is refused, the jerk at a time, and how long each joint would need alone.

PYTHONPATH=python python3 examples/library/reasons.py
"""
import motion

# At 1.9 m/s and still speeding up: under this jerk limit the speed passes 2 m/s before the acceleration is gone.
fast = dict(current=(0, 1.9, 2), target=(1, 0, 0), v_max=2, a_max=5, j_max=10)
reason = motion.check(**fast)
print(f"rule {reason.rule}: {reason.text}")
# It is a start outside the limits, so the joint first gets back within them.
print(f"plan: within the limits again after {motion.plan(**fast).recovery:.3f} s")

try:
    motion.plan(current=(0, 0, 0), target=(1, 3, 0), v_max=2, a_max=5, j_max=10)
except motion.InvalidInput as error:
    print(f"plan: {error}")

move = motion.plan(current=(0, 0, 0), target=(1, 0, 0), v_max=2, a_max=5, j_max=10)
for t in (0, move.duration / 2, move.duration):
    print(f"t = {t:.3f} s: a = {move.sample(t).a:+.3f}, jerk = {move.jerk(t):+.0f}")

joints = dict(start=[0, 0.5], target=[1, -0.2], v_max=[2, 2], a_max=[5, 5], j_max=[50, 50])
own = motion.shortest_times(**joints)
together = max(joint.duration for joint in motion.plan_axes(**joints))
print("alone:", ", ".join(f"{t:.3f} s" for t in own), f"- together: {together:.3f} s")
