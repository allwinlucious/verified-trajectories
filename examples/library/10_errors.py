"""What an error says: which rule the input breaks, with the value, and which joint it was."""
import motion

request = dict(current=(0, 0, 0), v_max=2, a_max=5, j_max=10)
try:
    motion.plan(target=(1, 3, 0), **request)
except motion.InvalidInput as error:
    print(f"refused: {error.reason.text}: {error.reason.value:.1f}")

move = motion.plan(target=(1, 1.5, 0), **request)  # accepted
print(f"takes {move.duration:.4f} s")

good = motion.Joint((0, 0, 0), (1, 0, 0), v_max=2, a_max=5, j_max=10)
bad = motion.Joint((0, 0, 0), (1, 0, 0), v_max=2, a_max=-5, j_max=10)
try:
    motion.plan_joints([good, bad])
except motion.InvalidInput as error:
    if error.reason:
        print(f"refused because of joint {error.joint}: {error.reason.text}")
    else:  # no rule for one joint is broken; the text names the joint if there is one
        print(f"refused: {error}")
