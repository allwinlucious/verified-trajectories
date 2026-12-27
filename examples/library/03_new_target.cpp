// A new target while the joint moves: from the next cycle on it takes the fastest way there from the state it is in.
#include <cstdio>
#include <motion.hpp>

int main() {
    motion::Controller controller = motion::Controller::create(0.001).value();
    motion::Input input{MOTION_POSITION, {0, 0, 0}, {1, 0, 0}, {1, 3, 20}};  // control, current, target, limits
    int cycles = 0;
    for (bool finished = false; !finished;) {
        if (cycles == 600) input.target = {0.3, 0, 0};  // the joint is past it already, so it turns back
        const motion::Output output = controller.update(input).value();
        input.current = output.state;
        finished = output.finished;
        cycles++;
        if (output.new_calculation || finished)
            std::printf("cycle %d: %.4f m, %.4f m/s, target %.1f m\n", cycles, output.state.p, output.state.v, input.target.p);
    }
}
