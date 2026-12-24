"""A 1 kHz control loop: move 1 m, and brake to rest from the 500th cycle on."""
import motion

controller = motion.Controller(cycle=0.001)
state, cycles, finished = (0, 0, 0), 0, False       # a state is (position, velocity, acceleration)
while not finished:
    if cycles == 500:
        controller.stop(v_max=1, a_max=8, j_max=100)
    output = controller.update(state, target=(1, 0, 0), v_max=1, a_max=4, j_max=30)
    state, finished = output.state, output.finished
    cycles += 1                                      # here a robot would be sent `state`
print(cycles, *state)
