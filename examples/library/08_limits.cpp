// Exactly the limits of the hardware: other limits downwards, no jerk limit, and a start outside the limits.
#include <cmath>
#include <cstdio>
#include "motion.hpp"

int main() {
    // limits: v_max, a_max, j_max, v_min, a_min; the last two are those in the negative direction, 0 for the same
    // speeds up at 3 m/s² but brakes at 1 m/s² only
    const auto lift = motion::plan({MOTION_POSITION, {0, 0, 0}, {1, 0, 0}, {1, 3, 20, 0, -1}}).value();
    std::printf("a limit per direction: %.3f s\n", lift.duration().value());
    // INFINITY for no jerk limit. v_max and a_max may be INFINITY too.
    const auto free = motion::plan({MOTION_POSITION, {0, 0, 0}, {1, 0, 0}, {1, 3, INFINITY}}).value();
    std::printf("no jerk limit: %.3f s\n", free.duration().value());
    // already at 2 m/s where the limit is 1 m/s: first back within the limits, then on to the target
    const auto fast = motion::plan({MOTION_POSITION, {0, 2, 0}, {3, 0, 0}, {1, 2, 20}}).value();
    std::printf("a start outside: within the limits after %.3f s, there after %.3f s\n", fast.recovery().value(), fast.duration().value());
}
