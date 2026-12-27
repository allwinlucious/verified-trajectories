// Trajectories of seven joints through random waypoints in motion, smoothed by this package's adapter and by MoveIt's own, each loaded
// as MoveIt loads it. Prints a table of both.
#include <motion_moveit_adapter/smoothing.hpp>

#include <cmath>
#include <cstdio>
#include <random>

#include <gtest/gtest.h>
#include <motion.hpp>
#include <moveit/planning_interface/planning_response_adapter.hpp>
#include <moveit/trajectory_processing/time_optimal_trajectory_generation.hpp>
#include <moveit/utils/robot_model_test_utils.hpp>
#include <moveit_msgs/msg/move_it_error_codes.hpp>
#include <pluginlib/class_loader.hpp>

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

  // Each step from one point to the next keeps the limits, and no more than the jerk limit allows changes in it: neither position nor
  // speed nor acceleration jumps, at a waypoint or elsewhere. The positions of all given waypoints are there, passed no faster than given.
  void expect_smooth(const RobotTrajectory& given, const RobotTrajectory& out) const
  {
    constexpr double ROUNDING = 1e-10;
    std::size_t next = 1;
    for (std::size_t k = 0; k < out.getWayPointCount(); ++k)
    {
      const double h = out.getWayPointDurationFromPrevious(k);
      bool waypoint = next < given.getWayPointCount();
      for (std::size_t j = 0; j < places.size(); ++j)
      {
        const auto at = [&](const moveit::core::RobotState& point) -> motion::State {
          return { point.getVariablePosition(places[j]), point.getVariableVelocity(places[j]), point.getVariableAcceleration(places[j]) };
        };
        const motion::State x = at(out.getWayPoint(k));
        ASSERT_LE(std::abs(x.v), limits.velocity[j] * (1 + ROUNDING));
        ASSERT_LE(std::abs(x.a), limits.acceleration[j] * (1 + ROUNDING));
        waypoint = waypoint && x.p == at(given.getWayPoint(next)).p;
        if (k == 0)
          continue;
        ASSERT_GT(h, 0);
        ASSERT_LE(h, 0.01 * (1 + ROUNDING));
        const motion::State w = at(out.getWayPoint(k - 1));
        const double jerk = limits.jerk[j];
        ASSERT_NEAR(x.a, w.a, jerk * h + ROUNDING);
        ASSERT_NEAR(x.v, w.v + w.a * h, jerk * h * h / 2 + ROUNDING);
        ASSERT_NEAR(x.p, w.p + w.v * h + w.a * h * h / 2, jerk * h * h * h / 6 + ROUNDING);
      }
      if (k == 0 || !waypoint)
        continue;
      for (const int i : places)
        ASSERT_LE(std::abs(out.getWayPoint(k).getVariableVelocity(i)), std::abs(given.getWayPoint(next).getVariableVelocity(i)));
      ++next;
    }
    EXPECT_EQ(next, given.getWayPointCount());
    for (const int i : places)
      EXPECT_EQ(out.getLastWayPoint().getVariablePosition(i), given.getLastWayPoint().getVariablePosition(i));
  }

  // Segments that are shorter than the least time in which all joints get from their first to their last state within the limits.
  std::size_t too_short(const RobotTrajectory& trajectory) const
  {
    std::size_t found = 0;
    motion::Joints joints(places.size());
    joints.limits(limits.velocity, limits.acceleration, limits.jerk);
    const auto read = [&](const moveit::core::RobotState& point, std::size_t j) -> motion::State {
      return { point.getVariablePosition(places[j]),
               std::clamp(point.getVariableVelocity(places[j]), -limits.velocity[j], limits.velocity[j]),
               std::clamp(point.getVariableAcceleration(places[j]), -limits.acceleration[j], limits.acceleration[j]) };
    };
    for (std::size_t i = 1; i < trajectory.getWayPointCount(); ++i)
    {
      for (std::size_t j = 0; j < places.size(); ++j)
      {
        joints[j].current = read(trajectory.getWayPoint(i - 1), j);
        joints[j].target = read(trajectory.getWayPoint(i), j);
      }
      const motion::Result<motion::Moves> moves = motion::plan_joints(joints);
      found += !moves.ok() || moves.value().duration().value().last > trajectory.getWayPointDurationFromPrevious(i) * (1 + 1e-9);
    }
    return found;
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
  std::string table = "| Waypoints | Jerk limit | Trajectories | Segments | Given | MoveIt's | Failed | Stretched | Too short | Adapter's | Failed "
                      "| Stretched | Refused | Detours | MoveIt's / adapter's shorter |\n|---|" + [] {
                        std::string columns;
                        for (int i = 0; i < 14; ++i)
                          columns += "---:|";
                        return columns;
                      }() + "\n";
  for (const double jerk : { 300.0, 30.0 })
  {
    limit_jerk(jerk);
    for (const auto& [name, make] : kinds)
    {
      std::size_t segments = 0, present_failed = 0, present_stretched = 0, short_segments = 0, failed = 0, stretched = 0, refused = 0,
                  detours = 0, present_shorter = 0, adapter_shorter = 0;
      double given_time = 0, present_time = 0, adapter_time = 0;  // of the trajectories that both smooth
      for (int n = 0; n < TRAJECTORIES; ++n)
      {
        SCOPED_TRACE(std::string(name) + ", trajectory " + std::to_string(n));
        const RobotTrajectory given = (this->*make)();
        segments += given.getWayPointCount() - 1;

        const planning_interface::MotionPlanResponse old = run(*present, given), now = run(*adapter, given);
        const bool old_ok = old.error_code.val == moveit_msgs::msg::MoveItErrorCodes::SUCCESS;
        const bool now_ok = now.error_code.val == moveit_msgs::msg::MoveItErrorCodes::SUCCESS;
        present_failed += !old_ok;
        failed += !now_ok;
        if (old_ok)
        {
          short_segments += too_short(*old.trajectory);
          for (std::size_t i = 1; i < given.getWayPointCount(); ++i)
            present_stretched += old.trajectory->getWayPointDurationFromPrevious(i) > given.getWayPointDurationFromPrevious(i);
        }
        if (now_ok)
          expect_smooth(given, *now.trajectory);

        RobotTrajectory again(given, true);
        const Report report = smooth(again, limits);
        EXPECT_EQ(report.error.empty(), now_ok);
        EXPECT_EQ(again.getDuration(), now.trajectory->getDuration());
        stretched += report.stretched;
        refused += report.refused;
        detours += report.detours;
        if (old_ok && now_ok)
        {
          given_time += given.getDuration();
          present_time += old.trajectory->getDuration();
          adapter_time += now.trajectory->getDuration();
          const double longer = now.trajectory->getDuration() - old.trajectory->getDuration();
          present_shorter += longer > 1e-9;
          adapter_shorter += longer < -1e-9;
        }
      }
      char row[400];
      std::snprintf(row, sizeof row,
                    "| %s | %g | %d | %zu | %.1f s | %.1f s | %zu | %zu | %zu | %.1f s | %zu | %zu | %zu | %zu | %zu / %zu |\n", name, jerk,
                    TRAJECTORIES, segments, given_time, present_time, present_failed, present_stretched, short_segments, adapter_time,
                    failed, stretched, refused, detours, present_shorter, adapter_shorter);
      table += row;
      EXPECT_EQ(failed, 0u);
    }
  }
  std::printf("%s", table.c_str());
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
