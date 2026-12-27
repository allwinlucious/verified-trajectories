// Velocity control: from 0.5 m/s forwards to 0.8 m/s backwards. There is no target position.
#include <cstdio>
#include "motion.hpp"

int main() {
    const motion::Input input{MOTION_VELOCITY, {0, 0.5, 0}, {0, -0.8, 0}, {1, 2, 10}};
    const motion::Trajectory turn = motion::plan(input).value();
    const double end = turn.duration().value();
    std::printf("the new speed is reached after %.3f s\n", end);
    for (double t : {0.0, end / 2, end, end + 1}) {  // after the end it goes on at -0.8 m/s
        const motion::State s = turn.sample(t).value();
        std::printf("t = %.3f s: p = %.3f, v = %.3f, a = %.3f\n", t, s.p, s.v, s.a);
    }
}
