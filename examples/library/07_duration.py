"""A minimum duration, and an arrival exactly at the end of a control cycle."""
import motion

joint = motion.Joint((0, 0, 0), (1, 0, 0), v_max=1, a_max=3, j_max=20)  # current state, target state, limits

fastest = motion.plan_joints([joint])
whole = motion.plan_joints([joint], cycle=0.004)
slow = motion.plan_joints([joint], min_duration=2.5, cycle=0.004)
print(f"fastest: {motion.span(fastest).last:.4f} s")
print(f"whole cycles of 4 ms: {motion.span(whole).last:.4f} s, {whole.cycles} cycles")
print(f"2.5 s or more: {motion.span(slow).last:.4f} s, {slow.cycles} cycles")

# The control loop takes the same two wishes.
controller = motion.Controller(cycle=0.004)
state, cycles, finished = (0, 0, 0), 0, False
while not finished:
    output = controller.update(state, (1, 0, 0), v_max=1, a_max=3, j_max=20, min_duration=2.5, whole_cycles=True)
    state, finished = output.state, output.finished
    cycles += 1
print(f"in the loop: {cycles} cycles, then at {state.p:.4f} m, {state.v:.4f} m/s, {state.a:.4f} m/s^2")
