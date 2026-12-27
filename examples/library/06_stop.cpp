// Stop: after 0.5 s of a move to 1 m, brake to rest as fast as the limits of the stop allow.
#include <cstdio>
#include "motion.hpp"

int main() {
    motion::Controller controller = motion::Controller::create(0.001).value();
    motion::Input input{MOTION_POSITION, {0, 0, 0}, {1, 0, 0}, {1, 3, 20}};
    int cycles = 0;
    for (bool finished = false; !finished;) {
        if (cycles == 500) {
            std::printf("stop at %.3f m with %.3f m/s\n", input.current.p, input.current.v);
            controller.stop({1, 8, 100}).value();  // until controller.release()
        }
        const motion::Output output = controller.update(input).value();
        input.current = output.state;
        finished = output.finished;
        cycles++;
    }
    std::printf("at rest at %.3f m after %d cycles\n", input.current.p, cycles);
    // motion::stop(state, limits) gives such a stop as a trajectory, without a loop.
}
