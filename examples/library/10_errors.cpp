// What an error says: which rule the input breaks, with the value, and which joint it was.
#include <cstdio>
#include <motion.hpp>

int main() {
    motion::Input input{MOTION_POSITION, {0, 0, 0}, {1, 3, 0}, {2, 5, 10}};  // control, current, target, limits
    if (motion::plan(input).error() == motion::Error::invalid_input) {       // nothing is thrown until value() is called
        const motion::Reason reason = motion::check(input);
        std::printf("refused: %s: %.1f\n", reason.text, reason.value);
    }

    input.target.v = 1.5;  // accepted
    const motion::Trajectory move = motion::plan(input).value();
    std::printf("takes %.4f s\n", move.duration().value());

    motion::Joints joints(2);
    joints[0] = {MOTION_TIME, MOTION_POSITION, {0, 0, 0}, {1, 0, 0}, {2, 5, 10}};
    joints[1] = {MOTION_TIME, MOTION_POSITION, {0, 0, 0}, {1, 0, 0}, {2, -5, 10}};  // a negative a_max
    const auto plan = motion::plan_joints(joints);
    if (!plan.ok()) {
        motion::Reason reason{};
        if (plan.error() == motion::Error::invalid_input && plan.joint() != MOTION_NO_JOINT) {  // the errors that a rule can explain
            const motion::Joint &bad = joints[plan.joint()];
            reason = motion::check({bad.control, bad.current, bad.target, bad.limits});
        }
        if (reason.rule != 0) std::printf("refused because of joint %d: %s\n", int(plan.joint()), reason.text);
        else std::printf("refused: %s\n", motion::Exception(plan.error(), plan.joint()).what());
    }
}
