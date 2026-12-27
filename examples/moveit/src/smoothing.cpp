#include <motion_moveit_adapter/smoothing.hpp>

#include <algorithm>
#include <cmath>

#include "slowing.hpp"

namespace motion_moveit_adapter
{
namespace
{
States read(const moveit::core::RobotState& waypoint, const std::vector<int>& places)
{
  States states;
  for (const int i : places)
    states.push_back({ waypoint.getVariablePosition(i), waypoint.getVariableVelocity(i), waypoint.getVariableAcceleration(i) });
  return states;
}

void append(robot_trajectory::RobotTrajectory& trajectory, moveit::core::RobotState state, const States& states,
            const std::vector<int>& places, double time)
{
  for (std::size_t j = 0; j < places.size(); ++j)
  {
    state.setVariablePosition(places[j], states[j].p);
    state.setVariableVelocity(places[j], states[j].v);
    state.setVariableAcceleration(places[j], states[j].a);
  }
  trajectory.addSuffixWayPoint(state, time);
}

motion::Joints request(const States& start, const States& target, double least, const Limits& limits)
{
  motion::Joints joints(start.size());
  joints.limits(limits.velocity, limits.acceleration, limits.jerk);
  for (std::size_t j = 0; j < joints.size(); ++j)
  {
    joints[j].current = start[j];
    joints[j].target = target[j];
  }
  joints.min_duration = least;
  return joints;
}

// Joints that stand at their targets have a motion of 0 s, whatever the least duration is.
double duration(const motion::Moves& moves, double least)
{
  return std::max(moves.duration().value().last, least);
}
}  // namespace

std::vector<int> variables(const moveit::core::JointModelGroup& group)
{
  std::vector<int> places;
  for (const moveit::core::JointModel* joint : group.getActiveJointModels())
    for (std::size_t i = 0; i < joint->getVariableCount(); ++i)
      places.push_back(joint->getFirstVariableIndex() + i);
  return places;
}

Limits model_limits(const moveit::core::JointModelGroup& group, double velocity_scaling, double acceleration_scaling)
{
  Limits limits;
  for (const moveit::core::JointModel* joint : group.getActiveJointModels())
    for (const moveit::core::VariableBounds& bounds : joint->getVariableBounds())
    {
      limits.velocity.push_back(velocity_scaling * (bounds.velocity_bounded_ ? bounds.max_velocity_ : 5));
      limits.acceleration.push_back(acceleration_scaling * (bounds.acceleration_bounded_ ? bounds.max_acceleration_ : 10));
      limits.jerk.push_back(bounds.jerk_bounded_ ? bounds.max_jerk_ : 1000);
    }
  return limits;
}

Report smooth(robot_trajectory::RobotTrajectory& trajectory, const Limits& limits, double sample_period)
{
  Report report;
  if (!trajectory.getGroup())
  {
    report.error = "the trajectory has no joint group";
    return report;
  }
  if (trajectory.getWayPointCount() < 2)
    return report;

  // Joints without limits of position may turn by more than a full turn, so waypoints can be next to each other only after this.
  robot_trajectory::RobotTrajectory given(trajectory, true);
  given.unwind();

  const std::vector<int> places = variables(*trajectory.getGroup());
  if (places.empty() || limits.velocity.size() != places.size() || limits.acceleration.size() != places.size() ||
      limits.jerk.size() != places.size())
  {
    report.error = "there is not one limit for each variable of the group";
    return report;
  }

  const std::size_t count = given.getWayPointCount();
  std::vector<States> waypoints;
  std::vector<double> times;
  for (std::size_t i = 0; i < count; ++i)
  {
    waypoints.push_back(read(given.getWayPoint(i), places));
    times.push_back(given.getWayPointDurationFromPrevious(i));
  }
  const Slowing slowing = slow_down(waypoints, times, limits, [&](const States& start, const States& target, double least) {
    const motion::Result<motion::Moves> moves = motion::plan_joints(request(start, target, least, limits));
    return moves.ok() ? motion::Result<double>(duration(moves.value(), least)) : motion::Result<double>(moves.error(), moves.joint());
  });
  if (!slowing.report.error.empty())
    return slowing.report;

  robot_trajectory::RobotTrajectory result(trajectory.getRobotModel(), trajectory.getGroup());
  result.addSuffixWayPoint(given.getFirstWayPoint(), times[0]);
  for (std::size_t i = 1; i < count; ++i)
  {
    const double least = slowing.least[i];
    const motion::Moves moves = motion::plan_joints(request(slowing.states[i - 1], slowing.states[i], least, limits)).value();
    const double whole = duration(moves, least);
    const std::size_t points = std::max(1.0, std::ceil(whole / sample_period));
    for (std::size_t k = 1; k <= points; ++k)
    {
      States states = slowing.states[i];
      if (k < points)
        for (std::size_t j = 0; j < places.size(); ++j)
          states[j] = moves[j].sample(whole * k / points).value();
      append(result, given.getWayPoint(i), states, places, whole / points);
    }
  }
  trajectory.swap(result);
  return slowing.report;
}
}  // namespace motion_moveit_adapter
