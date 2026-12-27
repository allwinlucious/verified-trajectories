"""Two joints that arrive together, each on its own way, and on a straight line from start to target."""
import motion

limits = dict(v_max=[1, 1], a_max=[1, 10], j_max=[4, 500])
for line in (False, True):
    first, second = motion.plan_axes(start=[0, 0], target=[1, 0.5], line=line, **limits)
    print("on a straight line" if line else "each on its own way")
    print(f"  durations {first.duration:.3f} s and {second.duration:.3f} s")
    for t in (0.5, 1.6):
        print(f"  t = {t} s: joints at {first.sample(t).p:.3f} and {second.sample(t).p:.3f}")
