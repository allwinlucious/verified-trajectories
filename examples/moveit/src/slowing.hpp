// How fast each waypoint is passed. Knows no solver: it asks one, so that the tests can ask another.
#pragma once

#include <motion_moveit_adapter/smoothing.hpp>

#include <functional>

#include <motion.hpp>

namespace motion_moveit_adapter
{
using States = std::vector<motion::State>;  // one for each joint

// The time in which all joints get from one state to the other together, no less than `least`, or the error in its place.
using Solver = std::function<motion::Result<double>(const States& start, const States& target, double least)>;

struct Slowing
{
  Report report;
  std::vector<States> states;  // of each waypoint, as slow as it is passed
  std::vector<double> least;   // what the solver was asked for, for the segment that ends in each waypoint
};

// `given` are the times from the waypoint before. The first and the last waypoint are not slowed down.
Slowing slow_down(const std::vector<States>& waypoints, const std::vector<double>& given, const Limits& limits, const Solver& solver);
}  // namespace motion_moveit_adapter
