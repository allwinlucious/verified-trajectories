// joints.py with motion.hpp: a 1 kHz control loop for three joints. The first two arrive together; the third follows a target
// that moves in every cycle. From the 1500th cycle on all of them brake to rest.
#include <array>
#include <cstdio>
#include "motion.hpp"

int main() try {
    using Vector = std::array<double, 3>;  // or std::vector<double>, or Eigen::Vector3d
    Vector position{}, velocity{}, acceleration{}, target{0.8, -0.3, 0};
    const Vector zero{};
    const motion::JointsLimits stop(Vector{1, 1, 1}, Vector{8, 8, 8}, Vector{100, 100, 100});  // v_max, a_max, j_max

    motion::Joints joints(3);
    joints.limits(Vector{1, 1, 1}, Vector{4, 4, 4}, Vector{30, 30, 30});
    joints[2].mode = MOTION_INDEPENDENT;

    motion::JointsController controller = motion::JointsController::create(0.001, 3).value();  // value() throws on an error
    int cycles = 0, arrived = 0;
    for (bool finished = false; !(finished && cycles > 1500);) {
        target[2] = cycles / 4096.0;
        if (cycles == 1500) controller.stop(stop).value();
        joints.current(position, velocity, acceleration).target(target, zero, zero);
        const motion::JointsOutput output = controller.update(joints).value();
        output.states(position, velocity, acceleration).value();  // here a robot would be sent these
        finished = output.finished;
        cycles++;
        if (!arrived && output.joints[0].finished && output.joints[1].finished) arrived = cycles;
    }
    std::printf("%d %d", cycles, arrived);
    for (int i = 0; i < 3; i++) std::printf(" %.17g %.17g %.17g", position[i], velocity[i], acceleration[i]);
    std::printf("\n");
} catch (const motion::Exception &error) {
    std::fprintf(stderr, "%s\n", error.what());
    return 1;
}
