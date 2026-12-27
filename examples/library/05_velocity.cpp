// Velocity control: a belt speeds up to 0.5 m/s, wherever it is then.
#include <cstdio>
#include <motion.hpp>

int main() {
    // only the velocity and acceleration of the target count; v_max, the first limit, is not read here
    const motion::Input input{MOTION_VELOCITY, {0, 0, 0}, {0, 0.5, 0}, {1, 2, 10}};
    const motion::Trajectory belt = motion::plan(input).value();
    const double duration = belt.duration().value();

    std::printf("at speed after %.4f s\n", duration);
    for (double t : {0.2, duration, duration + 1}) {  // from its end on it keeps its speed
        const motion::State state = belt.sample(t).value();
        std::printf("at %.4f s: %.4f m, %.4f m/s\n", t, state.p, state.v);
    }
}
