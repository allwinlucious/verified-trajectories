// The same move, one state per control cycle of 1 ms.
#include <cstdio>
#include <motion.hpp>

int main() {
    motion::Controller controller = motion::Controller::create(0.001).value();
    motion::Input input{MOTION_POSITION, {0, 0, 0}, {1, 0, 0}, {1, 3, 20}};  // control, current, target, limits
    int cycles = 0;
    for (bool finished = false; !finished;) {
        const motion::Output output = controller.update(input).value();
        input.current = output.state;  // send this to the drive, and pass it back in the next cycle
        finished = output.finished;
        cycles++;
        if (cycles % 500 == 0 || finished)
            std::printf("cycle %d: %.4f m, %.4f m/s\n", cycles, output.state.p, output.state.v);
    }
}
