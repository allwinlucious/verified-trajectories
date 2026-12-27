// A stop on the way: the joint brakes to rest as fast as the limits of the stop allow, and goes on when it is released.
#include <cstdio>
#include <motion.hpp>

int main() {
    motion::Controller controller = motion::Controller::create(0.001).value();
    motion::Input input{MOTION_POSITION, {0, 0, 0}, {1, 0, 0}, {1, 3, 20}};  // control, current, target, limits
    int cycles = 0;
    for (bool stopping = false, finished = false; !finished;) {
        if (cycles == 500) {
            controller.stop({1, 8, 100}).value();  // from the thread of the loop; until release() the target is not read
            stopping = true;
            std::printf("cycle %d: stop at %.4f m, %.4f m/s\n", cycles, input.current.p, input.current.v);
        }
        const motion::Output output = controller.update(input).value();
        input.current = output.state;
        finished = output.finished;
        cycles++;
        if (finished) std::printf("cycle %d: at rest at %.4f m\n", cycles, output.state.p);
        if (finished && stopping) {
            controller.release().value();
            stopping = finished = false;
        }
    }
}
