// One joint to a position: from rest at 0 m to rest at 1 m, as fast as the limits allow.
#include <cstdio>
#include "motion.hpp"

int main() {
    // control, current and target (position, velocity, acceleration), limits (v_max, a_max, j_max)
    const motion::Input input{MOTION_POSITION, {0, 0, 0}, {1, 0, 0}, {1, 3, 20}};
    const motion::Trajectory move = motion::plan(input).value();  // value() throws on an error
    std::printf("duration %.3f s\n", move.duration().value());
    for (double t : {0.1, 0.5, 1.0, 1.4}) {
        const motion::State s = move.sample(t).value();
        std::printf("t = %.3f s: p = %.3f, v = %.3f, a = %.3f\n", t, s.p, s.v, s.a);
    }
}
