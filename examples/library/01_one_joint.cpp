// One joint to a position: the fastest 1 m move within the limits, and its state at any time from its start on.
#include <cstdio>
#include <motion.hpp>

int main() {
    // control, current state, target state, limits {v_max, a_max, j_max}; a state is {position, velocity, acceleration}
    const motion::Input input{MOTION_POSITION, {0, 0, 0}, {1, 0, 0}, {1, 3, 20}};
    const motion::Trajectory move = motion::plan(input).value();  // value() throws if there is no motion

    std::printf("the move takes %.4f s\n", move.duration().value());
    for (double t : {0.25, 0.5, 0.75}) {
        const motion::State state = move.sample(t).value();
        std::printf("at %.4f s: %.4f m, %.4f m/s, %.4f m/s^2\n", t, state.p, state.v, state.a);
    }
}
