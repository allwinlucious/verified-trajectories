// Trajectories of seven joints through random waypoints in motion, smoothed by this package's adapter and by MoveIt's own, each loaded
// as MoveIt loads it, and by this package's method with the Ruckig library as its solver. Prints tables of the three.
#include <slowing.hpp>

#include <cfenv>
#include <cmath>
#include <cstdio>
#include <optional>
#include <random>

#include <gtest/gtest.h>
#include <motion.hpp>
#include <moveit/planning_interface/planning_response_adapter.hpp>
#include <moveit/trajectory_processing/time_optimal_trajectory_generation.hpp>
#include <moveit/utils/robot_model_test_utils.hpp>
#include <moveit_msgs/msg/move_it_error_codes.hpp>
#include <pluginlib/class_loader.hpp>
#include <ruckig/ruckig.hpp>

namespace
{
using robot_trajectory::RobotTrajectory;
using namespace motion_moveit_adapter;

constexpr double PI = 3.14159265358979323846;
constexpr int TRAJECTORIES = 10;  // of each kind

class Waypoints : public testing::Test
{
public:
  // The arm of MoveIt's own tests, with the accelerations of its MoveIt configuration.
  void limit_jerk(double jerk)
  {
    model = moveit::core::loadTestingRobotModel("panda");
    const double accelerations[] = { 3.75, 1.875, 2.5, 3.125, 3.75, 5, 5 };
    for (int j = 0; j < 7; ++j)
    {
      const std::string name = "panda_joint" + std::to_string(j + 1);
      moveit::core::VariableBounds bounds = model->getVariableBounds(name);
      bounds.acceleration_bounded_ = bounds.jerk_bounded_ = true;
      bounds.max_acceleration_ = accelerations[j];
      bounds.min_acceleration_ = -accelerations[j];
      bounds.max_jerk_ = jerk;
      bounds.min_jerk_ = -jerk;
      model->getJointModel(name)->setVariableBounds(name, bounds);
    }
    group = model->getJointModelGroup("panda_arm");
    places = variables(*group);
    limits = model_limits(*group, 1, 1);
    ASSERT_EQ(places.size(), 7u);
  }

  double random(double low, double high)
  {
    return std::uniform_real_distribution<double>(low, high)(generator);
  }

  moveit::core::RobotState state() const
  {
    moveit::core::RobotState out(model);
    out.setToDefaultValues();
    out.zeroVelocities();
    out.zeroAccelerations();
    return out;
  }

  // Six random positions of the arm, timed by MoveIt's time parameterization: a waypoint every 0.1 s, from rest to rest.
  RobotTrajectory timed()
  {
    RobotTrajectory out(model, group);
    for (int k = 0; k < 6; ++k)
    {
      moveit::core::RobotState waypoint = state();
      for (const int i : places)
      {
        const moveit::core::VariableBounds& bounds = model->getVariableBounds(model->getVariableNames()[i]);
        waypoint.setVariablePosition(i, random(bounds.min_position_, bounds.max_position_));
      }
      out.addSuffixWayPoint(waypoint, 0);
    }
    EXPECT_TRUE(trajectory_processing::TimeOptimalTrajectoryGeneration().computeTimeStamps(out));
    return out;
  }

  // Each joint on a sine of its own that keeps its limits, seen every 0.1 s: all waypoints in motion, the first and the last one too.
  RobotTrajectory sines()
  {
    RobotTrajectory out(model, group);
    std::vector<double> size, rate, phase;
    for (std::size_t j = 0; j < 7; ++j)
    {
      rate.push_back(random(0.5, 4));
      const double w = rate.back();
      size.push_back(0.8 * std::min({ limits.velocity[j] / w, limits.acceleration[j] / (w * w), limits.jerk[j] / (w * w * w) }));
      phase.push_back(random(0, 2 * PI));
    }
    for (int k = 0; k <= 30; ++k)
    {
      moveit::core::RobotState waypoint = state();
      for (std::size_t j = 0; j < 7; ++j)
      {
        const double angle = rate[j] * 0.1 * k + phase[j];
        waypoint.setVariablePosition(places[j], size[j] * std::sin(angle));
        waypoint.setVariableVelocity(places[j], size[j] * rate[j] * std::cos(angle));
        waypoint.setVariableAcceleration(places[j], -size[j] * rate[j] * rate[j] * std::sin(angle));
      }
      out.addSuffixWayPoint(waypoint, k == 0 ? 0 : 0.1);
    }
    return out;
  }

  // Positions, speeds and accelerations that do not know of each other.
  RobotTrajectory unrelated()
  {
    RobotTrajectory out(model, group);
    moveit::core::RobotState waypoint = state();
    for (int k = 0; k < 10; ++k)
    {
      for (std::size_t j = 0; j < 7; ++j)
      {
        waypoint.setVariablePosition(places[j], waypoint.getVariablePosition(places[j]) + random(-0.5, 0.5));
        waypoint.setVariableVelocity(places[j], random(-0.9, 0.9) * limits.velocity[j]);
        waypoint.setVariableAcceleration(places[j], random(-0.9, 0.9) * limits.acceleration[j]);
      }
      out.addSuffixWayPoint(waypoint, k == 0 ? 0 : random(0.1, 1));
    }
    return out;
  }

  States read(const moveit::core::RobotState& point) const
  {
    States states;
    for (const int i : places)
      states.push_back({ point.getVariablePosition(i), point.getVariableVelocity(i), point.getVariableAcceleration(i) });
    return states;
  }

  // The same with speeds and accelerations cut to the limits, which MoveIt's trajectories can pass by their rounding.
  States cut(const moveit::core::RobotState& point) const
  {
    States states = read(point);
    for (std::size_t j = 0; j < states.size(); ++j)
    {
      states[j].v = std::clamp(states[j].v, -limits.velocity[j], limits.velocity[j]);
      states[j].a = std::clamp(states[j].a, -limits.acceleration[j], limits.acceleration[j]);
    }
    return states;
  }

  // Each step from one point to the next keeps the limits, and no more than the jerk limit allows changes in it: neither position nor
  // speed nor acceleration jumps, at a waypoint or elsewhere. All given waypoints are there, each with its speed divided by the reported
  // slowdown and its acceleration by its square, and exactly as given where that is 1, as it is for the first and the last one.
  void expect_smooth(const RobotTrajectory& given, const RobotTrajectory& out, const Report& report) const
  {
    constexpr double ROUNDING = 1e-10;
    ASSERT_EQ(report.error, "");
    ASSERT_EQ(report.slower.size(), given.getWayPointCount());
    EXPECT_EQ(report.slower.front(), 1);
    EXPECT_EQ(report.slower.back(), 1);
    std::size_t next = 0;
    States before;
    for (std::size_t k = 0; k < out.getWayPointCount(); ++k)
    {
      const double h = out.getWayPointDurationFromPrevious(k);
      const States now = read(out.getWayPoint(k));
      for (std::size_t j = 0; j < now.size(); ++j)
      {
        const motion::State& x = now[j];
        ASSERT_LE(std::abs(x.v), limits.velocity[j] * (1 + ROUNDING));
        ASSERT_LE(std::abs(x.a), limits.acceleration[j] * (1 + ROUNDING));
        if (k == 0)
          continue;
        ASSERT_GT(h, 0);
        ASSERT_LE(h, 0.01 * (1 + ROUNDING));
        const motion::State& w = before[j];
        const double jerk = limits.jerk[j];
        ASSERT_NEAR(x.a, w.a, jerk * h + ROUNDING);
        ASSERT_NEAR(x.v, w.v + w.a * h, jerk * h * h / 2 + ROUNDING);
        ASSERT_NEAR(x.p, w.p + w.v * h + w.a * h * h / 2, jerk * h * h * h / 6 + ROUNDING);
      }
      before = now;
      if (next == given.getWayPointCount())
        continue;
      const States raw = read(given.getWayPoint(next)), full = next == 0 ? raw : cut(given.getWayPoint(next));
      const double slower = report.slower[next];
      bool here = true;
      for (std::size_t j = 0; j < now.size(); ++j)
        here = here && now[j].p == full[j].p &&
               (slower == 1 ? now[j].v == full[j].v && now[j].a == full[j].a :
                              std::abs(now[j].v - raw[j].v / slower) <= 2e-6 * limits.velocity[j] &&
                                  std::abs(now[j].a - raw[j].a / slower / slower) <= 2e-6 * limits.acceleration[j]);
      next += here;
      ASSERT_TRUE(k + 1 < out.getWayPointCount() || here) << "waypoint " << next << " is not reached";
    }
    EXPECT_EQ(next, given.getWayPointCount());
    const States end = cut(given.getLastWayPoint());
    for (std::size_t j = 0; j < end.size(); ++j)
    {
      EXPECT_EQ(before[j].p, end[j].p);
      EXPECT_EQ(before[j].v, end[j].v);
      EXPECT_EQ(before[j].a, end[j].a);
    }
  }

  motion::Result<double> ask_motion(const States& start, const States& target, double least) const
  {
    motion::Joints joints(start.size());
    joints.limits(limits.velocity, limits.acceleration, limits.jerk);
    for (std::size_t j = 0; j < start.size(); ++j)
    {
      joints[j].current = start[j];
      joints[j].target = target[j];
    }
    joints.min_duration = least;
    const motion::Result<motion::Moves> moves = motion::plan_joints(joints);
    if (!moves.ok())
      return moves.error();
    return std::max(least, moves.value().duration().value().last);
  }

  motion::Result<double> ask_ruckig(const States& start, const States& target, double least) const
  {
    ruckig::Ruckig<ruckig::DynamicDOFs> solver(start.size());
    ruckig::InputParameter<ruckig::DynamicDOFs> input(start.size());
    ruckig::Trajectory<ruckig::DynamicDOFs> trajectory(start.size());
    for (std::size_t j = 0; j < start.size(); ++j)
    {
      input.current_position[j] = start[j].p;
      input.current_velocity[j] = start[j].v;
      input.current_acceleration[j] = start[j].a;
      input.target_position[j] = target[j].p;
      input.target_velocity[j] = target[j].v;
      input.target_acceleration[j] = target[j].a;
      input.max_velocity[j] = limits.velocity[j];
      input.max_acceleration[j] = limits.acceleration[j];
      input.max_jerk[j] = limits.jerk[j];
    }
    if (least > 0)
      input.minimum_duration = least;
    const ruckig::Result result = solver.calculate(input, trajectory);
    if (result != ruckig::Result::Working && result != ruckig::Result::Finished)
      return motion::Error::invalid_input;
    return std::max(least, trajectory.get_duration());
  }

  // Segments of a trajectory that a solver judges with the states as they are: shorter than the least time from the first to the last, or
  // without any motion. Of the second ones, those that are too short with the states cut to the limits.
  struct Judged
  {
    std::size_t too_short = 0, refused = 0, cut_too_short = 0;
  };
  template <class Ask>
  void judge(const RobotTrajectory& trajectory, Ask ask, Judged& found) const
  {
    for (std::size_t i = 1; i < trajectory.getWayPointCount(); ++i)
    {
      const moveit::core::RobotState &start = trajectory.getWayPoint(i - 1), &target = trajectory.getWayPoint(i);
      const double time = trajectory.getWayPointDurationFromPrevious(i) * (1 + 1e-6);
      const motion::Result<double> least = (this->*ask)(read(start), read(target), 0);
      found.too_short += least.ok() && least.value() > time;
      if (least.ok())
        continue;
      ++found.refused;
      const motion::Result<double> with_cut = (this->*ask)(cut(start), cut(target), 0);
      found.cut_too_short += with_cut.ok() && with_cut.value() > time;
    }
  }

  // This package's method with the Ruckig library as its solver: the whole duration, or nothing.
  std::optional<double> method_with_ruckig(const RobotTrajectory& given) const
  {
    std::vector<States> waypoints;
    std::vector<double> times;
    for (std::size_t i = 0; i < given.getWayPointCount(); ++i)
    {
      waypoints.push_back(read(given.getWayPoint(i)));
      times.push_back(given.getWayPointDurationFromPrevious(i));
    }
    const Slowing slowing =
        slow_down(waypoints, times, limits, [this](const States& a, const States& b, double least) { return ask_ruckig(a, b, least); });
    if (!slowing.report.error.empty())
      return std::nullopt;
    double sum = 0;
    for (std::size_t i = 1; i < waypoints.size(); ++i)
      sum += ask_ruckig(slowing.states[i - 1], slowing.states[i], slowing.least[i]).value();
    return sum;
  }

  // One joint of the seven moves, with the limits 1 rad/s, 1 rad/s² and 10 rad/s³.
  RobotTrajectory one_joint(const States& waypoints, const std::vector<double>& times)
  {
    limit_jerk(300);
    limits = { std::vector<double>(7, 1), std::vector<double>(7, 1), std::vector<double>(7, 10) };
    RobotTrajectory out(model, group);
    for (std::size_t i = 0; i < waypoints.size(); ++i)
    {
      moveit::core::RobotState waypoint = state();
      waypoint.setVariablePosition(places[0], waypoints[i].p);
      waypoint.setVariableVelocity(places[0], waypoints[i].v);
      waypoint.setVariableAcceleration(places[0], waypoints[i].a);
      out.addSuffixWayPoint(waypoint, times[i]);
    }
    return out;
  }

  planning_interface::MotionPlanResponse run(const planning_interface::PlanningResponseAdapter& adapter, const RobotTrajectory& given) const
  {
    planning_interface::MotionPlanRequest request;
    request.max_velocity_scaling_factor = request.max_acceleration_scaling_factor = 1;
    planning_interface::MotionPlanResponse response;
    response.trajectory = std::make_shared<RobotTrajectory>(given, true);
    adapter.adapt(nullptr, request, response);
    return response;
  }

  moveit::core::RobotModelPtr model;
  const moveit::core::JointModelGroup* group = nullptr;
  std::vector<int> places;
  Limits limits;
  std::mt19937 generator{ 248 };
};

TEST_F(Waypoints, beside_moveits_own_smoothing)
{
  pluginlib::ClassLoader<planning_interface::PlanningResponseAdapter> loader("moveit_core",
                                                                             "planning_interface::PlanningResponseAdapter");
  const auto present = loader.createUniqueInstance("default_planning_response_adapters/AddRuckigTrajectorySmoothing");
  const auto adapter = loader.createUniqueInstance("motion_moveit_adapter/JerkLimitedSmoothing");
  const std::pair<const char*, RobotTrajectory (Waypoints::*)()> kinds[] = { { "timed by MoveIt", &Waypoints::timed },
                                                                             { "on sines", &Waypoints::sines },
                                                                             { "unrelated states", &Waypoints::unrelated } };
  std::string durations = "| Waypoints | Jerk limit | Segments | Given | MoveIt's | Adapter's | Its method with Ruckig | Shorter | Failed | Waypoints slowed "
                          "| Segments longer than given | Refused |\n|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n";
  std::string judged = "| Waypoints | Jerk limit | Segments | Too short for Ruckig | Refused by Ruckig | Of these too short if cut "
                       "| Too short for this library | Refused by this library | Of these too short if cut |\n"
                       "|---|---:|---:|---:|---:|---:|---:|---:|---:|\n";
  for (const double jerk : { 300.0, 30.0 })
  {
    limit_jerk(jerk);
    for (const auto& [name, make] : kinds)
    {
      std::size_t segments = 0, slowed = 0, stretched = 0, refused = 0, present_failed = 0, failed = 0, ruckig_failed = 0,
                  present_shorter = 0, adapter_shorter = 0;
      double given_time = 0, present_time = 0, adapter_time = 0, ruckig_time = 0;  // of the trajectories that all three smooth
      Judged by_motion, by_ruckig;
      for (int n = 0; n < TRAJECTORIES; ++n)
      {
        SCOPED_TRACE(std::string(name) + ", trajectory " + std::to_string(n));
        const RobotTrajectory given = (this->*make)();
        segments += given.getWayPointCount() - 1;
        const planning_interface::MotionPlanResponse old = run(*present, given), now = run(*adapter, given);
        const bool old_ok = old.error_code.val == moveit_msgs::msg::MoveItErrorCodes::SUCCESS;
        const bool now_ok = now.error_code.val == moveit_msgs::msg::MoveItErrorCodes::SUCCESS;
        const std::optional<double> other = method_with_ruckig(given);
        present_failed += !old_ok;
        failed += !now_ok;
        ruckig_failed += !other;
        if (old_ok)
        {
          judge(*old.trajectory, &Waypoints::ask_motion, by_motion);
          judge(*old.trajectory, &Waypoints::ask_ruckig, by_ruckig);
        }

        RobotTrajectory again(given, true);
        const Report report = smooth(again, limits);
        EXPECT_EQ(report.error.empty(), now_ok);
        EXPECT_EQ(again.getWayPointDurations(), now.trajectory->getWayPointDurations());
        if (now_ok)
          expect_smooth(given, *now.trajectory, report);
        slowed += std::count_if(report.slower.begin(), report.slower.end(), [](double times) { return times > 1; });
        stretched += report.stretched;
        refused += report.refused;
        if (old_ok && now_ok && other)
        {
          given_time += given.getDuration();
          present_time += old.trajectory->getDuration();
          adapter_time += now.trajectory->getDuration();
          ruckig_time += *other;
          const double longer = now.trajectory->getDuration() - old.trajectory->getDuration();
          present_shorter += longer > 1e-9;
          adapter_shorter += longer < -1e-9;
        }
      }
      char row[400];
      std::snprintf(row, sizeof row, "| %s | %g | %zu | %.2f s | %.2f s | %.2f s | %.2f s | %zu / %zu | %zu / %zu / %zu | %zu | %zu | %zu |\n", name, jerk,
                    segments, given_time, present_time, adapter_time, ruckig_time, present_shorter, adapter_shorter, present_failed, failed, ruckig_failed, slowed, stretched,
                    refused);
      durations += row;
      std::snprintf(row, sizeof row, "| %s | %g | %zu | %zu | %zu | %zu | %zu | %zu | %zu |\n", name, jerk, segments, by_ruckig.too_short, by_ruckig.refused,
                    by_ruckig.cut_too_short, by_motion.too_short, by_motion.refused, by_motion.cut_too_short);
      judged += row;
      EXPECT_EQ(failed, 0u);
    }
  }
  std::printf("%s\n%s", durations.c_str(), judged.c_str());
}

TEST_F(Waypoints, no_slower_than_worth_it)
{
  // From the second waypoint on nothing hinders the joint, which needs 1.7 s to get there.
  const RobotTrajectory given = one_joint({ { 0, 0, 0 }, { 1, 0.5, 0 }, { 2, 0.5, 0 } }, { 0, 0.1, 2 });
  RobotTrajectory out(given, true);
  expect_smooth(given, out, smooth(out, limits));
  EXPECT_LT(out.getDuration(), 3.71);

  // A turn at the start, then 58 even segments.
  States waypoints{ { 0, 0.3, 0 } };
  std::vector<double> times{ 0 };
  for (int i = 0; i <= 58; ++i)
  {
    waypoints.push_back({ -0.03 - 0.03 * i, -0.3, 0 });
    times.push_back(0.1);
  }
  const RobotTrajectory turning = one_joint(waypoints, times);
  RobotTrajectory turned(turning, true);
  expect_smooth(turning, turned, smooth(turned, limits));
  EXPECT_LT(turned.getDuration(), 6.61);
}

TEST_F(Waypoints, the_last_waypoint_keeps_its_speed)
{
  const RobotTrajectory given = one_joint({ { 0, 0, 0 }, { 0.01, 0.9, 0 } }, { 0, 0.1 });
  RobotTrajectory out(given, true);
  expect_smooth(given, out, smooth(out, limits));
  EXPECT_EQ(out.getLastWayPoint().getVariableVelocity(places[0]), 0.9);

  // The one exception: what is past a limit by rounding, up to a share of 1e-6, is cut to it.
  const RobotTrajectory rounded = one_joint({ { 0, 1, 0 }, { 1, 1.0000005, 0 } }, { 0, 1 });
  RobotTrajectory at_limit(rounded, true);
  expect_smooth(rounded, at_limit, smooth(at_limit, limits));
  EXPECT_EQ(at_limit.getLastWayPoint().getVariableVelocity(places[0]), 1);
  RobotTrajectory past = one_joint({ { 0, 1, 0 }, { 1, 1.000002, 0 } }, { 0, 1 });
  EXPECT_NE(smooth(past, limits).error, "");
}

TEST_F(Waypoints, a_growth_below_a_millisecond_is_reported)
{
  RobotTrajectory given = one_joint({ { 0, 1, 0 }, { 1, 1, 0 } }, { 0, 0.9995 });
  EXPECT_EQ(smooth(given, limits).stretched, 1u);
}

TEST_F(Waypoints, a_speed_past_its_limit_is_reported)
{
  const RobotTrajectory given = one_joint({ { 0, 1, 0 }, { 0.5, 1.05, 0 }, { 1, 1, 0 } }, { 0, 0.5, 0.5 });
  RobotTrajectory out(given, true);
  const Report report = smooth(out, limits);
  expect_smooth(given, out, report);
  EXPECT_GT(report.slower[1], 1);
  EXPECT_GT(report.stretched, 0u);
  // The last one is not changed, so there is no motion.
  RobotTrajectory end = one_joint({ { 0, 1, 0 }, { 0.5, 1.05, 0 } }, { 0, 0.5 });
  EXPECT_NE(smooth(end, limits).error, "");
}

TEST_F(Waypoints, the_reason_is_the_right_one)
{
  RobotTrajectory given = one_joint({ { 0, 0, 0 }, { 0.5, 0.1, 0 }, { 1, 0, 0 } }, { 0, 1, 1 });
  ASSERT_EQ(std::fesetround(FE_UPWARD), 0);
  const Report settings = smooth(given, limits);
  std::fesetround(FE_TONEAREST);
  EXPECT_NE(settings.error.find("this thread does not round to nearest"), std::string::npos) << settings.error;
  RobotTrajectory slow = one_joint({ { 0, 0, 0 }, { 1, 0, 0 } }, { 0, 8000 });
  const Report longest = smooth(slow, limits);
  EXPECT_NE(longest.error.find("it is given 8000"), std::string::npos) << longest.error;
  EXPECT_EQ(longest.refused, 0u);
}

TEST_F(Waypoints, no_motion_is_an_error_and_changes_nothing)
{
  limit_jerk(300);
  const RobotTrajectory given = sines();
  RobotTrajectory out(given, true);
  limits.velocity[3] = 0;  // this joint must not move
  const Report report = smooth(out, limits);
  EXPECT_FALSE(report.error.empty());
  EXPECT_GT(report.refused, 0u);
  ASSERT_EQ(out.getWayPointCount(), given.getWayPointCount());
  EXPECT_EQ(out.getWayPointDurations(), given.getWayPointDurations());
  for (std::size_t i = 0; i < given.getWayPointCount(); ++i)
    EXPECT_EQ(out.getWayPoint(i).distance(given.getWayPoint(i)), 0);
}
}  // namespace
