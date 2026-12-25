// A 1 kHz control loop for three joints. The first two arrive together; the third follows a target that moves in every
// cycle, which does not keep them from arriving. From the 1500th cycle on all of them brake to rest.
#include <cstdio>
#include "motion_joints_controller.h"

int main() {
    motion_joints_controller controller;
    if (motion_joints_controller_init(&controller, 0.001) != MOTION_OK) return 1;
    motion_joints input{};
    input.count = 3;
    const double target[] = {0.8, -0.3, 0};
    motion_joints_limits stop{};
    stop.count = 3;
    for (int i = 0; i < 3; i++) {
        motion_joint &joint = input.joints[i];
        joint.mode = i < 2 ? MOTION_TIME : MOTION_INDEPENDENT;
        joint.control = MOTION_POSITION;
        joint.target = {target[i], 0, 0};  // position, velocity, acceleration
        joint.limits = {1, 4, 30};         // v_max, a_max, j_max
        stop.limits[i] = {1, 8, 100};
    }

    motion_joints_output output{};
    uint32_t joint = MOTION_NO_JOINT;  // which one an error is about
    int cycles = 0, arrived = 0;
    while (!(output.finished && cycles > 1500)) {
        input.joints[2].target.p = cycles / 4096.0;
        if (cycles == 1500 && motion_joints_controller_stop(&controller, &stop, &joint) != MOTION_OK) return 1;
        if (motion_joints_controller_update(&controller, &input, &output, &joint) != MOTION_OK) {
            std::fprintf(stderr, "joint %u\n", static_cast<unsigned>(joint));
            return 1;
        }
        for (int i = 0; i < 3; i++) input.joints[i].current = output.joints[i].state;  // here a robot would be sent these
        cycles++;
        if (!arrived && output.joints[0].finished && output.joints[1].finished) arrived = cycles;
    }
    std::printf("%d %d", cycles, arrived);
    for (int i = 0; i < 3; i++) {
        const motion_state &state = output.joints[i].state;
        std::printf(" %.17g %.17g %.17g", state.p, state.v, state.a);
    }
    std::printf("\n");
}
