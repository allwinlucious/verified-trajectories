// Exactly the limits of the hardware: one per direction, none at all, and a start that is outside them.
#include <cmath>
#include <cstdio>
#include <motion.hpp>

int main() {
    // a lift: up with 3 m/s^2, down with 1 m/s^2; the limits are {v_max, a_max, j_max, v_min, a_min}, 0 for the same as upwards
    const motion::Input up_and_down{MOTION_POSITION, {0, 0, 0}, {1, 0, 0}, {1, 3, 20, 0, -1}};
    const motion::Trajectory lift = motion::plan(up_and_down).value();
    std::printf("a limit per direction: %.4f s\n", lift.duration().value());

    // no speed limit
    const motion::Input unlimited{MOTION_POSITION, {0, 0, 0}, {1, 0, 0}, {INFINITY, 3, 20}};
    const motion::Trajectory free = motion::plan(unlimited).value();
    const double duration = free.duration().value();
    std::printf("no speed limit: %.4f s, %.4f m/s half-way\n", duration, free.sample(duration / 2).value().v);

    // at 1.5 m/s when the limit is lowered to 1 m/s: first back within the limits, then on to the target
    const motion::Input lowered{MOTION_POSITION, {0, 1.5, 0}, {2, 0, 0}, {1, 3, 20}};
    const motion::Trajectory fast = motion::plan(lowered).value();
    std::printf("a start outside: %.4f s, within the limits after %.4f s\n", fast.duration().value(), fast.recovery().value());
}
