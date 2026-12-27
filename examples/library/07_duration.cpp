// A minimum duration, and a duration of whole control cycles.
#include <cstdio>
#include "motion.hpp"

int main() {
    motion::Joints joint(1);
    joint[0].target = {1, 0, 0};
    joint[0].limits = {1, 3, 20};
    std::printf("fastest: %.3f s\n", motion::plan_joints(joint).value()[0].duration().value());
    joint.min_duration = 2;
    const motion::Moves slower = motion::plan_joints(joint).value();
    std::printf("at least 2 s: %.3f s, %.3f m/s after 1 s\n", slower[0].duration().value(), slower[0].sample(1).value().v);
    joint.min_duration = 0;
    joint.cycle = 0.004;
    const motion::Moves whole = motion::plan_joints(joint).value();
    std::printf("whole cycles of 4 ms: %.3f s, %d cycles\n", whole[0].duration().value(), static_cast<int>(whole.cycles));
}
