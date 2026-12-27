// Makes the segments of a MoveIt trajectory keep a jerk limit, with the packaged motion library.
#pragma once

#include <cstddef>
#include <string>
#include <vector>

#include <moveit/robot_model/joint_model_group.hpp>
#include <moveit/robot_trajectory/robot_trajectory.hpp>

namespace motion_moveit_adapter
{
// One value for each variable of the group's active joints, in the order of variables().
struct Limits
{
  std::vector<double> velocity, acceleration, jerk;
};

// The places in a robot state of the variables that are planned. Mimic joints follow theirs and are not among them.
std::vector<int> variables(const moveit::core::JointModelGroup& group);

// The limits of the robot model, those of speed and acceleration times the factors. Where the model has none it is 5 rad/s, 10 rad/s² and
// 1000 rad/s³, as in MoveIt's own smoothing.
Limits model_limits(const moveit::core::JointModelGroup& group, double velocity_scaling, double acceleration_scaling);

struct Report
{
  std::string error;           // empty: done
  std::vector<double> slower;  // for each waypoint, how many times slower than given it is passed
  std::size_t stretched = 0;   // segments that take longer than given, by more than 1e-9 s
  std::size_t refused = 0;     // how often the library had no motion
};

// Plans each segment from waypoint to waypoint with all joints arriving together, no sooner than given, and replaces the trajectory
// by samples of these motions. All waypoints stay among them, with the given positions. Those between the first and the last are passed
// slower, in steps of 1.1 times up to 50 times, where the library has no motion otherwise or where that makes the whole shorter.
// Speeds and accelerations up to a share of 1e-6 past a limit are cut to it, but for the first waypoint, also those of the last.
// After an error the trajectory is as it was. `sample_period` is the longest time between two points of the result, in seconds.
Report smooth(robot_trajectory::RobotTrajectory& trajectory, const Limits& limits, double sample_period = 0.01);
}  // namespace motion_moveit_adapter
