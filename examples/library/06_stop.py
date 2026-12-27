"""A stop on the way: the joint brakes to rest as fast as the limits of the stop allow, and goes on when it is released."""
import motion

controller = motion.Controller(cycle=0.001)
state, cycles, stopping, finished = (0, 0, 0), 0, False, False
while not finished:
    if cycles == 500:
        controller.stop(v_max=1, a_max=8, j_max=100)  # from any thread; until `release` the target is not read
        stopping = True
        print(f"cycle {cycles}: stop at {state.p:.4f} m, {state.v:.4f} m/s")
    output = controller.update(state, target=(1, 0, 0), v_max=1, a_max=3, j_max=20)
    state, finished = output.state, output.finished
    cycles += 1
    if finished:
        print(f"cycle {cycles}: at rest at {state.p:.4f} m")
    if finished and stopping:
        controller.release()
        stopping = finished = False
