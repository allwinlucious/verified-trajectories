// Two joints that arrive together, each on its own way, and on a straight line from start to target.
#include <array>
#include <cstdio>
#include "motion.hpp"

int main() {
    using Pair = std::array<double, 2>;
    const Pair start{0, 0}, target{1, 0.5}, v_max{1, 1}, a_max{1, 10}, j_max{4, 500};
    for (bool line : {false, true}) {
        const auto joints = motion::plan_axes({start, target, v_max, a_max, j_max, line}).value();
        std::printf("%s\n", line ? "on a straight line" : "each on its own way");
        std::printf("  durations %.3f s and %.3f s\n", joints[0].duration().value(), joints[1].duration().value());
        for (double t : {0.5, 1.6})
            std::printf("  t = %.1f s: joints at %.3f and %.3f\n", t, joints[0].sample(t).value().p, joints[1].sample(t).value().p);
    }
}
