// Plan the fastest 1 m move from rest to rest, then sample it half a second in.
#include <cstdio>
#include "motion.h"

int main() {
    motion_input input{};
    input.control = MOTION_POSITION;
    input.current = {0, 0, 0};  // position, velocity, acceleration
    input.target = {1, 0, 0};
    input.limits = {1, 3, 20};  // v_max, a_max, j_max

    motion_trajectory move;
    motion_state state;
    double duration;
    if (motion_plan(&input, &move) != MOTION_OK || motion_duration(&move, &duration) != MOTION_OK ||
        motion_sample(&move, 0.5, &state) != MOTION_OK)
        return 1;
    std::printf("%.17g %.17g %.17g %.17g\n", duration, state.p, state.v, state.a);
}
