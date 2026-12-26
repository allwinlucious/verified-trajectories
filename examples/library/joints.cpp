// A 1 kHz control loop for three joints. The first two arrive together; the third follows a target that moves in every
// cycle, which does not keep them from arriving. From the 1500th cycle on all of them brake to rest.
#include <cstdio>

#include "motion_joints_controller.h"

int main() {
    motion_joints_head head;
    motion_joint_place places[3];
    if (motion_joints_controller_init(&head, places, 3, 0.001) != MOTION_OK) return 1;
    motion_joint joints[3];
    const double target[] = {0.8, -0.3, 0};
    motion_limits stop[3];
    for (int i = 0; i < 3; i++) {
        motion_joint &joint = joints[i];
        joint.mode = i < 2 ? MOTION_TIME : MOTION_INDEPENDENT;
        joint.control = MOTION_POSITION;
        joint.current = {0, 0, 0};
        joint.target = {target[i], 0, 0};  // position, velocity, acceleration
        joint.limits = {1, 4, 30};         // v_max, a_max, j_max
        stop[i] = {1, 8, 100};
    }

    motion_output output[3];
    motion_joints_flags flags{};
    uint32_t joint = MOTION_NO_JOINT;  // which one an error is about
    int cycles = 0, arrived = 0;
    while (!(flags.finished && cycles > 1500)) {
        joints[2].target.p = cycles / 4096.0;
        if (cycles == 1500 && motion_joints_controller_stop(&head, places, 3, stop, 3, &joint) != MOTION_OK) return 1;
        if (motion_joints_controller_update(&head, places, 3, joints, 3, nullptr, output, 3, &flags, &joint) != MOTION_OK) {
            std::fprintf(stderr, "joint %u\n", static_cast<unsigned>(joint));
            return 1;
        }
        for (int i = 0; i < 3; i++) joints[i].current = output[i].state;  // here a robot would be sent these
        cycles++;
        if (!arrived && output[0].finished && output[1].finished) arrived = cycles;
    }
    std::printf("%d %d", cycles, arrived);
    for (int i = 0; i < 3; i++) {
        const motion_state &state = output[i].state;
        std::printf(" %.17g %.17g %.17g", state.p, state.v, state.a);
    }
    std::printf("\n");
}
