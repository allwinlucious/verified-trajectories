// The motion library for C++17: a thin layer over motion.h, motion_controller.h, motion_joints_controller.h and
// motion_queries.h, which say what each call means. It decides nothing about a motion: the C functions do. No proof covers this header (docs/trust.md).
//
//     #include <motion.hpp>
//     const motion::Input input{MOTION_POSITION, {0, 0, 0}, {1, 0, 0}, {1, 3, 20}};  // control, current, target, limits
//     const motion::Trajectory move = motion::plan(input).value();
//     const motion::State state = move.sample(0.5).value();                          // p, v, a
//
// - motion::x calls motion_x. The plain structs are those of C, so write {} for zeros: "motion::Input input{};".
// - What can fail returns a Result and throws nothing. Ask it for ok(), or call value(), which throws motion::Exception if there
//   is no value. The compiler warns about a Result that is not used.
// - Several joints: the numbers of all joints are read from any container with size() and [], such as std::vector, std::array
//   or an Eigen vector. Containers of another size than the others are refused, as Error::invalid_input.
// - The rules for threads are those of the C headers: calls on one controller do not overlap.
#ifndef MOTION_HPP
#define MOTION_HPP

#include <cstddef>
#include <cstdint>
#include <optional>
#include <stdexcept>
#include <string>
#include <type_traits>
#include <utility>

#include "motion.h"
#include "motion_controller.h"
#include "motion_joints_controller.h"
#include "motion_queries.h"

namespace motion {

using State = motion_state;        // p, v, a
using Limits = motion_limits;      // v_max, a_max, j_max
using Input = motion_input;        // control, current, target, limits
using Output = motion_output;      // state, time, finished, new_calculation, jerk
using Timing = motion_timing;      // min_duration, whole_cycles
using Joint = motion_joint;        // mode, control, current, target, limits
using Reason = motion_reason;      // rule (0: accepted), joint, value, text
using Times = motion_times;        // seconds[]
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
        case Error::trajectory_duration: return "the fastest motion takes more than 7000 s";
        case Error::no_line: return "the joints have no motion on one line within their limits";
        case Error::speed_limit: return "after its own end a joint would pass v_max before the last joint ends";
        case Error::no_motion: return "a limit is zero, and no motion of any duration keeps to the limits";
        case Error::unbounded:
            return "neither the acceleration nor the jerk is limited, and no speed limit applies, so there is no shortest motion";
        case Error::limit_range:
            return "the fastest motion might need 1e9 or more where there is no limit, or a zero limit keeps a speed or an "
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

// The number of joints that the containers are for, or 0, which C refuses: their sizes differ, or are more than there are places.
template <class First, class... Others>
std::uint32_t joint_count(const First &first, const Others &...others) {
    const std::size_t size = static_cast<std::size_t>(first.size());
    return size <= MOTION_MAX_AXES && all_have(size, others...) ? static_cast<std::uint32_t>(size) : 0;
}

// The reason that a C function fills in, or `unanswered` with the error in words if it does not answer.
template <class Function, class In>
Reason reason(Function function, const In &input) noexcept {
    Reason out{};
    const std::uint32_t code = function(&input, &out);
    if (code != MOTION_OK) {
        out = {};
        out.rule = unanswered;
        const char *words = text(Error(code));
        for (std::size_t i = 0; i + 1 < sizeof out.text && words[i] != 0; i++) out.text[i] = words[i];
    }
    return out;
}

// The states of `count` joints, from three containers of their size.
template <class P, class V, class A>
bool write(const State *states, std::uint32_t count, P &p, V &v, A &a) {
    static_assert(std::is_same_v<decltype(p[0]), double &> && std::is_same_v<decltype(v[0]), double &> &&
                  std::is_same_v<decltype(a[0]), double &>, "states are written to containers of double");
    if (!all_have(count, p, v, a)) return false;
    for (std::uint32_t i = 0; i < count; i++) {
        p[i] = states[i].p;
        v[i] = states[i].v;
        a[i] = states[i].a;
    }
    return true;
}

// All joints of a plan at one time. Changed floating-point settings are the error of no joint, also if there is none.
template <class Plan, class P, class V, class A>
Status sample(const Plan &plan, double t, P &p, V &v, A &a) {
    State states[MOTION_MAX_AXES];
    if (plan.count == 0 && Error(motion_sample(nullptr, t, nullptr)) == Error::float_settings) return Error::float_settings;
    for (std::uint32_t i = 0; i < plan.count; i++) {
        const Result<State> state = plan[i].sample(t);
        if (!state.ok()) return {state.error(), state.error() == Error::float_settings ? MOTION_NO_JOINT : i};
        states[i] = state.value();
    }
    if (!write(states, plan.count, p, v, a)) return Error::invalid_input;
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
    return detail::reason(motion_check, input);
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

struct Axes : motion_axes {
    template <class Start, class Target, class V, class A, class J>
    Axes(const Start &start, const Target &target, const V &v_max, const A &a_max, const J &j_max, bool on_line = false)
        : motion_axes{} {
        line = on_line;
        count = detail::joint_count(start, target, v_max, a_max, j_max);
        for (std::uint32_t i = 0; i < count; i++) axes[i] = {start[i], target[i], {v_max[i], a_max[i], j_max[i]}};
    }
};

struct Trajectories : motion_trajectories {
    std::uint32_t count = 0;

    Trajectory operator[](std::size_t i) const { return {axes[i]}; }  // i < count
    template <class P, class V, class A>
    Status sample(double t, P &&p, V &&v, A &&a) const { return detail::sample(*this, t, p, v, a); }
};

inline Result<Trajectories> plan_axes(const motion_axes &input) {
    return detail::call(Trajectories{{}, input.count}, motion_plan_axes, &input);
}

inline Result<Times> shortest_times(const motion_axes &input) { return detail::call(Times{}, motion_shortest_times, &input); }

inline Reason check_axes(const motion_axes &input) noexcept {
    return detail::reason(motion_check_axes, input);
}

// ---- Several joints, from any state to any other, each with a mode ----

struct JointsOutput : motion_joints_output {  // joints[], finished, new_calculation
    std::uint32_t count = 0;

    // Copies the states to command. Not ok() if a container has not one place for each joint; nothing is written then.
    template <class P, class V, class A>
    Status states(P &&p, V &&v, A &&a) const {
        State all[MOTION_MAX_AXES];
        for (std::uint32_t i = 0; i < count; i++) all[i] = joints[i].state;
        if (!detail::write(all, count, p, v, a)) return Error::invalid_input;
        return Done{};
    }
};

// What each joint is asked for, and the settings min_duration and cycle. At first every joint has position control, the mode
// MOTION_TIME, and zeros: set the limits. For more than 32 joints `count` is 0, which is refused.
struct Joints : motion_joints {
    explicit Joints(std::size_t size) : motion_joints{} { count = size <= MOTION_MAX_AXES ? static_cast<std::uint32_t>(size) : 0; }

    // i < count. A loop to a number of its own needs one of at most 32.
    Joint &operator[](std::size_t i) { return joints[i]; }
    const Joint &operator[](std::size_t i) const { return joints[i]; }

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
    Joints &limits(const V &v_max, const A &a_max, const J &j_max) & { return set(v_max, a_max, j_max, &Joint::limits); }
    template <class V, class A, class J>
    Joints limits(const V &v_max, const A &a_max, const J &j_max) && { return set(v_max, a_max, j_max, &Joint::limits); }

    // The commanded states, passed back as they are for the next cycle. Only for a Joints that stays, not for a temporary.
    Joints &current(const JointsOutput &output) & {
        if (output.count != count) count = 0;
        for (std::uint32_t i = 0; i < count; i++) joints[i].current = output.joints[i].state;
        return *this;
    }

private:
    template <class X, class Y, class Z, class Field>
    Joints &set(const X &x, const Y &y, const Z &z, Field field) {
        if (detail::joint_count(x, y, z) != count) count = 0;
        for (std::uint32_t i = 0; i < count; i++) joints[i].*field = {x[i], y[i], z[i]};
        return *this;
    }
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

struct Moves : motion_moves {  // cycles, joints[]
    std::uint32_t count = 0;

    Move operator[](std::size_t i) const { return {joints[i]}; }  // i < count
    template <class P, class V, class A>
    Status sample(double t, P &&p, V &&v, A &&a) const { return detail::sample(*this, t, p, v, a); }
    // `last` is the duration of the whole plan; `first` is less where joints arrive separately.
    Result<Span> duration() const { return detail::call(Span{}, motion_moves_duration, this, count); }
};

inline Result<Moves> plan_joints(const motion_joints &input) {
    Moves moves{{}, input.count};
    std::uint32_t joint = MOTION_NO_JOINT;
    const std::uint32_t code = motion_plan_joints(&input, &moves, &joint);
    if (code != MOTION_OK) return {Error(code), joint};
    return moves;
}

struct JointsLimits : motion_joints_limits {
    template <class V, class A, class J>
    JointsLimits(const V &v_max, const A &a_max, const J &j_max) : motion_joints_limits{} {
        count = detail::joint_count(v_max, a_max, j_max);
        for (std::uint32_t i = 0; i < count; i++) limits[i] = {v_max[i], a_max[i], j_max[i]};
    }
};

// The control loop for several joints, with a protective stop of all of them. About 15.9 kB, without the heap.
class JointsController {
public:
    static Result<JointsController> create(double cycle) {
        JointsController controller;
        const std::uint32_t code = motion_joints_controller_init(&controller.raw_, cycle);
        if (code != MOTION_OK) return Error(code);
        return controller;
    }

    Result<JointsOutput> update(const motion_joints &input) {
        JointsOutput output{};
        std::uint32_t joint = MOTION_NO_JOINT;
        const std::uint32_t code = motion_joints_controller_update(&raw_, &input, &output, &joint);
        if (code != MOTION_OK) return {Error(code), joint};
        output.count = static_cast<std::uint32_t>(raw_.size);  // not input.count, which a stop does not read
        return output;
    }

    // Goes on along the same motions; refused if one has gone on for 2^56 s. If the input's `cycle` asks for whole cycles, set it as well.
    Status set_cycle(double cycle) { return detail::status(motion_joints_controller_set_cycle(&raw_, cycle)); }

    Status stop(const motion_joints_limits &limits) {  // not ok(): NO JOINT STOPS
        std::uint32_t joint = MOTION_NO_JOINT;
        const std::uint32_t code = motion_joints_controller_stop(&raw_, &limits, &joint);
        return detail::status(code, joint);
    }

    Status release() { return detail::status(motion_joints_controller_release(&raw_)); }

private:
    JointsController() = default;
    motion_joints_controller raw_{};
};

}  // namespace motion

#endif  // MOTION_HPP
