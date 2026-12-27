"""Stop: after 0.5 s of a move to 1 m, brake to rest as fast as the limits of the stop allow."""
import motion

controller = motion.Controller(cycle=0.001)
state, cycles, finished = (0, 0, 0), 0, False
while not finished:
    if cycles == 500:
        print(f"stop at {state.p:.3f} m with {state.v:.3f} m/s")
        controller.stop(v_max=1, a_max=8, j_max=100)    # until controller.release()
    output = controller.update(state, target=(1, 0, 0), v_max=1, a_max=3, j_max=20)
    state, finished = output.state, output.finished
    cycles += 1
print(f"at rest at {state.p:.3f} m after {cycles} cycles")
# motion.stop(state, v_max, a_max, j_max) gives such a stop as a trajectory, without a loop.
