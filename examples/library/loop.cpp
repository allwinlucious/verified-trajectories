// A 1 kHz control loop: move 1 m, and brake to rest from the 500th cycle on.
#include <cstdio>
#include "motion_controller.h"

int main() {
    motion_controller controller;
    if (motion_controller_init(&controller, 0.001) != MOTION_OK) return 1;
    motion_input input{};
    input.control = MOTION_POSITION;
    input.current = {0, 0, 0};  // position, velocity, acceleration
    input.target = {1, 0, 0};
    input.limits = {1, 4, 30};  // v_max, a_max, j_max
    const motion_limits stop = {1, 8, 100};

    motion_output output{};
    int cycles = 0;
    while (!output.finished) {
        if (cycles == 500 && motion_controller_stop(&controller, &stop) != MOTION_OK) return 1;
        if (motion_controller_update(&controller, &input, &output) != MOTION_OK) return 1;
        input.current = output.state;  // here a robot would be sent this state
        cycles++;
    }
    std::printf("%d %.17g %.17g %.17g\n", cycles, output.state.p, output.state.v, output.state.a);
}
