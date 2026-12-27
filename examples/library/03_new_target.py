"""A new target while the joint moves: from the next cycle on it takes the fastest way there from the state it is in."""
import motion

controller = motion.Controller(cycle=0.001)
state, target, cycles, finished = (0, 0, 0), (1, 0, 0), 0, False
while not finished:
    if cycles == 600:
        target = (0.3, 0, 0)  # the joint is past it already, so it turns back
    output = controller.update(state, target, v_max=1, a_max=3, j_max=20)
    state, finished = output.state, output.finished
    cycles += 1
    if output.new_calculation or finished:
        print(f"cycle {cycles}: {state.p:.4f} m, {state.v:.4f} m/s, target {target[0]:.1f} m")
