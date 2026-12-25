"""A 1 kHz control loop for three joints. The first two arrive together; the third follows a target that moves in every
cycle, which does not keep them from arriving. From the 1500th cycle on all of them brake to rest."""
import motion

controller = motion.JointController(cycle=0.001)
limits = dict(v_max=1, a_max=4, j_max=30)
joints = [motion.Joint((0, 0, 0), (0.8, 0, 0), **limits),               # current and target: (position, velocity, acceleration)
          motion.Joint((0, 0, 0), (-0.3, 0, 0), **limits),
          motion.Joint((0, 0, 0), (0, 0, 0), **limits, mode="independent")]
cycles, arrived, finished = 0, 0, False
while not (finished and cycles > 1500):
    joints[2] = joints[2]._replace(target=(cycles / 4096, 0, 0))
    if cycles == 1500:
        controller.stop([(1, 8, 100)] * 3)
    output = controller.update(joints)
    finished = output.finished
    joints = [joint._replace(current=one.state) for joint, one in zip(joints, output.joints)]
    cycles += 1                                                          # here a robot would be sent the three states
    if arrived == 0 and output.joints[0].finished and output.joints[1].finished:
        arrived = cycles
print(cycles, arrived, *(x for joint in joints for x in joint.current))
