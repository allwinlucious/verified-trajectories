// Vectors of Eigen, or of your own type: any that has size() and [] and holds one double for each joint.
// The states come out in such vectors too, if [] gives a double & to write to.
#include <Eigen/Core>
#include <cstdio>
#include <motion.hpp>

struct Point {  // a type of your own
    double x, y, z;
    static std::size_t size() { return 3; }
    double &operator[](std::size_t i) { return i == 0 ? x : i == 1 ? y : z; }
    const double &operator[](std::size_t i) const { return i == 0 ? x : i == 1 ? y : z; }
};

int main() {
    const Eigen::Vector3d zero = Eigen::Vector3d::Zero(), v_max(1, 1, 0.5), a_max(3, 3, 2), j_max(20, 20, 20);
    const Point target{0.8, -0.3, 0.2};
    Point position{};
    Eigen::Vector3d velocity = zero, acceleration = zero;

    motion::Joints joints(3);
    joints.limits(v_max, a_max, j_max).target(target, zero, zero);
    motion::JointsController controller = motion::JointsController::create(0.001, 3).value();
    int cycles = 0;
    for (bool finished = false; !finished;) {
        joints.current(position, velocity, acceleration);
        const motion::JointsOutput output = controller.update(joints).value();
        output.states(position, velocity, acceleration).value();
        finished = output.finished;
        cycles++;
        if (cycles % 100 == 0 || finished)
            std::printf("cycle %d: %.4f %.4f %.4f m, |v| = %.4f m/s\n", cycles, position.x, position.y, position.z, velocity.norm());
    }

    // The same move as a plan: the states of all joints at one time, in one call.
    const motion::Moves plan = motion::plan_joints(motion::Joints(3).limits(v_max, a_max, j_max).target(target, zero, zero)).value();
    plan.sample(0.5, position, velocity, acceleration).value();
    std::printf("the plan at 0.5 s: %.4f %.4f %.4f m, |v| = %.4f m/s\n", position.x, position.y, position.z, velocity.norm());
}
