"""A minimum duration, and a duration of whole control cycles."""
import motion

joint = motion.Joint((0, 0, 0), (1, 0, 0), v_max=1, a_max=3, j_max=20)
fastest = motion.plan_joints([joint])
print(f"fastest: {fastest[0].duration:.3f} s")
slower = motion.plan_joints([joint], min_duration=2)
print(f"at least 2 s: {slower[0].duration:.3f} s, {slower[0].sample(1).v:.3f} m/s after 1 s")
whole = motion.plan_joints([joint], cycle=0.004)
print(f"whole cycles of 4 ms: {whole[0].duration:.3f} s, {whole.cycles} cycles")
