// The functions that MoveIt's own test calls, answered by this package.
#include <motion_moveit_adapter/smoothing.hpp>

#include <moveit/trajectory_processing/ruckig_traj_smoothing.hpp>

#include <stdexcept>

namespace trajectory_processing
{
namespace
{
using Named = std::unordered_map<std::string, double>;

bool smooth(robot_trajectory::RobotTrajectory& trajectory, const Named& velocity, const Named& acceleration, const Named& jerk,
            double velocity_scaling, double acceleration_scaling, bool mitigate_overshoot)
{
  if (mitigate_overshoot)
    throw std::invalid_argument("this package has no check for overshoots");
  const auto& names = trajectory.getRobotModel()->getVariableNames();
  const std::vector<int> places = motion_moveit_adapter::variables(*trajectory.getGroup());
  motion_moveit_adapter::Limits limits =
      motion_moveit_adapter::model_limits(*trajectory.getGroup(), velocity_scaling, acceleration_scaling);
  const auto replace = [&](std::vector<double>& values, const Named& named, double scaling) {
    for (std::size_t j = 0; j < places.size(); ++j)
      if (const auto it = named.find(names[places[j]]); it != named.end())
        values[j] = it->second * scaling;
  };
  replace(limits.velocity, velocity, velocity_scaling);
  replace(limits.acceleration, acceleration, acceleration_scaling);
  replace(limits.jerk, jerk, 1);
  return motion_moveit_adapter::smooth(trajectory, limits).error.empty();
}
}  // namespace

bool RuckigSmoothing::applySmoothing(robot_trajectory::RobotTrajectory& trajectory, const double velocity_scaling,
                                     const double acceleration_scaling, const bool mitigate_overshoot, const double /*overshoot_threshold*/)
{
  return smooth(trajectory, {}, {}, {}, velocity_scaling, acceleration_scaling, mitigate_overshoot);
}

bool RuckigSmoothing::applySmoothing(robot_trajectory::RobotTrajectory& trajectory, const Named& velocity, const Named& acceleration,
                                     const Named& jerk, const double velocity_scaling, const double acceleration_scaling,
                                     const bool mitigate_overshoot, const double /*overshoot_threshold*/)
{
  return smooth(trajectory, velocity, acceleration, jerk, velocity_scaling, acceleration_scaling, mitigate_overshoot);
}
}  // namespace trajectory_processing
