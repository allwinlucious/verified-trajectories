// Two joints that arrive together, each on its own way, and then on the straight line between start and target.
#include <array>
#include <cstdio>
#include <motion.hpp>

int main() {
    using Vector = std::array<double, 2>;
    const Vector start{0, 0}, target{1, 0.4}, v_max{2, 0.32}, a_max{2, 4}, j_max{20, 40};
    const auto alone = motion::shortest_times(motion::Axes(start, target, v_max, a_max, j_max)).value();
    std::printf("alone: %.4f s, %.4f s\n", alone[0], alone[1]);

    for (bool line : {false, true}) {
        const auto plan = motion::plan_axes(motion::Axes(start, target, v_max, a_max, j_max, line)).value();
        const double first = plan[0].duration().value(), second = plan[1].duration().value();
        Vector p, v, a;
        plan.sample(0.4, p, v, a).value();
        std::printf("%s: they arrive after %.4f s and %.4f s, at 0.4 s: %.4f, %.4f, ratio %.4f\n", line ? "on a line" : "together", first, second,
                    p[0], p[1], p[1] / p[0]);
    }
}
