"""Two joints that arrive together, each on its own way, and then on the straight line between start and target."""
import motion

joints = dict(start=[0, 0], target=[1, 0.4], v_max=[2, 0.32], a_max=[2, 4], j_max=[20, 40])
print("alone:", ", ".join(f"{t:.4f} s" for t in motion.shortest_times(**joints)))

together = motion.plan_axes(**joints)
line = motion.plan_axes(**joints, line=True)
for name, plan in (("together", together), ("on a line", line)):
    first, second = (joint.duration for joint in plan)
    x, y = (joint.sample(0.4).p for joint in plan)
    print(f"{name}: they arrive after {first:.4f} s and {second:.4f} s, at 0.4 s: {x:.4f}, {y:.4f}, ratio {y / x:.4f}")
