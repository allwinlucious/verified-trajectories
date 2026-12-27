// The same move, one state per control cycle of 1 ms.
#include <cstdio>
#include "motion.hpp"

int main() {
    motion::Controller controller = motion::Controller::create(0.001).value();
    motion::Input input{MOTION_POSITION, {0, 0, 0}, {1, 0, 0}, {1, 3, 20}};
    int cycles = 0;
    for (bool finished = false; !finished;) {
        const motion::Output output = controller.update(input).value();
        input.current = output.state;  // here a robot would be sent this state
        finished = output.finished;
        cycles++;
        if (cycles % 250 == 0 || finished) std::printf("cycle %d: p = %.3f, v = %.3f\n", cycles, output.state.p, output.state.v);
    }
}
