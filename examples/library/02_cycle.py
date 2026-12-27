"""The same move, one state per control cycle of 1 ms."""
import motion

controller = motion.Controller(cycle=0.001)
state, cycles, finished = (0, 0, 0), 0, False
while not finished:
    output = controller.update(state, target=(1, 0, 0), v_max=1, a_max=3, j_max=20)
    state, finished = output.state, output.finished     # here a robot would be sent `state`
    cycles += 1
    if cycles % 250 == 0 or finished:
        print(f"cycle {cycles}: p = {state.p:.3f}, v = {state.v:.3f}")
