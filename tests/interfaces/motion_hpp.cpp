// include/motion.hpp against the C calls: the same bits for random inputs, refused ones too, from containers of several kinds,
// and no call of malloc or new in a control cycle. tests/interfaces/motion_hpp.sh builds it with GCC and Clang and runs it.
#include <motion.hpp>

#include <array>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <random>
#include <type_traits>
#include <vector>
#include <xmmintrin.h>

#include <Eigen/Core>

// Counts what anything in the process takes from glibc's heap; operator new calls malloc. AddressSanitizer has a malloc of its own.
#ifndef __SANITIZE_ADDRESS__
extern "C" void *__libc_malloc(std::size_t);
extern "C" void *__libc_calloc(std::size_t, std::size_t);
extern "C" void *__libc_realloc(void *, std::size_t);
static std::atomic<long> allocations{0};
extern "C" void *malloc(std::size_t n) { allocations++; return __libc_malloc(n); }
extern "C" void *calloc(std::size_t n, std::size_t m) { allocations++; return __libc_calloc(n, m); }
extern "C" void *realloc(void *p, std::size_t n) { allocations++; return __libc_realloc(p, n); }
#endif

#define CHECK(claim)                                                      \
    do {                                                                  \
        if (!(claim)) {                                                   \
            std::fprintf(stderr, "line %d: %s\n", __LINE__, #claim);      \
            std::exit(1);                                                 \
        }                                                                 \
    } while (0)

using motion::Error;

static std::mt19937_64 rng(1);
static double uniform(double from, double to) { return std::uniform_real_distribution<double>(from, to)(rng); }
static bool chance(double p) { return uniform(0, 1) < p; }

// The bytes of a C struct, also of a struct that is derived from it.
template <class C>
static bool same(const C &x, const C &y) { return std::memcmp(&x, &y, sizeof(C)) == 0; }

// The bytes of two lists of them.
template <class C>
static bool same(const C *x, const C *y, std::size_t count) { return count == 0 || std::memcmp(x, y, count * sizeof(C)) == 0; }

static bool same(const motion::Joints &x, const motion::Joints &y) {
    return x.size() == y.size() && same<motion_joints_settings>(x, y) && same(x.data(), y.data(), x.size());
}

// The Result has an error exactly if C said so, and the same one.
template <class T>
static bool refuses(const motion::Result<T> &result, std::uint32_t code, std::uint32_t joint = MOTION_NO_JOINT) {
    return result.ok() == (code == MOTION_OK) && result.error() == Error(code) && result.joint() == joint;
}

// What a Result says is what C said.
template <class C, class T>
static bool agrees(const motion::Result<T> &result, std::uint32_t code, const C &expected, std::uint32_t joint = MOTION_NO_JOINT) {
    return refuses(result, code, joint) && (!result.ok() || same<C>(result.value(), expected));
}

static motion::State state(bool rest) { return {uniform(-2, 2), rest ? 0 : uniform(-.6, .6), rest ? 0 : uniform(-.6, .6)}; }

// The limit, or INFINITY, or 0.
static double maybe(double limit) { return chance(.1) ? INFINITY : chance(.05) ? 0 : limit; }

static motion::Input any_input() {
    motion::Input input{};
    input.control = chance(.5) ? MOTION_POSITION : MOTION_VELOCITY;
    input.current = state(chance(.3));
    input.target = state(chance(.5));
    input.limits = {maybe(uniform(.5, 3)), maybe(uniform(.5, 5)), chance(.2) ? INFINITY : maybe(uniform(1, 50))};
    if (chance(.1)) input.current.v = uniform(-6, 6);  // outside the limits, most of them
    if (chance(.1)) input.current.a = uniform(-9, 9);
    if (chance(.1)) input.control = 2;
    if (chance(.1)) input.limits.a_max = -1;
    if (chance(.05)) input.current.v = NAN;
    if (chance(.05)) input.target.p = 1e6;  // too long
    return input;
}

// The questions about a motion, next to the four C calls; `raw` is the C struct of `mine`.
template <class Mine, class Raw, class Extrema, class First, class Listed>
static void questions(const Mine &mine, const Raw &raw, Extrema extrema, First at, First at_speed, Listed phases) {
    motion_range range{};
    CHECK(agrees(mine.extrema(), extrema(&raw, &range), range));
    motion_phase_list list{};
    CHECK(agrees(mine.phases(), phases(&raw, &list), list));
    const auto equal = [&raw](const motion::Result<motion::Instant> &result, First function, double x, double after) {
        motion_instant one{};
        const std::uint32_t code = function(&raw, x, after, &one);
        CHECK(std::uint32_t(result.error()) == code);
        if (code == MOTION_OK) CHECK(result.value().found == one.found && same(result.value().time, one.time));
        return code == MOTION_OK && one.found != 0;
    };
    // The start is always there, at the time 0.
    const double start = mine.sample(0).value().p;
    equal(mine.first_time_at(start), at, start, 0);
    for (const double x : {uniform(-2, 2), 0., 1e6, double(NAN)}) {
        for (const double after : {uniform(0, 1), -1.}) {
            equal(mine.first_time_at(x, after), at, x, after);
            equal(mine.first_time_at_speed(x, after), at_speed, x, after);
        }
    }
    CHECK(mine.first_time_at(1e30).value().found == 0);
}

// They are answered for a motion within its limits only.
template <class Mine>
static void no_questions(const Mine &mine) {
    CHECK(mine.extrema().error() == Error::invalid_input && mine.phases().error() == Error::invalid_input);
    CHECK(mine.first_time_at(mine.sample(0).value().p).error() == Error::invalid_input);
    CHECK(mine.first_time_at_speed(0).error() == Error::invalid_input);
}

static void one_joint() {
    int planned = 0, recovered = 0, refused = 0, too_long = 0, still = 0, unbounded = 0;
    for (int n = 0; n < 5000; n++) {
        const motion::Input input = any_input();
        motion_trajectory move{};
        const std::uint32_t code = motion_plan(&input, &move);
        const auto mine = motion::plan(input);
        CHECK(agrees(mine, code, move));

        motion_reason reason{};
        motion_check(&input, &reason);
        CHECK(same<motion_reason>(motion::check(input), reason));
        // The rules 17 to 19 say that the state is outside the limits, and the plan then recovers first.
        const bool outside = reason.rule >= MOTION_RULE_CURRENT_PAST_SPEED && reason.rule <= MOTION_RULE_NO_STOP;
        CHECK((reason.rule != 0) == (mine.error() == Error::invalid_input) || outside);

        motion_trajectory brake{};
        const std::uint32_t stopped = motion_stop(&input.current, &input.limits, &brake);
        CHECK(agrees(motion::stop(input.current, input.limits), stopped, brake));

        planned += code == MOTION_OK;
        refused += code == MOTION_INVALID_INPUT;
        too_long += code == MOTION_TRAJECTORY_DURATION;
        still += code == MOTION_NO_MOTION;
        unbounded += code == MOTION_UNBOUNDED;
        CHECK(!std::strstr(motion::text(Error(code)), "not know"));
        if (code != MOTION_OK) continue;
        double seconds = 0;
        CHECK(agrees(mine.value().duration(), motion_duration(&move, &seconds), seconds));
        double back = -1;
        CHECK(agrees(mine.value().recovery(), motion_recovery(&move, &back), back));
        CHECK(back <= seconds && (back == 0 || outside));
        recovered += back > 0;
        if (back > 0) no_questions(mine.value());
        else if (n % 10 == 0) questions(mine.value(), move, motion_extrema, motion_first_time_at, motion_first_time_at_speed, motion_phases);
        for (const double t : {0., uniform(0, 1) * seconds, seconds, seconds + 1, -1., double(NAN)}) {
            motion_state s{};
            double jerk = 0;
            CHECK(agrees(mine.value().sample(t), motion_sample(&move, t, &s), s));
            CHECK(agrees(mine.value().jerk(t), motion_jerk(&move, t, &jerk), jerk));
        }
    }
    CHECK(planned > 1000 && recovered > 100 && refused > 500 && too_long > 20 && still > 50 && unbounded > 10);
}

static void errors() {
    const motion::Input bad{MOTION_POSITION, {0, 0, 0}, {1, 0, 0}, {1, -1, 20}};
    try {
        (void)motion::plan(bad).value();
        CHECK(false);
    } catch (const motion::Exception &error) {
        CHECK(error.error == Error::invalid_input && error.joint == MOTION_NO_JOINT);
        CHECK(std::strstr(error.what(), motion::text(Error::invalid_input)));
    }
    const auto refusal = [](double p, double v_max, double a_max, double j_max) {
        return motion::plan({MOTION_POSITION, {0, 0, 0}, {p, 0, 0}, {v_max, a_max, j_max}}).error();
    };
    CHECK(refusal(1, 1, 0, 20) == Error::no_motion && refusal(1, INFINITY, INFINITY, INFINITY) == Error::unbounded);
    CHECK(refusal(1e15, INFINITY, 9e8, 9e8) == Error::limit_range && refusal(1, 1, INFINITY, INFINITY) == Error::none);
    motion::Joints joints(2);
    joints[0].limits = {1, 4, 30};
    joints[1].limits = {1, -4, 30};
    const auto refused = motion::plan_joints(joints);
    CHECK(refused.error() == Error::invalid_input && refused.joint() == 1);
    try {
        (void)refused.value();
        CHECK(false);
    } catch (const std::runtime_error &error) {
        CHECK(std::strstr(error.what(), "joint 1"));
    }
    CHECK(motion::check({MOTION_POSITION, {0, 0, 0}, {1, 1.5, 0}, {2, 5, 10}}).rule == MOTION_RULE_NONE);  // an accepted target in motion
    // Coming back to 1 m/s takes 10,000 s. That is the error, also where check() names the start outside the limits.
    joints[0].target = {1, 0, 0};
    joints[1] = {MOTION_TIME, MOTION_POSITION, {0, 2, 0}, {1, 0, 0}, {1, .0001, INFINITY}};
    const auto slow = motion::plan_joints(joints);
    CHECK(slow.error() == Error::trajectory_duration && slow.joint() == 1);
    CHECK(motion::check({MOTION_POSITION, joints[1].current, joints[1].target, joints[1].limits}).rule != MOTION_RULE_NONE);
    // A joint can be named although it breaks no rule alone.
    joints[1] = {MOTION_TIME, MOTION_POSITION, {0, 0, 1e-7}, {0, 0, 1e-7}, {1, 1, 0}};
    const auto unexplained = motion::plan_joints(joints);
    CHECK(unexplained.error() == Error::invalid_input && unexplained.joint() == 1);
    CHECK(motion::check({MOTION_POSITION, joints[1].current, joints[1].target, joints[1].limits}).rule == MOTION_RULE_NONE);
    CHECK(std::strstr(motion::text(Error(77)), "not know"));  // a code of a later library
    CHECK(motion::plan({MOTION_POSITION, {0, 0, 0}, {1, 0, 0}, {0, 3, 20}}).error() == Error::no_motion);
    CHECK(motion::plan({MOTION_POSITION, {0, 0, 0}, {1, 0, 0}, {INFINITY, INFINITY, INFINITY}}).error() == Error::unbounded);
    CHECK(motion::plan({MOTION_POSITION, {0, 0, 0}, {1, 0, 0}, {1, INFINITY, INFINITY}}).value().duration().value() == 1);
    CHECK(motion::plan({MOTION_POSITION, {0, 0, 0}, {1e12, 0, 0}, {INFINITY, 9e8, 9e8}}).error() == Error::limit_range);
    CHECK(motion::plan({MOTION_POSITION, {0, 0, 0}, {1, 0, 0}, {INFINITY, INFINITY, 20}}).ok());
    CHECK(motion::Controller::create(0).error() == Error::invalid_input);
    CHECK(motion::JointsController::create(NAN, 1).error() == Error::invalid_input);
    CHECK(motion::Replanner(0).update({MOTION_POSITION, {0, 0, 0}, {1, 0, 0}, {1, 3, 20}}).error() == Error::invalid_input);
    CHECK(motion::Replanner(.01).trajectory().duration().error() == Error::invalid_input);  // nothing is followed yet
    motion::Controller idle = motion::Controller::create(.01).value();
    const auto early = idle.stop({1, 1, 1});  // no state was commanded yet, and the text says so
    CHECK(early.error() == Error::invalid_input && std::strstr(motion::text(early.error()), "no state was commanded yet"));
}

static std::vector<double> column(std::size_t size, double from, double to) {
    std::vector<double> x(size);
    for (double &one : x) one = uniform(from, to);
    return x;
}

static void joints_at_rest() {
    int planned = 0;
    for (int n = 0; n < 1000; n++) {
        const std::size_t size = 1 + rng() % 50;
        const auto start = column(size, -2, 2), target = column(size, -2, 2), v = column(size, chance(.1) ? -1 : .5, 3),
                   a = column(size, .5, 5), j = column(size, 1, 50);
        std::vector<motion_axis> input(size);
        const std::uint32_t line = n % 2 != 0;
        for (std::size_t i = 0; i < size; i++) input[i] = {start[i], target[i], {v[i], a[i], j[i]}};
        const motion::Axes mine(start, target, v, a, j, n % 2 != 0);
        CHECK(mine.axes.size() == size && same(mine.axes.data(), input.data(), size) && mine.line == line);

        std::vector<motion_trajectory> all(size);
        const auto plan = motion::plan_axes(mine);
        CHECK(refuses(plan, motion_plan_axes(input.data(), size, line, all.data(), size)));
        std::vector<double> times(size);
        const auto alone = motion::shortest_times(mine);
        CHECK(refuses(alone, motion_shortest_times(input.data(), size, times.data(), size)) && (!alone.ok() || alone.value() == times));
        motion_reason reason{};
        motion_check_axes(input.data(), size, line, &reason);
        CHECK(same<motion_reason>(motion::check_axes(mine), reason));
        if (!plan.ok()) continue;
        planned++;
        CHECK(plan.value().size() == size && same(plan.value().axes.data(), all.data(), size));
        std::vector<double> sp(size), sv(size), sa(size);
        CHECK(plan.value().sample(.3, sp, sv, sa).ok());
        for (std::size_t i = 0; i < size; i++) {
            motion_state s;
            CHECK(motion_sample(&all[i], .3, &s) == MOTION_OK);
            CHECK(same(s, motion_state{sp[i], sv[i], sa[i]}) && same(s, plan.value()[i].sample(.3).value()));
        }
        const auto before_start = plan.value().sample(-1, sp, sv, sa);
        CHECK(before_start.error() == Error::invalid_input && before_start.joint() == 0);
    }
    CHECK(planned > 500);
}

// Limits that differ by direction, from containers, and what a struct holds that a caller fills in field by field.
static void limits_for_each_direction() {
    motion::Limits filled;
    filled.v_max = 1, filled.a_max = 3, filled.j_max = 20;
    CHECK(filled.v_min == 0 && filled.a_min == 0);
    const motion::Limits braces{1, 3, 20}, down{1, 3, 20, -1, -1};
    CHECK(braces.v_min == 0 && braces.a_min == 0);
    const motion::Input even{MOTION_POSITION, {0, 0, 0}, {1, 0, 0}, braces}, sided{MOTION_POSITION, {0, 0, 0}, {1, 0, 0}, down};
    CHECK(motion::plan(sided).value().duration().value() > motion::plan(even).value().duration().value());
    const std::array<double, 2> zero{0, 0}, one{1, 1}, three{3, 3}, twenty{20, 20}, v_min{0, -.5}, a_min{-1, 0};
    motion::Joints joints(2);
    joints.current(zero, zero, zero).target(one, zero, zero).limits(one, three, twenty, v_min, a_min);
    CHECK(joints[0].limits.a_min == -1 && joints[0].limits.v_min == 0 && joints[1].limits.v_min == -.5 && joints[1].limits.a_min == 0);
    const auto together = motion::plan_joints(joints).value();
    CHECK(together[0].duration().value() == together[1].duration().value() && together[0].duration().value() >= motion::plan(sided).value().duration().value());
    joints[0].mode = joints[1].mode = MOTION_INDEPENDENT;
    const auto plan = motion::plan_joints(joints).value();
    CHECK(plan[0].duration().value() == motion::plan(sided).value().duration().value());
    motion::JointsController loop = motion::JointsController::create(.001, 2).value();
    CHECK(loop.update(joints).ok() && loop.stop(motion::JointsLimits(one, three, twenty, v_min, a_min)).ok());
    const std::vector<double> short_one(1, -1.);
    CHECK(motion::Joints(2).limits(one, three, twenty, short_one, a_min).size() == 0);
    CHECK(joints.limits(one, three, twenty)[0].limits.a_min == 0);  // the lower ones are gone
}

static void joints_with_modes() {
    int planned = 0, refused = 0, named = 0;
    for (int n = 0; n < 1000; n++) {
        const std::size_t size = chance(.02) ? 40 : 1 + rng() % 7;
        motion::Joints mine(size);
        std::vector<motion_joint> input(size);
        motion_joints_settings settings{};
        const auto p = column(size, -2, 2), v = column(size, -.4, .4), a = column(size, -.4, .4), pf = column(size, -2, 2),
                   vf = column(size, -.4, .4), af = column(size, -.1, .1), vm = column(size, chance(.2) ? -.5 : 1, 3),
                   am = column(size, 1, 5), jm = column(size, 2, 50);
        mine.current(p, v, a).target(pf, vf, af).limits(vm, am, jm);
        if (chance(.3)) mine.min_duration = settings.min_duration = uniform(1, 6);
        if (chance(.3)) mine.cycle = settings.cycle = .004;
        const bool line = chance(.1);
        for (std::size_t i = 0; i < size; i++) {
            const std::uint32_t control = rng() % 2, any = static_cast<std::uint32_t>(rng() % 5);
            const std::uint32_t mode = line ? MOTION_LINE : chance(.6) ? MOTION_TIME : any;
            mine[i].mode = mode;
            mine[i].control = control;
            input[i] = {mode, control, {p[i], v[i], a[i]}, {pf[i], vf[i], af[i]}, {vm[i], am[i], jm[i]}};
        }
        CHECK(mine.size() == size && same<motion_joints_settings>(mine, settings) && same(mine.data(), input.data(), size));

        std::vector<motion_move> moves(size);
        std::uint64_t cycles = 0;
        std::uint32_t joint = 0;
        const std::uint32_t code = motion_plan_joints(input.data(), size, &settings, moves.data(), size, &cycles, &joint);
        const auto plan = motion::plan_joints(mine);
        CHECK(refuses(plan, code, joint));
        (plan.ok() ? planned : refused)++;
        named += plan.joint() != MOTION_NO_JOINT;
        if (!plan.ok()) continue;
        CHECK(plan.value().size() == size && same(plan.value().joints.data(), moves.data(), size) && plan.value().cycles == cycles);
        motion_span span{};
        CHECK(agrees(plan.value().duration(), motion_moves_duration(moves.data(), size, &span), span));
        std::vector<double> sp(size), sv(size), sa(size);
        CHECK(plan.value().sample(.3, sp, sv, sa).ok());
        for (std::size_t i = 0; i < size; i++) {
            motion_state s{};
            double seconds = 0;
            CHECK(motion_move_sample(&moves[i], .3, &s) == MOTION_OK && same(s, motion_state{sp[i], sv[i], sa[i]}));
            CHECK(agrees(plan.value()[i].duration(), motion_move_duration(&moves[i], &seconds), seconds));
            for (const double t : {0., uniform(0, 1) * seconds, seconds, -1., double(NAN)}) {
                double jerk = 0;
                CHECK(agrees(plan.value()[i].jerk(t), motion_move_jerk(&moves[i], t, &jerk), jerk));
            }
            if (moves[i].lead)
                no_questions(plan.value()[i]);
            else if (n % 10 == 0)
                questions(plan.value()[i], moves[i], motion_move_extrema, motion_move_first_time_at,
                          motion_move_first_time_at_speed, motion_move_phases);
        }
    }
    CHECK(planned > 300 && refused > 100 && named > 100);
}

struct Point {  // a caller's own type
    double x, y, z;
    static std::size_t size() { return 3; }
    double &operator[](std::size_t i) { return i == 0 ? x : i == 1 ? y : z; }
    const double &operator[](std::size_t i) const { return i == 0 ? x : i == 1 ? y : z; }
};

template <class V>
static motion::Joints from(const V &x, const V &zero, const V &one) {
    return motion::Joints(3).current(x, zero, zero).target(zero, zero, zero).limits(one, one, one);
}

static void containers() {
    const motion::Joints expected = from<std::vector<double>>({.1, .2, .3}, {0, 0, 0}, {1, 1, 1});
    CHECK(expected.size() == 3 && expected[2].current.p == .3 && expected[2].limits.j_max == 1);
    CHECK(same(expected, from<std::array<double, 3>>({.1, .2, .3}, {}, {1, 1, 1})));
    CHECK(same(expected, from<Eigen::Vector3d>({.1, .2, .3}, {0, 0, 0}, {1, 1, 1})));
    Eigen::MatrixXd rows = Eigen::MatrixXd::Zero(3, 3);  // by columns, so that a row has a stride
    rows.row(0) << .1, .2, .3;
    rows.row(2) << 1, 1, 1;
    motion::Joints strided(3);
    strided.current(rows.row(0), rows.row(1), rows.row(1)).target(rows.row(1), rows.row(1), rows.row(1));
    strided.limits(rows.row(2), rows.row(2), rows.row(2));
    CHECK(same(expected, strided));

    // The move of examples/library/11_vectors.cpp, planned as a whole, half a second in.
    const Eigen::Vector3d zero = Eigen::Vector3d::Zero(), v_max(1, 1, .5), a_max(3, 3, 2), j_max(20, 20, 20);
    const auto move = motion::plan_joints(motion::Joints(3).limits(v_max, a_max, j_max).target(Point{.8, -.3, .2}, zero, zero)).value();
    Point at{}, speed{}, change{};
    CHECK(move.sample(.5, at, speed, change).ok());
    char printed[80];
    std::snprintf(printed, sizeof printed, "%.4f %.4f %.4f", at.x, at.y, at.z);
    CHECK(std::strcmp(printed, "0.2583 -0.0861 0.0592") == 0);

    const auto plan = motion::plan_joints(expected).value();
    std::vector<double> p(3), v(3), a(3);
    CHECK(plan.sample(.2, p, v, a).ok());
    std::array<double, 3> ap{}, av{}, aa{};
    CHECK(plan.sample(.2, ap, av, aa).ok());
    Eigen::VectorXd ep(3), ev(3), ea(3);
    CHECK(plan.sample(.2, ep, ev, ea).ok());
    CHECK(plan.sample(.2, rows.row(0), rows.row(1), rows.row(2)).ok());
    for (int i = 0; i < 3; i++) {
        const std::size_t k = static_cast<std::size_t>(i);
        CHECK(p[k] == ap[k] && v[k] == av[k] && a[k] == aa[k]);
        CHECK(p[k] == ep[i] && v[k] == ev[i] && a[k] == ea[i] && p[k] == rows(0, i) && v[k] == rows(1, i) && a[k] == rows(2, i));
    }
}

// Written as a caller may write it: under AddressSanitizer a place that is not there, or an object that is gone, ends the test.
static void memory() {
    for (const std::size_t size : {std::size_t(0), std::size_t(33), std::size_t(1000)}) {
        motion::Joints joints(size);
        for (std::size_t i = 0; i < joints.size(); i++) joints[i].mode = MOTION_INDEPENDENT;
        CHECK(joints.size() == size);
    }
    const std::vector<double> many(40, 1.), three(3, 1.);
    CHECK(motion::Joints(3).limits(many, many, many).size() == 0);

    // A controller that is copied or moved has its own memory, and an answer is in that of the controller that gave it.
    motion::Joints joints(3);
    joints.limits(three, three, three).target(three, three, three);
    motion::JointsController first = motion::JointsController::create(.001, 3).value();
    const motion::JointsOutput output = first.update(joints).value();
    motion::JointsController second = first;
    const double p = output[2].state.p;
    joints.current(output);
    CHECK(second.update(joints).value()[2].state.p > p && output[2].state.p == p);
    const motion::JointsController third = std::move(first);
    CHECK(output[2].state.p == p);

    const auto &limited = motion::Joints(3).limits(three, three, three);
    const auto &aimed = motion::Joints(3).limits(three, three, three).target(three, three, three);
    const auto &started = motion::Joints(3).target(three, three, three).current(three, three, three);
    CHECK(motion::plan_joints(limited).ok() && limited[2].limits.v_max == 1);
    CHECK(aimed[2].target.p == 1 && aimed[2].limits.j_max == 1 && started[2].current.p == 1 && started[2].target.p == 1);
}

static void sizes() {
    const std::vector<double> two{1, 1}, three{1, 1, 1}, many(33, 1.), none;
    CHECK(motion::plan_axes(motion::Axes(three, three, three, three, three)).ok());
    CHECK(motion::plan_axes(motion::Axes(three, three, three, two, three)).error() == Error::invalid_input);
    CHECK(motion::check_axes(motion::Axes(three, two, three, three, three)).rule == MOTION_RULE_JOINTS);
    CHECK(motion::plan_axes(motion::Axes(many, many, many, many, many)).value().size() == 33);
    CHECK(motion::plan_axes(motion::Axes(none, none, none, none, none)).error() == Error::invalid_input);
    CHECK(motion::plan_joints(motion::Joints(0)).error() == Error::invalid_input);
    CHECK(motion::plan_joints(motion::Joints(33).limits(many, many, many)).value().size() == 33);
    CHECK(motion::JointsController::create(.001, 0).error() == Error::invalid_input);
    motion::JointsController tight = motion::JointsController::create(.001, 2).value();  // more joints than it was made for
    CHECK(tight.update(motion::Joints(3).limits(three, three, three)).error() == Error::invalid_input);
    CHECK(tight.update(motion::Joints(0)).error() == Error::invalid_input && tight.update(motion::Joints(2).limits(two, two, two)).ok());
    motion::Joints joints(3);
    joints.limits(three, three, three);
    const auto plan = motion::plan_joints(joints).value();
    std::vector<double> p{7, 7, 7}, short_one{7, 7};
    CHECK(plan.sample(0, p, short_one, p).error() == Error::invalid_input && p[0] == 7 && short_one[0] == 7);
    for (const std::size_t size : {std::size_t(64), std::size_t(65), std::size_t(100)}) {
        motion::Joints several(size);
        for (std::size_t i = 0; i < size; i++) several[i].target.p = double(i), several[i].limits = {1, 1, 1};
        auto all = motion::plan_joints(several).value();
        std::vector<double> sp(size, 7), sv(size, 7), sa(size, 7);
        CHECK(all.sample(1, sp, sv, sa).ok());
        for (std::size_t i = 0; i < size; i++) CHECK(same(motion::State{sp[i], sv[i], sa[i]}, all[i].sample(1).value()));
        all.joints[size - 1].shared = 2;  // no motion
        const std::vector<double> before = sp;
        const auto broken = all.sample(2, sp, sv, sa);
        CHECK(broken.error() == Error::invalid_input && broken.joint() == size - 1 && sp == before);
        for (const std::size_t place : {std::size_t(62), std::size_t(5), std::size_t(0)}) {  // the first joint with an error is named
            all.joints[place].shared = 2;
            const auto earlier = all.sample(2, sp, sv, sa);
            CHECK(earlier.error() == Error::invalid_input && earlier.joint() == place && sp == before);
        }
        CHECK(all.sample(-1, sp, sv, sa).joint() == 0 && sp == before);
    }
    motion::JointsController controller = motion::JointsController::create(.001, 5).value();
    const auto output = controller.update(joints).value();
    CHECK(output.size() == 3 && output.states(short_one, p, p).error() == Error::invalid_input && p[0] == 7);
    CHECK(controller.stop(motion::JointsLimits(two, two, two)).error() == Error::invalid_input);
    CHECK(controller.stop(motion::JointsLimits(three, two, three)).error() == Error::invalid_input);
    CHECK(controller.stop(motion::JointsLimits(many, many, many)).error() == Error::invalid_input);
    CHECK(controller.stop(motion::JointsLimits(three, three, three)).ok());
    CHECK(controller.update(motion::Joints(0)).value().size() == 3);  // a stop does not read its input
    CHECK(controller.release().ok());
    motion::Joints fewer(2);
    fewer.limits(two, two, two);
    motion::Joints back = joints;  // the output for two joints is not one for three
    CHECK(back.current(controller.update(fewer).value()).size() == 0);
    CHECK(motion::plan_joints(back).error() == Error::invalid_input);
    joints.target(two, two, two).target(three, three, three);  // the wrong size is not forgotten
    CHECK(controller.update(joints).error() == Error::invalid_input);
}

// Both loops and the replanner next to the same C calls, with new targets, refused ones, and stops on the way.
static void loops() {
    for (int session = 0; session < 40; session++) {
        const double cycle = .004;
        motion::Input input{MOTION_POSITION, {0, 0, 0}, {1, 0, 0}, {1, 4, session % 4 ? 30 : INFINITY}};
        motion_controller c;
        CHECK(motion_controller_init(&c, cycle) == MOTION_OK);
        motion::Controller controller = motion::Controller::create(cycle).value();
        motion::Input again = input;
        motion_held held{};
        std::uint64_t count = 0;
        motion::Replanner replanner(cycle);
        int refused = 0, stops = 0;
        for (int k = 0; k < 500; k++) {
            if (chance(.02)) input.target.p = again.target.p = uniform(-1, 1);
            const double v_max = input.limits.v_max;
            if (chance(.02)) input.limits.v_max = again.limits.v_max = 0;  // for one cycle
            if (chance(.01)) {
                const motion::Limits limits{1, chance(.3) ? -1. : 8., 100};
                const auto stop = controller.stop(limits);
                CHECK(std::uint32_t(stop.error()) == motion_controller_stop(&c, &limits));
                stops += stop.ok();
            }
            if (chance(.05)) CHECK(std::uint32_t(controller.release().error()) == motion_controller_release(&c));
            motion_output o{};
            if (chance(.02)) {  // 0 is refused
                const double other = chance(.2) ? 0. : uniform(.001, .008);
                CHECK(std::uint32_t(controller.set_cycle(other).error()) == motion_controller_set_cycle(&c, other));
            }
            const motion::Timing timing{k < 250 ? 1.5 : 0., std::uint64_t(k < 400)};
            const bool timed = session % 2 == 1;
            const std::uint32_t code = timed ? motion_controller_update_timed(&c, &input, &timing, &o) : motion_controller_update(&c, &input, &o);
            const auto output = timed ? controller.update(input, timing) : controller.update(input);
            CHECK(agrees(output, code, o));
            if (output.ok()) input.current = output.value().state;
            refused += !output.ok();

            const std::uint32_t planned = motion_replan(&held, count, cycle, &again);
            count = planned == MOTION_OK ? 1 : planned == MOTION_KEPT ? count + 1 : count;
            const auto next = replanner.update(again);
            const bool ok = planned == MOTION_OK || planned == MOTION_KEPT;
            motion_state s{};
            if (ok) CHECK(motion_sample(&held.trajectory, double(count) * cycle, &s) == MOTION_OK);
            CHECK(agrees(next, ok ? MOTION_OK : planned, s));
            CHECK(same<motion_trajectory>(replanner.trajectory(), held.trajectory) && replanner.time() == double(count) * cycle);
            if (ok) again.current = s;
            input.limits.v_max = again.limits.v_max = v_max;
        }
        CHECK(refused > 0 || stops > 0);
    }

    for (int session = 0; session < 20; session++) {
        const std::size_t size = 1 + rng() % 5;
        motion::Joints joints(size);
        const std::vector<double> zero(size, 0.), one(size, 1.), four(size, 4.), jerk(size, 30.);
        joints.target(column(size, -1, 1), zero, zero).limits(one, four, jerk);
        joints[size - 1].mode = MOTION_INDEPENDENT;
        const motion::JointsLimits limits(one, std::vector<double>(size, 8.), std::vector<double>(size, 100.));
        motion_joints_head c;
        std::vector<motion_joint_place> places(size);
        CHECK(motion_joints_controller_init(&c, places.data(), size, .004) == MOTION_OK);
        motion::JointsController controller = motion::JointsController::create(.004, size).value();
        for (int k = 0; k < 300; k++) {
            motion::Joint &last = joints[size - 1];
            if (chance(.02)) last.target.p = uniform(-1, 1);
            const double v_max = last.limits.v_max;
            if (chance(.02)) last.limits.v_max = -1;
            std::uint32_t joint = 0;
            if (k == 200) {
                const std::uint32_t code = motion_joints_controller_stop(&c, places.data(), size, limits.limits.data(), size, &joint);
                const auto stop = controller.stop(limits);
                CHECK(std::uint32_t(stop.error()) == code && stop.joint() == joint && code == MOTION_OK);
            }
            if (k == 100) {  // one joint's limits are wrong, and the error names it
                motion::JointsLimits wrong = limits;
                wrong.limits[size / 2].a_max = -1;
                const std::uint32_t code = motion_joints_controller_stop(&c, places.data(), size, wrong.limits.data(), size, &joint);
                const auto stop = controller.stop(wrong);
                CHECK(code == MOTION_INVALID_INPUT && joint == size / 2);
                CHECK(std::uint32_t(stop.error()) == code && stop.joint() == joint);
            }
            if (session % 2 == 1 && k % 60 == 30) {  // a minimum duration in whole cycles, and another cycle time on the way
                const double other = k == 90 ? 0. : .004 + k * 1e-5;  // 0 is refused
                CHECK(std::uint32_t(controller.set_cycle(other).error()) == motion_joints_controller_set_cycle(&c, places.data(), size, other));
                if (k != 90) joints.cycle = other;
                joints.min_duration = 1.5;
            }
            std::vector<motion_output> o(size);
            motion_joints_flags flags{};
            const std::uint32_t code =
                motion_joints_controller_update(&c, places.data(), size, joints.data(), size, &joints, o.data(), size, &flags, &joint);
            const auto output = controller.update(joints);
            CHECK(refuses(output, code, joint));
            last.limits.v_max = v_max;
            if (!output.ok()) continue;
            CHECK(output.value().size() == size && same(output.value().joints, o.data(), size));
            CHECK(output.value().finished == flags.finished && output.value().new_calculation == flags.new_calculation);
            std::vector<double> p(size), v(size), a(size);
            CHECK(output.value().states(p, v, a).ok());
            motion::Joints other = joints;
            joints.current(output.value());
            CHECK(same(joints, other.current(p, v, a)));
        }
    }
}

#ifndef __SANITIZE_ADDRESS__
static void no_allocation() {
    long before = allocations;
    delete new int(1);
    std::free(std::malloc(1));
    CHECK(allocations >= before + 1);  // the counter sees them

    motion::Controller one = motion::Controller::create(.001).value(), timed = one;
    motion::JointsController several = motion::JointsController::create(.001, 6).value();
    motion::Replanner replanner(.001);
    motion::Input input{MOTION_POSITION, {0, 0, 0}, {1, .1, .1}, {1, 4, 30}}, again = input, slow = input;
    std::vector<double> p(6), v(6), a(6), target(6, 1.), zero(6), unit(6, 1.), four(6, 4.), jerk(6, 30.);
    Eigen::VectorXd ep(6), ev(6), ea(6);
    motion::Joints joints(6);
    joints.limits(unit, four, jerk);
    const motion::JointsLimits limits(unit, four, jerk);
    before = allocations;
    for (int k = 0; k < 1500; k++) {
        if (k % 100 == 0) input.target.p = again.target.p = target[2] = 1 + k / 4096.;  // plans on the way
        if (k == 1200) CHECK(one.stop({1, 8, 100}).ok() && several.stop(limits).ok());
        if (k == 1300) CHECK(one.release().ok() && several.release().ok());
        input.current = one.update(input).value().state;
        if (k % 100 == 50) CHECK(timed.set_cycle(k % 200 == 50 ? .002 : .001).ok());
        slow.current = timed.update(slow, {1.2, 1}).value().state;
        again.current = replanner.update(again).value();
        joints.current(p, v, a).target(target, zero, zero);
        const motion::JointsOutput output = several.update(joints).value();
        CHECK(output.states(p, v, a).ok() && output.states(ep, ev, ea).ok());
        joints.current(output);
        input.limits.v_max = -1;  // a refused cycle, too
        CHECK(!one.update(input).ok() || (k >= 1200 && k < 1300));
        input.limits.v_max = 1;
    }
    CHECK(allocations == before);
}
#endif

// Under changed floating-point settings every call says so; tests/interfaces/float_settings.c has all functions and settings.
static void float_settings() {
    const motion::Input input{MOTION_POSITION, {0, 0, 0}, {1, 0, 0}, {1, 4, 30}};
    const std::array<double, 1> zero{0}, target{1}, unit{1}, four{4}, thirty{30};
    const motion::Axes axes(zero, target, unit, four, thirty);
    motion::Controller controller = motion::Controller::create(.001).value();
    motion::Replanner replanner(.001);
    CHECK(controller.update(input).ok() && replanner.update(input).ok());
    motion::Joints requests(1);
    requests.target(target, zero, zero).limits(unit, four, thirty);
    const motion::JointsLimits limits(unit, four, thirty);
    motion::JointsController several = motion::JointsController::create(.001, 1).value();
    CHECK(several.update(requests).ok());
    const motion::Trajectories together = motion::plan_axes(axes).value();
    const motion::Moves moves = motion::plan_joints(requests).value();
    const motion::Trajectories no_trajectories{};
    const motion::Moves no_moves{};
    std::array<double, 1> p{7}, v{7}, a{7};
    std::array<double, 0> none{};
    const auto refused = [](const auto &result) { return result.error() == Error::float_settings && result.joint() == MOTION_NO_JOINT; };
    const motion::Trajectory held = replanner.trajectory();
    for (const unsigned change : {0x2000u, 0x4000u, 0x6000u, 0x8000u, 0x40u}) {  // down, up, toward zero, flush-to-zero, denormals-are-zero
        const unsigned before = _mm_getcsr();
        _mm_setcsr(before | change);
        const auto plan = motion::plan(input);
        const auto created = motion::Controller::create(.001);
        const auto output = controller.update(input);
        const auto stopped = controller.stop(input.limits);
        const auto replanned = replanner.update(input);
        const auto joints = motion::plan_axes(axes);
        const auto timed = controller.update(input, {2, 1});
        const auto braked = motion::stop({0, .5, 0}, input.limits);
        const auto times = motion::shortest_times(axes);
        const auto planned = motion::plan_joints(requests);
        const auto created_all = motion::JointsController::create(.001, 1);
        const auto output_all = several.update(requests);
        const auto stopped_all = several.stop(limits);
        const auto cycle = controller.set_cycle(.002), cycle_all = several.set_cycle(.002), released = controller.release(), released_all = several.release();
        const auto sampled = together.sample(.1, p, v, a), sampled_moves = moves.sample(.1, p, v, a), other_size = moves.sample(.1, none, none, none);
        const auto empty = no_trajectories.sample(.1, none, none, none), empty_moves = no_moves.sample(.1, none, none, none);
        const auto empty_size = no_trajectories.sample(.1, p, v, a), empty_moves_size = no_moves.sample(.1, p, v, a);
        const auto lasts = moves.duration();
        const auto state = held.sample(.1);
        const auto extrema = moves[0].extrema();
        const motion::Reason reason = motion::check(input), reasons = motion::check_axes(axes);
        _mm_setcsr(before);
        CHECK(refused(plan) && refused(braked) && refused(replanned) && refused(joints) && refused(times) && refused(planned));
        CHECK(refused(created) && refused(output) && refused(timed) && refused(stopped) && refused(cycle) && refused(released));
        CHECK(refused(created_all) && refused(output_all) && refused(stopped_all) && refused(cycle_all) && refused(released_all));
        CHECK(refused(sampled) && refused(sampled_moves) && refused(other_size) && refused(lasts) && refused(state) && refused(extrema));
        CHECK(refused(empty) && refused(empty_moves) && refused(empty_size) && refused(empty_moves_size));
        CHECK(p[0] == 7 && v[0] == 7 && a[0] == 7);
        CHECK(no_moves.sample(.1, none, none, none).ok() && no_moves.sample(.1, p, v, a).error() == Error::invalid_input);  // as before
        CHECK(reason.rule == motion::unanswered && reasons.rule == motion::unanswered);
        CHECK(std::strcmp(reason.text, motion::text(Error::float_settings)) == 0);
        CHECK(same<motion_trajectory>(replanner.trajectory(), held) && motion::check(input).rule == MOTION_RULE_NONE && motion::plan(input).ok());
    }
}

int main() {
    static_assert(std::is_trivially_copyable_v<motion::Trajectory> && sizeof(motion::Trajectory) == sizeof(motion_trajectory));
    static_assert(std::is_trivially_copyable_v<motion::Controller>);
    one_joint();
    errors();
    float_settings();
    joints_at_rest();
    limits_for_each_direction();
    joints_with_modes();
    containers();
    memory();
    sizes();
    loops();
#ifndef __SANITIZE_ADDRESS__
    no_allocation();
#endif
    std::puts("motion.hpp: the same bits as the C calls");
}
