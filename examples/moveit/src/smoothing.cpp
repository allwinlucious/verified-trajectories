#include <motion_moveit_adapter/smoothing.hpp>

#include <algorithm>
#include <cmath>

#include <motion.hpp>

namespace motion_moveit_adapter
{
namespace
{
constexpr double STEP = 1.1;     // how much slower a waypoint gets at a time
constexpr int MOST_STEPS = 41;  // 1.1⁴¹ is just below 50

using States = std::vector<motion::State>;  // one for each variable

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

// A motion of all joints to the next waypoint.
struct Segment
{
  double duration;
  std::vector<States> samples;  // at equal times, without the start, with the target
};

// The motions that `joints` asks for, or why there are none.
motion::Result<motion::Moves> plan(const motion::Joints& joints)
{
  // The next segment starts in the target. The library accepts targets from which no motion goes on within the limits.
  for (std::size_t j = 0; j < joints.size(); ++j)
  {
    const motion::State& target = joints[j].target;
    if (motion::check({ MOTION_POSITION, target, { target.p, 0, 0 }, joints[j].limits }).rule != 0)
      return { motion::Error::invalid_input, static_cast<std::uint32_t>(j) };
  }
  return motion::plan_joints(joints);
}

Segment sample(const motion::Moves& moves, const motion::Joints& joints, double period)
{
  // Joints that stand at their targets have a motion of 0 s, whatever the least duration is.
  Segment segment{ std::max(moves.duration().value().last, joints.min_duration), {} };
  const std::size_t count = std::max(1.0, std::ceil(segment.duration / period));
  for (std::size_t k = 1; k <= count; ++k)
  {
    States& states = segment.samples.emplace_back();
    for (std::size_t j = 0; j < joints.size(); ++j)
      states.push_back(k == count ? joints[j].target : moves[j].sample(segment.duration * k / count).value());
  }
  return segment;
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
  motion::Joints joints(places.size());
  joints.limits(limits.velocity, limits.acceleration, limits.jerk);
  if (joints.size() != places.size() || places.empty())
  {
    report.error = "there is not one limit for each variable of the group";
    return report;
  }

  const std::size_t count = given.getWayPointCount();
  std::vector<States> waypoints;
  for (std::size_t i = 0; i < count; ++i)
    waypoints.push_back(read(given.getWayPoint(i), places));
  for (std::size_t i = 1; i < count; ++i)
    for (std::size_t j = 0; j < places.size(); ++j)
    {
      // Time parameterization can pass a limit by its rounding.
      motion::State& state = waypoints[i][j];
      state.v = std::clamp(state.v, -limits.velocity[j], limits.velocity[j]);
      state.a = std::clamp(state.a, -limits.acceleration[j], limits.acceleration[j]);
    }

  // How many steps slower than given each waypoint is passed. The first one is where the robot is: it stays.
  std::vector<int> steps(count, 0);
  const auto state = [&](std::size_t i, std::size_t j) -> motion::State {
    const motion::State& given_state = waypoints[i][j];
    const double slower = std::pow(STEP, steps[i]);
    return { given_state.p, given_state.v / slower, given_state.a / (slower * slower) };
  };

  std::vector<Segment> segments(count);  // the one at i leads from waypoint i - 1 to i
  for (std::size_t i = 1; i < count;)
  {
    bool moving = false;
    for (std::size_t j = 0; j < joints.size(); ++j)
    {
      joints[j].current = state(i - 1, j);
      joints[j].target = state(i, j);
      moving = moving || joints[j].current.v != 0 || joints[j].target.v != 0;
    }
    joints.min_duration = given.getWayPointDurationFromPrevious(i) * (std::pow(STEP, steps[i - 1]) + std::pow(STEP, steps[i])) / 2;

    const motion::Result<motion::Moves> moves = plan(joints);
    if (moves.ok() && (!moving || steps[i] == MOST_STEPS || moves.value().duration().value().last <= STEP * joints.min_duration))
    {
      segments[i] = sample(moves.value(), joints, sample_period);
      ++i;
      continue;
    }
    ++(moves.ok() ? report.detours : report.refused);
    if (steps[i] == MOST_STEPS)
    {
      report.error = "no motion to waypoint " + std::to_string(i) + ", however slow: " + motion::text(moves.error());
      return report;
    }
    // A joint that brakes as hard as it can is slowed down by its neighbours only, so no waypoint is more than one step faster than the next.
    ++steps[i];
    for (std::size_t k = i + 1; k < count; ++k)
      steps[k] = std::max(steps[k], steps[k - 1] - 1);
    while (i > 1 && steps[i - 1] < steps[i] - 1)
    {
      --i;
      steps[i] = steps[i + 1] - 1;
    }
  }

  robot_trajectory::RobotTrajectory result(trajectory.getRobotModel(), trajectory.getGroup());
  result.addSuffixWayPoint(given.getFirstWayPoint(), given.getWayPointDurationFromPrevious(0));
  for (std::size_t i = 1; i < count; ++i)
  {
    for (const States& states : segments[i].samples)
      append(result, given.getWayPoint(i), states, places, segments[i].duration / segments[i].samples.size());
    report.stretched += std::max(steps[i - 1], steps[i]) > 0;
  }
  trajectory.swap(result);
  return report;
}
}  // namespace motion_moveit_adapter
