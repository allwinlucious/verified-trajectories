// A minimum duration, and an arrival exactly at the end of a control cycle.
#include <cstdio>
#include <motion.hpp>

int main() {
    motion::Joints joints(1);
    joints[0].target = {1, 0, 0};
    joints[0].limits = {1, 3, 20};

    std::printf("fastest: %.4f s\n", motion::plan_joints(joints).value().duration().value().last);
    joints.cycle = 0.004;
    const motion::Moves whole = motion::plan_joints(joints).value();
    std::printf("whole cycles of 4 ms: %.4f s, %d cycles\n", whole.duration().value().last, int(whole.cycles));
    joints.min_duration = 2.5;
    const motion::Moves slow = motion::plan_joints(joints).value();
    std::printf("2.5 s or more: %.4f s, %d cycles\n", slow.duration().value().last, int(slow.cycles));

    // The control loop takes the same two wishes.
    motion::Controller controller = motion::Controller::create(0.004).value();
    motion::Input input{MOTION_POSITION, {0, 0, 0}, {1, 0, 0}, {1, 3, 20}};
    int cycles = 0;
    for (bool finished = false; !finished; cycles++) {
        const motion::Output output = controller.update(input, {2.5, true}).value();  // min_duration, whole_cycles
        input.current = output.state;
        finished = output.finished;
    }
    std::printf("in the loop: %d cycles, then at %.4f m, %.4f m/s, %.4f m/s^2\n", cycles, input.current.p, input.current.v,
                input.current.a);
}
