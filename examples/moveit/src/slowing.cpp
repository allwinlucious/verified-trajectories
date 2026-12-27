#include "slowing.hpp"

#include <algorithm>
#include <cmath>
#include <limits>
#include <map>
#include <tuple>

namespace motion_moveit_adapter
{
namespace
{
constexpr double STEP = 1.1;        // how much slower a waypoint gets at a time
constexpr int MOST_STEPS = 41;      // 1.1⁴¹ is just below 50
constexpr double ROUNDING = 1e-6;   // by which share time parameterization may pass a limit
constexpr double WORTH = 1e-3;      // s, a smaller gain does not count
constexpr double LONGEST = 7000;    // s, the longest motion of the library
constexpr double SAME = 1e-9;       // s, a shorter growth is rounding

using Steps = std::vector<int>;

// The time of some segments: first how many have no motion, then the seconds of the others.
struct Cost
{
  int refused = 0;
  double time = 0;

  bool operator<(const Cost& other) const
  {
    return refused != other.refused ? refused < other.refused : time < other.time - WORTH;
  }
};

class Search
{
public:
  Search(const std::vector<States>& waypoints, const std::vector<double>& given, const Limits& limits, const Solver& solver)
    : waypoints_(waypoints), given_(given), limits_(limits), solver_(solver), last_(waypoints.size() - 1)
  {
  }

  Slowing run()
  {
    Slowing out;
    Steps steps(last_ + 1, 0);
    for (std::size_t i = 1; i < last_; ++i)
      while (steps[i] < MOST_STEPS && !within(at(i, steps[i])))
        ++steps[i];
    for (std::size_t i = 1; i <= last_; ++i)
      if (!(given_[i] >= 0 && given_[i] <= LONGEST))
        return failed(out, i, "it is given " + std::to_string(given_[i]) + " s, and a motion takes from 0 to 7000 s");

    // Each round makes the whole shorter by WORTH, or gives a motion to one more segment, so this ends.
    for (bool better = true; better;)
    {
      better = false;
      for (std::size_t i = 1; i <= last_; ++i)
        better = improve(steps, i) || better;
      if (error_ == motion::Error::float_settings)
        break;
    }

    for (std::size_t i = 0; i <= last_; ++i)
    {
      out.states.push_back(cut(at(i, steps[i]), i));
      out.report.slower.push_back(std::pow(STEP, steps[i]));
      out.least.push_back(i == 0 ? 0 : least(steps, i));
    }
    out.report.refused = refused_;
    for (std::size_t i = 1; i <= last_; ++i)
    {
      const motion::Result<double> time = ask(steps, i);
      if (!time.ok())
        return failed(out, i, motion::text(time.error()));
      out.report.stretched += time.value() > given_[i] + SAME;
    }
    return out;
  }

private:
  static Slowing& failed(Slowing& out, std::size_t i, const std::string& reason)
  {
    out.report.error = "no motion to waypoint " + std::to_string(i) + ": " + reason;
    return out;
  }

  States at(std::size_t i, int steps) const
  {
    const double slower = std::pow(STEP, steps);
    States states = waypoints_[i];
    for (motion::State& state : states)
      state = { state.p, state.v / slower, state.a / (slower * slower) };
    return states;
  }

  bool within(const States& states) const
  {
    for (std::size_t j = 0; j < states.size(); ++j)
      if (std::abs(states[j].v) > limits_.velocity[j] * (1 + ROUNDING) || std::abs(states[j].a) > limits_.acceleration[j] * (1 + ROUNDING))
        return false;
    return true;
  }

  // Takes away what a target passes a limit by through rounding. What is further outside the solver refuses.
  States cut(States states, std::size_t i) const
  {
    if (i > 0 && within(states))
      for (std::size_t j = 0; j < states.size(); ++j)
      {
        states[j].v = std::clamp(states[j].v, -limits_.velocity[j], limits_.velocity[j]);
        states[j].a = std::clamp(states[j].a, -limits_.acceleration[j], limits_.acceleration[j]);
      }
    return states;
  }

  double least(const Steps& steps, std::size_t i) const
  {
    return given_[i] * (std::pow(STEP, steps[i - 1]) + std::pow(STEP, steps[i])) / 2;
  }

  // The time of the segment that ends in waypoint i.
  const motion::Result<double>& ask(const Steps& steps, std::size_t i)
  {
    const auto key = std::make_tuple(i, steps[i - 1], steps[i]);
    const auto known = answers_.find(key);
    if (known != answers_.end())
      return known->second;
    const States target = cut(at(i, steps[i]), i);
    motion::Error error = i < last_ ? goes_on(target) : motion::Error::none;
    motion::Result<double> time = error;
    if (error == motion::Error::none)
      time = solver_(cut(at(i - 1, steps[i - 1]), i - 1), target, least(steps, i));
    if (!time.ok())
    {
      ++refused_;
      error_ = time.error();
    }
    return answers_.emplace(key, time).first->second;
  }

  // The next segment starts in this state. The library accepts targets from which no motion goes on within the limits.
  motion::Error goes_on(const States& states) const
  {
    for (std::size_t j = 0; j < states.size(); ++j)
    {
      const motion::Limits limits{ limits_.velocity[j], limits_.acceleration[j], limits_.jerk[j] };
      const std::uint32_t rule = motion::check({ MOTION_POSITION, states[j], { states[j].p, 0, 0 }, limits }).rule;
      if (rule != 0)
        return rule == motion::unanswered ? motion::Error::float_settings : motion::Error::invalid_input;
    }
    return motion::Error::none;
  }

  Cost cost(const Steps& steps, std::size_t first, std::size_t last)
  {
    Cost sum;
    for (std::size_t i = first; i <= last; ++i)
    {
      const motion::Result<double>& time = ask(steps, i);
      if (time.ok())
        sum.time += time.value();
      else
        ++sum.refused;
    }
    return sum;
  }

  bool detour(const Steps& steps, std::size_t i)
  {
    const motion::Result<double>& time = ask(steps, i);
    return !time.ok() || time.value() > STEP * least(steps, i);
  }

  // Makes a waypoint one step slower. A joint that brakes as hard as it can gets slower only with the waypoints around it, so none of
  // them is more than one step faster than the next.
  void raise(Steps& steps, std::size_t i) const
  {
    ++steps[i];
    for (std::size_t k = i + 1; k < last_ && steps[k] < steps[k - 1] - 1; ++k)
      steps[k] = steps[k - 1] - 1;
    for (std::size_t k = i - 1; k > 0 && steps[k] < steps[k + 1] - 1; --k)
      steps[k] = steps[k + 1] - 1;
  }

  // If segment i has no motion or a long one, passes its waypoints slower step by step, and those of the segments to which that does the
  // same, and keeps the best of what comes up on the way, if it is better than waiting.
  bool improve(Steps& steps, std::size_t i)
  {
    if (!detour(steps, i))
      return false;
    Steps best = steps, trial = steps;
    std::size_t first = i, last = i;  // the segments that differ from `steps`
    std::size_t next = i;             // the one to help
    while (error_ != motion::Error::float_settings)
    {
      const std::size_t slower = next < last_ && trial[next] < MOST_STEPS ? next : next - 1;
      if (slower == 0 || trial[slower] == MOST_STEPS)
        break;
      raise(trial, slower);
      for (std::size_t k = 1; k < last_; ++k)
        if (trial[k] != steps[k])
        {
          first = std::min(first, k);
          last = std::max(last, k + 1);
        }
      const Cost so_far = cost(best, first, last);
      double at_least = 0;
      for (std::size_t k = first; k <= last; ++k)
        at_least += least(trial, k);
      if (so_far.refused == 0 && at_least >= so_far.time)
        break;
      if (cost(trial, first, last) < so_far)
        best = trial;
      next = first;
      while (next <= last && !detour(trial, next))
        ++next;
      if (next > last)
        break;
    }
    const bool better = best != steps;
    steps = best;
    return better;
  }

  const std::vector<States>& waypoints_;
  const std::vector<double>& given_;
  const Limits& limits_;
  const Solver& solver_;
  const std::size_t last_;
  std::map<std::tuple<std::size_t, int, int>, motion::Result<double>> answers_;
  std::size_t refused_ = 0;
  motion::Error error_ = motion::Error::none;
};
}  // namespace

Slowing slow_down(const std::vector<States>& waypoints, const std::vector<double>& given, const Limits& limits, const Solver& solver)
{
  return Search(waypoints, given, limits, solver).run();
}
}  // namespace motion_moveit_adapter
