"""The same move, one state per control cycle of 1 ms."""
import motion

controller = motion.Controller(cycle=0.001)
state, cycles, finished = (0, 0, 0), 0, False
while not finished:
    output = controller.update(state, target=(1, 0, 0), v_max=1, a_max=3, j_max=20)
    state, finished = output.state, output.finished  # send `state` to the drive, and pass it back in the next cycle
    cycles += 1
    if cycles % 500 == 0 or finished:
        print(f"cycle {cycles}: {state.p:.4f} m, {state.v:.4f} m/s")
