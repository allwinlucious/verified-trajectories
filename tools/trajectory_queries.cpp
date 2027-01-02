// The two public trajectory queries used in the one-joint measurements.
#include <array>
#include <ruckig/ruckig.hpp>

double greatest_position(ruckig::Trajectory<1> &trajectory) {
    std::array<ruckig::Bound, 1> bounds{};
    trajectory.get_position_extrema(bounds);
    return bounds[0].max;
}

double first_position(ruckig::Trajectory<1> &trajectory, double position) {
    return trajectory.get_first_time_at_position(0, position).value_or(0);
}
