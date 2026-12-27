"""A new target while the joint moves: after 0.6 s it is to go to -0.5 m instead of 1 m."""
import motion

controller = motion.Controller(cycle=0.001)
state, target, cycles, finished = (0, 0, 0), 1.0, 0, False
while not finished:
    if cycles == 600:
        target = -0.5                                   # nothing else to do: the next update plans from `state`
        print(f"at {state.p:.3f} m with {state.v:.3f} m/s: the target is now {target} m")
    output = controller.update(state, target=(target, 0, 0), v_max=1, a_max=3, j_max=20)
    state, finished = output.state, output.finished     # here a robot would be sent `state`
    cycles += 1
print(f"at rest at {state.p:.3f} m after {cycles} cycles")
