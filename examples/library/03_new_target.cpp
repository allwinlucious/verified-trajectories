// A new target while the joint moves: after 0.6 s it is to go to -0.5 m instead of 1 m.
#include <cstdio>
#include "motion.hpp"

int main() {
    motion::Controller controller = motion::Controller::create(0.001).value();
    motion::Input input{MOTION_POSITION, {0, 0, 0}, {1, 0, 0}, {1, 3, 20}};
    int cycles = 0;
    for (bool finished = false; !finished;) {
        if (cycles == 600) {
            input.target.p = -0.5;  // nothing else to do: the next update plans from input.current
            std::printf("at %.3f m with %.3f m/s: the target is now %.1f m\n", input.current.p, input.current.v, input.target.p);
        }
        const motion::Output output = controller.update(input).value();
        input.current = output.state;  // here a robot would be sent this state
        finished = output.finished;
        cycles++;
    }
    std::printf("at rest at %.3f m after %d cycles\n", input.current.p, cycles);
}
