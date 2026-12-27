// C++ only: joints from and to Eigen vectors, or any type of your own with size() and [].
#include <cstddef>
#include <cstdio>
#include <Eigen/Core>
#include "motion.hpp"

struct Arm {  // your own type
    double angle[3];
    std::size_t size() const { return 3; }
    double &operator[](std::size_t i) { return angle[i]; }
    const double &operator[](std::size_t i) const { return angle[i]; }
};

int main() {
    const Eigen::Vector3d zero = Eigen::Vector3d::Zero(), v_max(1, 1, 1), a_max(4, 4, 4), j_max(30, 30, 30);
    motion::Joints joints(3);
    joints.current(zero, zero, zero).target(Arm{{0.8, -0.5, 0.2}}, zero, zero).limits(v_max, a_max, j_max);
    const motion::Moves moves = motion::plan_joints(joints).value();
    const double end = moves.duration().value().last;
    Arm angle{};
    Eigen::Vector3d velocity, acceleration;
    for (int k = 0; k <= 12; k++) {
        moves.sample(end * k / 12, angle, velocity, acceleration).value();
        std::printf("t = %.3f s: %.3f %.3f %.3f\n", end * k / 12, angle[0], angle[1], angle[2]);
    }
}
