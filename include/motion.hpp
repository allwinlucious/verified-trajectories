// The motion library for C++17: a thin layer over motion.h, motion_controller.h, motion_joints_controller.h and
// motion_queries.h, which say what each call means. It decides nothing about a motion: the C functions do. No proof covers this header (docs/trust.md).
//
//     #include <motion.hpp>
//     const motion::Input input{MOTION_POSITION, {0, 0, 0}, {1, 0, 0}, {1, 3, 20}, 0};  // control, current, target, limits, tolerance
//     const motion::Trajectory move = motion::plan(input).value();
//     const motion::State state = move.sample(0.5).value();                          // p, v, a
//
// - motion::x calls motion_x. The plain structs are those of C, so write {} for zeros: "motion::Input input{};".
// - What the library refuses comes back as a Result, and nothing is thrown. Ask it for ok(), or call value(), which throws motion::Exception if there
//   is no value. The compiler warns about a Result that is not used.
// - What holds a list of joints has a std::vector, so making one can throw std::bad_alloc, or std::length_error for a number of joints beyond
//   any memory. JointsController::update makes none.
// - Several joints: the numbers of all joints are read from any container with size() and [], such as std::vector, std::array
//   or an Eigen vector. Containers of another size than the others are refused, as Error::invalid_input.
// - The rules for threads are those of the C headers: calls on one controller do not overlap.
#ifndef MOTION_HPP
#define MOTION_HPP

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <optional>
#include <stdexcept>
#include <string>
#include <type_traits>
#include <utility>
#include <vector>

#include "motion.h"
#include "motion_controller.h"
#include "motion_joints_controller.h"
#include "motion_queries.h"

namespace motion {

using State = motion_state;        // p, v, a
using Limits = motion_limits;      // v_max, a_max, j_max, and v_min, a_min: 0 for the same in both directions
using Input = motion_input;        // control, current, target, limits, tolerance
using Output = motion_output;      // state, time, finished, new_calculation, jerk
using Timing = motion_timing;      // min_duration, whole_cycles
using Joint = motion_joint;        // mode, control, current, target, limits, tolerance
using Reason = motion_reason;      // rule (0: accepted), joint, value, text
using Range = motion_range;        // least, least_at, greatest, greatest_at
using Instant = motion_instant;    // found (0: never), time
using Span = motion_span;          // first, last, first_joint, last_joint
using Phase = motion_phase;        // start, length, jerk, p, v, a
using Phases = motion_phase_list;  // count, phases[]

// ---- Errors ----

// The numbers are those of C. A code that a later library adds passes through.
enum class Error : std::uint32_t {
    none = MOTION_OK,
    invalid_input = MOTION_INVALID_INPUT,
    trajectory_duration = MOTION_TRAJECTORY_DURATION,
    no_line = MOTION_NO_LINE,
    speed_limit = MOTION_SPEED_LIMIT,
    no_motion = MOTION_NO_MOTION,  // this one and the next two: only with a limit that is INFINITY or 0
    unbounded = MOTION_UNBOUNDED,
    limit_range = MOTION_LIMIT_RANGE,
    float_settings = MOTION_FLOAT_SETTINGS,  // from every call, whatever its arguments: see motion.h
};

inline const char *text(Error error) noexcept {
    switch (error) {
        case Error::none: return "no error";
        case Error::invalid_input: return "a value, or the number of joints or values, is outside what is accepted, or no state was commanded yet";
        case Error::trajectory_duration: return "no motion of at most 7000 s was found";
        case Error::no_line: return "the joints have no motion on one line within their limits";
        case Error::speed_limit: return "after its own end a joint would pass v_max before the last joint ends";
        case Error::no_motion: return "a limit is zero, and no motion of any duration keeps to the limits";
        case Error::unbounded:
            return "neither the acceleration nor the jerk is limited, and no speed limit applies, so there is no shortest motion";
        case Error::limit_range:
            return "no motion was found that needs only numbers below 1e9 where there is no limit, or a zero limit keeps a speed or an "
                   "acceleration that is not from 1e-6 to below 1e9";
        case Error::float_settings:
            return "this thread does not round to nearest, or flushes subnormal numbers to zero";
    }
    return "an error that this header does not know";
}

struct Exception : std::runtime_error {
    Error error;
    std::uint32_t joint;  // the place of a joint that caused it, from 0 on, or MOTION_NO_JOINT

    Exception(Error e, std::uint32_t j)
        : std::runtime_error(std::string("motion: ") + (j == MOTION_NO_JOINT ? "" : "joint " + std::to_string(j) + ": ") + text(e)),
          error(e), joint(j) {}
};

// A value, or the error in its place.
template <class T>
class [[nodiscard]] Result {
public:
    Result(const T &value) : value_(value) {}
    Result(Error error, std::uint32_t joint = MOTION_NO_JOINT) : error_(error), joint_(joint) {}

    bool ok() const noexcept { return value_.has_value(); }
    Error error() const noexcept { return error_; }
    std::uint32_t joint() const noexcept { return joint_; }  // as in Exception

    const T &value() const & {
        if (!ok()) throw Exception(error_, joint_);
        return *value_;
    }
    T value() && { return std::as_const(*this).value(); }  // a copy, so that "const auto &x = f().value();" is safe

private:
    std::optional<T> value_;
    Error error_ = Error::none;
    std::uint32_t joint_ = MOTION_NO_JOINT;
};

struct Done {};
using Status = Result<Done>;  // of a call that has no value to give

// Reason::rule if the library did not look at the input, because of the thread's floating-point settings. No MOTION_RULE_... has this number.
inline constexpr std::uint32_t unanswered = UINT32_MAX;

namespace detail {

// Calls a C function whose last pointer is its output. `out` is what the output holds before.
template <class Out, class Function, class... In>
Result<Out> call(Out out, Function function, const In &...in) {
    const std::uint32_t code = function(in..., &out);
    if (code != MOTION_OK) return Error(code);
    return out;
}

inline Status status(std::uint32_t code, std::uint32_t joint = MOTION_NO_JOINT) {
    if (code != MOTION_OK) return {Error(code), joint};
    return Done{};
}

template <class... C>
bool all_have(std::size_t size, const C &...containers) {
    return ((static_cast<std::size_t>(containers.size()) == size) && ...);
}

// The value at i. Some containers, such as an Eigen vector, count with a signed type.
template <class C>
decltype(auto) at(C &&container, std::size_t i) {
    return container[static_cast<decltype(container.size())>(i)];
}

// The number of joints that the containers are for, or 0, which C refuses, if their sizes differ.
template <class First, class... Others>
std::size_t joint_count(const First &first, const Others &...others) {
    const std::size_t size = static_cast<std::size_t>(first.size());
    return all_have(size, others...) ? size : 0;
}

// The reason that a C function fills in, or `unanswered` with the error in words if it does not answer.
template <class Function, class... In>
Reason reason(Function function, const In &...in) noexcept {
    Reason out{};
    const std::uint32_t code = function(in..., &out);
    if (code != MOTION_OK) {
        out = {};
        out.rule = unanswered;
        const char *words = text(Error(code));
        for (std::size_t i = 0; i + 1 < sizeof out.text && words[i] != 0; i++) out.text[i] = words[i];
    }
    return out;
}

// Writes the states of the joints from `first` up to `end` to three containers; `state(i)` is that of joint i.
template <class Get, class P, class V, class A>
void write(std::size_t first, std::size_t end, Get state, P &p, V &v, A &a) {
    static_assert(std::is_same_v<decltype(at(p, 0)), double &> && std::is_same_v<decltype(at(v, 0)), double &> &&
                  std::is_same_v<decltype(at(a, 0)), double &>, "states are written to containers of double");
    for (std::size_t i = first; i < end; i++) {
        const State one = state(i);
        at(p, i) = one.p;
        at(v, i) = one.v;
        at(a, i) = one.a;
    }
}

// Changed floating-point settings are the error of no joint.
inline Status joint_status(std::uint32_t code, std::size_t joint) {
    return status(code, Error(code) != Error::float_settings && joint < MOTION_NO_JOINT ? static_cast<std::uint32_t>(joint) : MOTION_NO_JOINT);
}

// The states of `count` joints from `first` on.
inline Status read(const std::vector<motion_trajectory> &joints, std::size_t first, std::size_t count, double t, State *out) {
    for (std::size_t i = 0; i < count; i++) {
        const std::uint32_t code = motion_sample(&joints[first + i], t, &out[i]);
        if (code != MOTION_OK) return joint_status(code, first + i);
    }
    return Done{};
}
inline Status read(const std::vector<motion_move> &joints, std::size_t first, std::size_t count, double t, State *out) {
    const std::uint32_t code = motion_moves_sample(&joints[first], count, t, out, count);
    if (code == MOTION_OK) return Done{};
    std::size_t i = 0;  // the call does not say which joint: it is the first one with an error
    while (i + 1 < count && motion_move_sample(&joints[first + i], t, &out[i]) == MOTION_OK) i++;
    return joint_status(code, first + i);
}

// All joints of a plan at one time. Every joint is asked before anything is written. Changed floating-point settings are an error also
// if there is no joint. No memory is taken from the heap: from 65 joints on each state is computed twice instead.
template <class Joints, class P, class V, class A>
Status sample(const Joints &joints, double t, P &p, V &v, A &a) {
    if (joints.empty() && Error(motion_sample(nullptr, t, nullptr)) == Error::float_settings) return Error::float_settings;
    State states[64];
    const std::size_t size = joints.size(), most = 64;
    for (std::size_t first = 0; first < size; first += most) {
        const Status done = read(joints, first, std::min(most, size - first), t, states);
        if (!done.ok()) return done;
    }
    if (!all_have(size, p, v, a)) return Error::invalid_input;
    for (std::size_t first = 0; first < size; first += most) {
        const std::size_t count = std::min(most, size - first);
        if (size > most) read(joints, first, count, t, states).value();
        write(first, first + count, [&](std::size_t i) { return states[i - first]; }, p, v, a);
    }
    return Done{};
}

}  // namespace detail

// ---- One joint ----

struct Trajectory : motion_trajectory {
    Result<State> sample(double t) const { return detail::call(State{}, motion_sample, this, t); }
    Result<double> duration() const { return detail::call(0.0, motion_duration, this); }
    Result<double> recovery() const { return detail::call(0.0, motion_recovery, this); }  // 0: it began within the limits
    Result<double> jerk(double t) const { return detail::call(0.0, motion_jerk, this, t); }

    // Questions about the motion from its start to its end: motion_queries.h.
    Result<Range> extrema() const { return detail::call(Range{}, motion_extrema, this); }
    Result<Instant> first_time_at(double position, double after = 0) const {
        return detail::call(Instant{}, motion_first_time_at, this, position, after);
    }
    Result<Instant> first_time_at_speed(double speed, double after = 0) const {
        return detail::call(Instant{}, motion_first_time_at_speed, this, speed, after);
    }
    Result<Phases> phases() const { return detail::call(Phases{}, motion_phases, this); }
};

inline Result<Trajectory> plan(const Input &input) { return detail::call(Trajectory{}, motion_plan, &input); }

inline Result<Trajectory> stop(const State &state, const Limits &limits) {
    return detail::call(Trajectory{}, motion_stop, &state, &limits);
}

// Why plan() refuses an input as invalid: the first rule that it breaks, in numbers and words.
inline Reason check(const Input &input) noexcept {
    return detail::reason(motion_check, &input);
}

// motion_replan with the memory it needs, for a loop that plans in every cycle. A cycle time that is out of range is refused
// by the first update.
class Replanner {
public:
    explicit Replanner(double cycle) noexcept : cycle_(cycle) {}

    // The state to command now. Pass it back as input.current in the next cycle.
    Result<State> update(const Input &input) {
        const std::uint32_t code = motion_replan(&held_, count_, cycle_, &input);
        if (code == MOTION_OK) count_ = 1;
        else if (code == MOTION_KEPT) count_++;
        else return Error(code);
        return trajectory().sample(time());
    }

    Trajectory trajectory() const noexcept { return {held_.trajectory}; }           // the motion that is followed
    double time() const noexcept { return static_cast<double>(count_) * cycle_; }  // of the last state on it

private:
    motion_held held_{};
    std::uint64_t count_ = 0;
    double cycle_;
};

// The control loop for one joint, with a protective stop.
class Controller {
public:
    static Result<Controller> create(double cycle) {
        Controller controller;
        const std::uint32_t code = motion_controller_init(&controller.raw_, cycle);
        if (code != MOTION_OK) return Error(code);
        return controller;
    }

    Result<Output> update(const Input &input) { return detail::call(Output{}, motion_controller_update, &raw_, &input); }
    Result<Output> update(const Input &input, const Timing &timing) {  // ends when the timing allows
        return detail::call(Output{}, motion_controller_update_timed, &raw_, &input, &timing);
    }
    Status set_cycle(double cycle) { return detail::status(motion_controller_set_cycle(&raw_, cycle)); }  // goes on along the same motion; refused after 2^56 s
    Status stop(const Limits &limits) { return detail::status(motion_controller_stop(&raw_, &limits)); }  // not ok(): NO STOP
    Status release() { return detail::status(motion_controller_release(&raw_)); }

private:
    Controller() = default;
    motion_controller raw_{};
};

// ---- Several joints, each at rest at both ends ----

struct Axes {
    std::vector<motion_axis> axes;  // empty, which is refused, if the containers differ in size
    std::uint32_t line;

    template <class Start, class Target, class V, class A, class J>
    Axes(const Start &start, const Target &target, const V &v_max, const A &a_max, const J &j_max, bool on_line = false)
        : axes(detail::joint_count(start, target, v_max, a_max, j_max)), line(on_line) {
        for (std::size_t i = 0; i < axes.size(); i++) {
            axes[i] = {detail::at(start, i), detail::at(target, i), {detail::at(v_max, i), detail::at(a_max, i), detail::at(j_max, i)}};
        }
    }
};

struct Trajectories {
    std::vector<motion_trajectory> axes;

    std::size_t size() const { return axes.size(); }
    Trajectory operator[](std::size_t i) const { return {axes[i]}; }  // i < size()
    template <class P, class V, class A>
    Status sample(double t, P &&p, V &&v, A &&a) const { return detail::sample(axes, t, p, v, a); }
};

inline Result<Trajectories> plan_axes(const Axes &input) {
    Trajectories out{std::vector<motion_trajectory>(input.axes.size())};
    const std::uint32_t code = motion_plan_axes(input.axes.data(), input.axes.size(), input.line, out.axes.data(), out.axes.size());
    if (code != MOTION_OK) return Error(code);
    return out;
}

// In seconds, one for each joint.
inline Result<std::vector<double>> shortest_times(const Axes &input) {
    std::vector<double> times(input.axes.size());
    const std::uint32_t code = motion_shortest_times(input.axes.data(), input.axes.size(), times.data(), times.size());
    if (code != MOTION_OK) return Error(code);
    return times;
}

inline Reason check_axes(const Axes &input) noexcept {
    return detail::reason(motion_check_axes, input.axes.data(), input.axes.size(), input.line);
}

// ---- Several joints, from any state to any other, each with a mode ----

// The answer of a JointsController, in the memory of that controller: it is there until the next update that succeeds, and while the
// controller is. Copy what has to stay.
struct JointsOutput {
    const Output *joints;
    std::size_t count;
    std::uint32_t finished, new_calculation;  // as in motion_joints_flags

    std::size_t size() const { return count; }
    const Output &operator[](std::size_t i) const { return joints[i]; }  // i < count

    // Copies the states to command. Not ok() if a container has not one place for each joint; nothing is written then.
    template <class P, class V, class A>
    Status states(P &&p, V &&v, A &&a) const {
        if (!detail::all_have(count, p, v, a)) return Error::invalid_input;
        detail::write(0, count, [this](std::size_t i) { return joints[i].state; }, p, v, a);
        return Done{};
    }
};

// What each joint is asked for, and the settings min_duration and cycle. At first every joint has position control, the mode
// MOTION_TIME, and zeros: set the limits.
struct Joints : motion_joints_settings {
    explicit Joints(std::size_t size) : motion_joints_settings{}, joints_(size) {}

    std::size_t size() const { return joints_.size(); }
    const Joint *data() const { return joints_.data(); }
    // i < size(). A loop to a number of its own needs one of at most size().
    Joint &operator[](std::size_t i) { return joints_[i]; }
    const Joint &operator[](std::size_t i) const { return joints_[i]; }

    // Each takes one value for each joint. A container of another size leaves no joints, for good: every plan and update then
    // refuses, until there is a new Joints.
    // On a temporary they return a copy, so that "const auto &j = Joints(3).limits(...);" is safe.
    template <class P, class V, class A>
    Joints &current(const P &p, const V &v, const A &a) & { return set(p, v, a, &Joint::current); }
    template <class P, class V, class A>
    Joints current(const P &p, const V &v, const A &a) && { return set(p, v, a, &Joint::current); }
    template <class P, class V, class A>
    Joints &target(const P &p, const V &v, const A &a) & { return set(p, v, a, &Joint::target); }
    template <class P, class V, class A>
    Joints target(const P &p, const V &v, const A &a) && { return set(p, v, a, &Joint::target); }
    template <class V, class A, class J>
    Joints &limits(const V &v_max, const A &a_max, const J &j_max) & { return bound(v_max, a_max, j_max); }
    template <class V, class A, class J>
    Joints limits(const V &v_max, const A &a_max, const J &j_max) && { return bound(v_max, a_max, j_max); }
    // The same with the limits in the negative direction, 0 for the same as in the other one.
    template <class V, class A, class J, class W, class B>
    Joints &limits(const V &v_max, const A &a_max, const J &j_max, const W &v_min, const B &a_min) & {
        return bound(v_max, a_max, j_max).lower(v_min, a_min);
    }
    template <class V, class A, class J, class W, class B>
    Joints limits(const V &v_max, const A &a_max, const J &j_max, const W &v_min, const B &a_min) && {
        return bound(v_max, a_max, j_max).lower(v_min, a_min);
    }

    // The commanded states, passed back as they are for the next cycle. Only for a Joints that stays, not for a temporary.
    Joints &current(const JointsOutput &output) & {
        if (output.size() != size()) joints_.clear();
        for (std::size_t i = 0; i < size(); i++) joints_[i].current = output[i].state;
        return *this;
    }

private:
    template <class X, class Y, class Z, class Field>
    Joints &set(const X &x, const Y &y, const Z &z, Field field) {
        if (!detail::all_have(size(), x, y, z)) joints_.clear();
        for (std::size_t i = 0; i < size(); i++) joints_[i].*field = {detail::at(x, i), detail::at(y, i), detail::at(z, i)};
        return *this;
    }

    template <class V, class A, class J>
    Joints &bound(const V &v_max, const A &a_max, const J &j_max) {
        if (!detail::all_have(size(), v_max, a_max, j_max)) joints_.clear();
        for (std::size_t i = 0; i < size(); i++) joints_[i].limits = {detail::at(v_max, i), detail::at(a_max, i), detail::at(j_max, i), 0, 0};
        return *this;
    }
    template <class W, class B>
    Joints &lower(const W &v_min, const B &a_min) {
        if (!detail::all_have(size(), v_min, a_min)) joints_.clear();
        for (std::size_t i = 0; i < size(); i++) {
            joints_[i].limits.v_min = detail::at(v_min, i);
            joints_[i].limits.a_min = detail::at(a_min, i);
        }
        return *this;
    }

    std::vector<Joint> joints_;
};

struct Move : motion_move {
    Result<State> sample(double t) const { return detail::call(State{}, motion_move_sample, this, t); }
    Result<double> duration() const { return detail::call(0.0, motion_move_duration, this); }
    Result<double> recovery() const { return detail::call(0.0, motion_move_recovery, this); }  // 0: it began within the limits
    Result<double> jerk(double t) const { return detail::call(0.0, motion_move_jerk, this, t); }

    // Questions about the motion from its start to its end: motion_queries.h.
    Result<Range> extrema() const { return detail::call(Range{}, motion_move_extrema, this); }
    Result<Instant> first_time_at(double position, double after = 0) const {
        return detail::call(Instant{}, motion_move_first_time_at, this, position, after);
    }
    Result<Instant> first_time_at_speed(double speed, double after = 0) const {
        return detail::call(Instant{}, motion_move_first_time_at_speed, this, speed, after);
    }
    Result<Phases> phases() const { return detail::call(Phases{}, motion_move_phases, this); }
};

struct Moves {
    std::uint64_t cycles = 0;  // in which the group arrives, see motion_plan_joints
    std::vector<motion_move> joints;

    std::size_t size() const { return joints.size(); }
    Move operator[](std::size_t i) const { return {joints[i]}; }  // i < size()
    template <class P, class V, class A>
    Status sample(double t, P &&p, V &&v, A &&a) const { return detail::sample(joints, t, p, v, a); }
    // `last` is the duration of the whole plan; `first` is less where joints arrive separately.
    Result<Span> duration() const { return detail::call(Span{}, motion_moves_duration, joints.data(), joints.size()); }
};

inline Result<Moves> plan_joints(const Joints &input) {
    Moves moves{0, std::vector<motion_move>(input.size())};
    std::uint32_t joint = MOTION_NO_JOINT;
    const std::uint32_t code =
        motion_plan_joints(input.data(), input.size(), &input, moves.joints.data(), moves.joints.size(), &moves.cycles, &joint);
    if (code != MOTION_OK) return {Error(code), joint};
    return moves;
}

struct JointsLimits {
    std::vector<Limits> limits;  // empty, which is refused, if the containers differ in size

    template <class V, class A, class J>
    JointsLimits(const V &v_max, const A &a_max, const J &j_max) : limits(detail::joint_count(v_max, a_max, j_max)) {
        for (std::size_t i = 0; i < limits.size(); i++) limits[i] = {detail::at(v_max, i), detail::at(a_max, i), detail::at(j_max, i), 0, 0};
    }
    template <class V, class A, class J, class W, class B>
    JointsLimits(const V &v_max, const A &a_max, const J &j_max, const W &v_min, const B &a_min)
        : limits(detail::joint_count(v_max, a_max, j_max, v_min, a_min)) {
        for (std::size_t i = 0; i < limits.size(); i++)
            limits[i] = {detail::at(v_max, i), detail::at(a_max, i), detail::at(j_max, i), detail::at(v_min, i), detail::at(a_min, i)};
    }
};

// The control loop for several joints, with a protective stop of all of them. `create` takes the memory of `size` joints, 1,120
// bytes each, and the class takes no more after it. In the library an update that plans asks for some. One with more joints is refused.
class JointsController {
public:
    static Result<JointsController> create(double cycle, std::size_t size) {
        JointsController controller(size);
        const std::uint32_t code = motion_joints_controller_init(&controller.head_, controller.places_.data(), size, cycle);
        if (code != MOTION_OK) return Error(code);
        return controller;
    }

    Result<JointsOutput> update(const Joints &input) & {
        // A stop does not read the input. More joints than places are refused by the call.
        const std::size_t count = std::min(stopping_ ? static_cast<std::size_t>(head_.size) : input.size(), out_.size());
        motion_joints_flags flags{};
        std::uint32_t joint = MOTION_NO_JOINT;
        const std::uint32_t code = motion_joints_controller_update(&head_, places_.data(), places_.size(), input.data(), input.size(),
                                                                   &input, out_.data(), count, &flags, &joint);
        if (code != MOTION_OK) return {Error(code), joint};
        return JointsOutput{out_.data(), count, flags.finished, flags.new_calculation};
    }

    // Goes on along the same motions; refused if one has gone on for 2^56 s. If the input's `cycle` asks for whole cycles, set it as well.
    Status set_cycle(double cycle) {
        return detail::status(motion_joints_controller_set_cycle(&head_, places_.data(), places_.size(), cycle));
    }

    Status stop(const JointsLimits &limits) {  // not ok(): NO JOINT STOPS
        std::uint32_t joint = MOTION_NO_JOINT;
        const std::uint32_t code = motion_joints_controller_stop(&head_, places_.data(), places_.size(), limits.limits.data(),
                                                                 limits.limits.size(), &joint);
        if (code == MOTION_OK) stopping_ = true;
        return detail::status(code, joint);
    }

    Status release() {
        const std::uint32_t code = motion_joints_controller_release(&head_);
        if (code == MOTION_OK) stopping_ = false;
        return detail::status(code);
    }

private:
    explicit JointsController(std::size_t size) : places_(size), out_(size) {}

    motion_joints_head head_{};
    std::vector<motion_joint_place> places_;
    std::vector<Output> out_;
    bool stopping_ = false;
};

}  // namespace motion

#endif  // MOTION_HPP
