// Compares the unproved samples of rattle/quick_sample bit for bit with the library, and times both in one process.
//     quick_speed LIBRARY PROTOTYPE check KIND CASES SEED      KIND: plain, round, wide, broken or cycles
//     quick_speed LIBRARY PROTOTYPE time ROUNDS CASES SEED
//     quick_speed LIBRARY PROTOTYPE count WAY CASES SEED       for callgrind with --collect-atstart=no: WAY 0 is today's
//     quick_speed LIBRARY PROTOTYPE cases FILE 0 0             the wrong answers that earlier versions of the prototype gave
// `check` prints one line per kind of motion and time: samples, those that the bound did not decide, those of the jerk, wrong ones.
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <dlfcn.h>
#include <map>
#include <random>
#include <string>
#include <vector>
#include <valgrind/callgrind.h>
#include "motion_controller.h"
#include "motion_joints_controller.h"
#include "motion_queries.h"

// A phase of a motion that a caller keeps: rattle/quick_sample/src/kept.rt.
struct phase_kept { double from, until, numbers[12]; uint64_t ended; };
struct quick { motion_state state; double jerk; uint32_t open, jerk_known; uint64_t ended; };

static void *library, *prototype;
template <class F> static F *find(void *from, const char *name) {
    void *f = dlsym(from, name);
    if (!f) std::fprintf(stderr, "no %s\n", name), std::exit(1);
    return reinterpret_cast<F *>(f);
}
#define TODAY(name) static decltype(&name) today_##name() { static auto f = find<std::remove_pointer_t<decltype(&name)>>(library, #name); return f; }
TODAY(motion_plan) TODAY(motion_sample) TODAY(motion_jerk) TODAY(motion_duration) TODAY(motion_phases)
TODAY(motion_plan_joints) TODAY(motion_move_sample) TODAY(motion_move_jerk) TODAY(motion_move_duration) TODAY(motion_move_phases)
TODAY(motion_controller_init) TODAY(motion_controller_update) TODAY(motion_joints_controller_init) TODAY(motion_joints_controller_update)
TODAY(motion_joints_controller_set_cycle) TODAY(motion_joints_controller_stop)
typedef uint32_t keep_phase(const motion_move *, double, phase_kept *);
typedef uint32_t kept_sample(const phase_kept *, double, quick *);
typedef uint32_t one_cycle(motion_controller *, phase_kept *, const motion_input *, motion_output *);
typedef uint32_t joints_cycle(motion_joints_head *, motion_joint_place *, size_t, phase_kept *, size_t, const motion_joint *, size_t, uint32_t,
                              motion_output *, size_t, motion_joints_flags *);
typedef uint32_t one_sample(const motion_trajectory *, double, uint32_t, quick *);
typedef uint32_t move_sample(const motion_move *, double, uint32_t, quick *);

static double now() {
    timespec t;
    clock_gettime(CLOCK_MONOTONIC_RAW, &t);
    return 1e9 * t.tv_sec + t.tv_nsec;
}

static std::mt19937_64 random_;
static double unit() { return (random_() >> 11) * 0x1p-53; }
static double draw(double low, double high) { return low + (high - low) * unit(); }
static uint64_t bits(double x) { uint64_t w; std::memcpy(&w, &x, 8); return w; }
static bool same(double x, double y) { return bits(x) == bits(y); }

// A number of the kind: anywhere, on a grid of decimal or binary steps, or over the whole range of the limits.
static double number(const std::string &kind, double low, double high) {
    double x = draw(low, high);
    if (kind != "round") return x;
    static const double steps[] = {1, 0.5, 0.25, 0.1, 0.05};
    double step = steps[random_() % 5];
    return std::nearbyint(x / step) * step;
}
static motion_joint joint(const std::string &kind) {
    motion_joint q{};
    do {
        double v, a, j;
        if (kind == "wide") v = std::pow(10, draw(-5.9, 8.9)), a = std::pow(10, draw(-5.9, 8.9)), j = std::pow(10, draw(-5.9, 8.9));
        else if (kind == "round") {
            static const double nice[] = {0.5, 1, 2, 5, 10};
            v = nice[random_() % 3], a = nice[random_() % 5], j = nice[random_() % 5] * (random_() % 2 ? 1 : 10);
        } else v = draw(0.5, 3), a = draw(1, 10), j = draw(10, 100);
        q = motion_joint{};
        q.mode = MOTION_TIME, q.control = random_() % 4 ? MOTION_POSITION : MOTION_VELOCITY;
        q.limits.v_max = v, q.limits.a_max = a, q.limits.j_max = random_() % 3 ? j : INFINITY;
        double way = kind == "wide" ? v * std::pow(10, draw(-3, 3)) : 3;
        q.current.p = number(kind, -way, way), q.target.p = number(kind, -way, way);
        int start = random_() % 4;
        if (start) {
            q.current.v = number(kind, -1, 1) * 0.8 * v;
            if (std::isfinite(q.limits.j_max)) q.current.a = number(kind, -1, 1) * 0.8 * a;
        }
        if (start == 3) {
            q.target.v = number(kind, -1, 1) * 0.8 * v;
            if (std::isfinite(q.limits.j_max)) q.target.a = number(kind, -1, 1) * 0.5 * a;
        }
    } while (std::fabs(q.current.v + q.current.a * std::fabs(q.current.a) / (2 * q.limits.j_max)) > .99 * q.limits.v_max);
    return q;
}

static const char *const jerkless[] = {"jerk limit", "no jerk limit"};
static motion_input alone(const motion_joint &q) {
    motion_input in{};
    in.control = q.control, in.current = q.current, in.target = q.target, in.limits = q.limits;
    return in;
}

struct count { long all = 0, slow = 0, jerks = 0, wrong = 0, refused = 0, open[4] = {}; };
static std::map<std::string, count> counts;

template <class M> struct ways;
template <> struct ways<motion_trajectory> {
    static uint32_t sample(const motion_trajectory *m, double t, motion_state *s) { return today_motion_sample()(m, t, s); }
    static uint32_t jerk(const motion_trajectory *m, double t, double *j) { return today_motion_jerk()(m, t, j); }
    static uint32_t quickly(const motion_trajectory *m, double t, uint32_t jerk, quick *s) {
        static auto f = find<one_sample>(prototype, "quick_sample");
        return f(m, t, jerk, s);
    }
};
template <> struct ways<motion_move> {
    static uint32_t sample(const motion_move *m, double t, motion_state *s) { return today_motion_move_sample()(m, t, s); }
    static uint32_t jerk(const motion_move *m, double t, double *j) { return today_motion_move_jerk()(m, t, j); }
    static uint32_t quickly(const motion_move *m, double t, uint32_t jerk, quick *s) {
        static auto f = find<move_sample>(prototype, "quick_move_sample");
        return f(m, t, jerk, s);
    }
};

template <class M> static void compare(const std::string &name, const M &m, double t) {
    quick got;
    motion_state want;
    count &c = counts[name];
    ++c.all;
    uint32_t how = ways<M>::quickly(&m, t, 1, &got);
    if (how == 2) {
        // Then today's way has refused it already.
        ++c.refused;
        return;
    }
    if (how) {
        ++c.slow;
        for (int i = 0; i < 4; ++i) c.open[i] += how == 1 && got.open >> i & 1;
        return;
    }
    bool refused = ways<M>::sample(&m, t, &want) != MOTION_OK, bad = refused || !same(want.p, got.state.p) || !same(want.v, got.state.v)
        || !same(want.a, got.state.a);
    if (got.jerk_known) {
        double jerk;
        bad |= ways<M>::jerk(&m, t, &jerk) != MOTION_OK || !same(jerk, got.jerk);
    } else ++c.jerks;
    if (bad && ++c.wrong <= 3) {
        std::printf("WRONG %s t=%a\n  got  %a %a %a jerk %a\n  want %a %a %a\n  words", name.c_str(), t, got.state.p, got.state.v, got.state.a,
                    got.jerk, want.p, want.v, want.a);
        if (refused) std::printf("  the library refuses it\n");
        const uint64_t *w = reinterpret_cast<const uint64_t *>(&m);
        for (size_t i = 0; i < sizeof m / 8; ++i) std::printf(" %016llx", (unsigned long long)w[i]);
        std::printf("\n");
    }
}

static double nudged(double x, int64_t steps) {
    uint64_t w = bits(x);
    if (steps < 0 && w < uint64_t(-steps)) return 0;
    w += steps;
    std::memcpy(&x, &w, 8);
    return x;
}

template <class M> static void all_times(const std::string &name, const M &m, double end, const double *knots, size_t n) {
    for (int i = 0; i < 20; ++i) compare(name + " on the way", m, end * unit());
    for (int i = 0; i < 4; ++i) compare(name + " after the end", m, end * draw(1.0001, 2));
    for (int i = 0; i < 6; ++i) compare(name + " at round times", m, std::nearbyint(end * unit() * 64) / 64);
    for (size_t i = 0; i < n; ++i)
        for (int k : {-1000, -2, -1, 0, 1, 2, 1000}) compare(name + " next to a switch", m, nudged(knots[i], k));
    for (double t : {0.0, 5e-324, 1e-310, 1e-200, 1e-30, 1e-12, 1e6, 1e14, 1e30, 1e300}) compare(name + " at tiny and huge times", m, t);
}

// Samples from a kept phase, also at its very ends.
static void from_kept(const std::string &name, const motion_move &m, double end) {
    static auto keep = find<keep_phase>(prototype, "quick_keep");
    static auto read = find<kept_sample>(prototype, "quick_kept_sample");
    count &c = counts[name + " from a kept phase"], &made = counts[name + " phases kept"];
    for (int i = 0; i < 6; ++i) {
        phase_kept k;
        double t = end * draw(0, 1.1);
        ++made.all;
        if (keep(&m, t, &k)) { ++made.slow; continue; }
        for (int h = 0; h < 12; ++h) {
            double at = h < 8 ? draw(k.from, k.until) : h < 10 ? nudged(k.until, -1 - 3 * (h - 8)) : nudged(k.from, h - 10);
            quick got;
            motion_state want;
            double jerk;
            ++c.all;
            if (read(&k, at, &got)) { ++c.slow; continue; }
            if (today_motion_move_sample()(&m, at, &want) != MOTION_OK || today_motion_move_jerk()(&m, at, &jerk) != MOTION_OK
                || !same(want.p, got.state.p) || !same(want.v, got.state.v) || !same(want.a, got.state.a) || !same(jerk, got.jerk))
                if (++c.wrong <= 3) std::printf("WRONG %s kept t=%a from %a until %a\n got %a %a %a %a\n want %a %a %a %a\n", name.c_str(), at, k.from, k.until,
                                               got.state.p, got.state.v, got.state.a, got.jerk, want.p, want.v, want.a, jerk);
        }
    }
}

static const double paces[] = {0.001, 0.002, 0.005, 0.01, 0.0078125, 0.25, 1e-6, 1. / 3};

// Both controllers get the same requests for several joints; the prototype hands the cycles that it does not answer to the library.
static void loops(const std::string &source, long cases) {
    static auto quickly = find<joints_cycle>(prototype, "quick_joints_update");
    static auto alone_quickly = find<one_cycle>(prototype, "quick_update");
    for (long i = 0; i < cases; ++i) {
        size_t n = 1 + random_() % 7;
        double pace = paces[random_() % 8];
        std::vector<motion_joint> want(n);
        for (motion_joint &q : want) q = joint(source), q.mode = random_() % 6 ? MOTION_TIME : MOTION_INDEPENDENT;
        motion_joints_head heads[2];
        std::vector<motion_joint_place> places[2];
        std::vector<motion_output> out[2];
        std::vector<phase_kept> kept(n, phase_kept{});
        for (int w = 0; w < 2; ++w) {
            places[w].resize(n), out[w].resize(n);
            if (today_motion_joints_controller_init()(&heads[w], places[w].data(), n, pace) != MOTION_OK) std::exit(1);
        }
        motion_controller single[2]{};
        motion_output told[2]{};
        phase_kept kept_one{};
        for (int w = 0; w < 2; ++w) today_motion_controller_init()(&single[w], pace);
        motion_input ask = alone(want[0]);
        count &c = counts["cycles of joints, " + source], &d = counts["cycles of one joint, " + source];
        const int cycles = 400;
        bool forget = random_() % 4 == 0;
        for (int k = 0; k < cycles; ++k) {
            if (random_() % 100 == 0) want[random_() % n].target.p = number(source, -3, 3);
            if (random_() % 150 == 0 && k) {
                double other = paces[random_() % 8];
                for (int w = 0; w < 2; ++w) today_motion_joints_controller_set_cycle()(&heads[w], places[w].data(), n, other);
            }
            if (random_() % 400 == 0 && k) {
                std::vector<motion_limits> limits(n);
                for (size_t h = 0; h < n; ++h) limits[h] = want[h].limits;
                for (int w = 0; w < 2; ++w) today_motion_joints_controller_stop()(&heads[w], places[w].data(), n, limits.data(), n, nullptr);
            }
            motion_joints_flags flags[2] = {};
            uint32_t status = today_motion_joints_controller_update()(&heads[0], places[0].data(), n, want.data(), n, nullptr, out[0].data(), n, &flags[0], nullptr), other = MOTION_OK;
            if (quickly(&heads[1], places[1].data(), n, kept.data(), n, want.data(), n, forget, out[1].data(), n, &flags[1])) {
                other = today_motion_joints_controller_update()(&heads[1], places[1].data(), n, want.data(), n, nullptr, out[1].data(), n, &flags[1], nullptr);
                // A cycle that plans, stops or fails is not one that follows; after a change of the cycle time the prototype does not count.
                bool other_kind = other != MOTION_OK || flags[1].new_calculation || heads[1].mode != 1 || places[1][0].now.passed_low || places[1][0].now.passed_high;
                if (!other_kind) ++c.slow;
                c.refused += other_kind;
            }
            ++c.all;
            bool bad = status != other || std::memcmp(&heads[0], &heads[1], sizeof heads[0]) || std::memcmp(&flags[0], &flags[1], sizeof flags[0])
                || std::memcmp(out[0].data(), out[1].data(), n * sizeof out[0][0]);
            for (size_t h = 0; h < n; ++h) bad |= std::memcmp(&places[0][h].now, &places[1][h].now, sizeof places[0][h].now) != 0;
            if (bad && ++c.wrong <= 3) std::printf("WRONG cycle %d of %zu joints, %u %u\n", k, n, status, other);
            if (status != MOTION_OK || bad) break;
            for (size_t h = 0; h < n; ++h) want[h].current = out[0][h].state;

            if (random_() % 150 == 0) ask.target.p = number(source, -3, 3);
            uint32_t one = today_motion_controller_update()(&single[0], &ask, &told[0]), two = MOTION_OK;
            if (alone_quickly(&single[1], &kept_one, &ask, &told[1])) {
                two = today_motion_controller_update()(&single[1], &ask, &told[1]);
                if (two == MOTION_OK && !told[1].new_calculation) ++d.slow; else ++d.refused;
            }
            ++d.all;
            if (one != two || std::memcmp(&single[0], &single[1], sizeof single[0]) || std::memcmp(&told[0], &told[1], sizeof told[0]))
                if (++d.wrong <= 3) std::printf("WRONG cycle %d of one joint, %u %u: %a %a %a %a / %a %a %a %a\n", k, one, two, told[0].state.p, told[0].state.v, told[0].state.a, told[0].jerk,
                    told[1].state.p, told[1].state.v, told[1].state.a, told[1].jerk);
            if (one == MOTION_OK) ask.current = told[0].state;
        }
    }
}

static void broken(motion_trajectory m, double end) {
    uint64_t *w = reinterpret_cast<uint64_t *>(&m);
    for (int i = 0; i < 40; ++i) {
        uint64_t before = w[random_() % 21], *at = &w[random_() % 21];
        uint64_t old = *at;
        *at = random_() % 3 ? *at ^ (uint64_t(1) << (random_() % 64)) : before;
        for (int k = 0; k < 3; ++k) compare("one, broken words", m, end * draw(0, 1.2));
        if (random_() % 4) *at = old;
    }
}
static void broken(motion_move m, double end) {
    uint64_t *w = reinterpret_cast<uint64_t *>(&m);
    for (int i = 0; i < 40; ++i) {
        size_t from = m.shared ? 15 : 1, many = m.shared ? 28 : 14;
        uint64_t *at = &w[from + random_() % many], before = w[from + random_() % many], old = *at;
        *at = random_() % 3 ? *at ^ (uint64_t(1) << (random_() % 64)) : before;
        for (int k = 0; k < 3; ++k) compare("group, broken words", m, end * draw(0, 1.2));
        if (random_() % 4) *at = old;
    }
}

static void summary() {
    long wrong = 0;
    for (const auto &c : counts) {
        std::printf("%-45s %10ld refused %ld, undecided %.4f%% (a %.4f v %.4f p %.4f phase %.4f), jerk alone %.4f%%, wrong %ld\n", c.first.c_str(),
                    c.second.all, c.second.refused,
                    100. * c.second.slow / c.second.all, 100. * c.second.open[0] / c.second.all,
                    100. * c.second.open[1] / c.second.all, 100. * c.second.open[2] / c.second.all, 100. * c.second.open[3] / c.second.all, 100. * c.second.jerks / c.second.all, c.second.wrong);
        wrong += c.second.wrong;
    }
    if (wrong) std::exit(1);
}

static void check(const std::string &kind, long cases) {
    if (kind == "cycles") {
        for (const char *source : {"plain", "round", "wide"}) loops(source, cases);
        return summary();
    }
    const std::string source = kind == "broken" ? "plain" : kind;
    for (long i = 0; i < cases; ++i) {
        motion_phase_list phases;
        motion_joint q = joint(source);
        motion_input in = alone(q);
        motion_trajectory one;
        double end;
        if (today_motion_plan()(&in, &one) == MOTION_OK && today_motion_duration()(&one, &end) == MOTION_OK) {
            std::string name = std::string("one, ") + jerkless[std::isinf(q.limits.j_max)];
            if (kind == "broken") broken(one, end);
            else {
                std::vector<double> knots{end};
                if (today_motion_phases()(&one, &phases) == MOTION_OK)
                    for (size_t k = 1; k < phases.count; ++k) knots.push_back(phases.phases[k].start);
                all_times(name, one, end, knots.data(), knots.size());
            }
        }
        size_t n = 2 + random_() % 6;
        std::vector<motion_joint> joints(n);
        for (motion_joint &x : joints) x = joint(source);
        std::vector<motion_move> moves(n);
        if (today_motion_plan_joints()(joints.data(), n, nullptr, moves.data(), n, nullptr, nullptr) != MOTION_OK) continue;
        for (size_t k = 0; k < n; ++k) {
            if (today_motion_move_duration()(&moves[k], &end) != MOTION_OK) continue;
            std::string name = std::string(moves[k].shared ? "group, " : "own, ") + jerkless[std::isinf(joints[k].limits.j_max)];
            if (kind == "broken") { broken(moves[k], end); continue; }
            std::vector<double> knots{end};
            if (today_motion_move_phases()(&moves[k], &phases) == MOTION_OK)
                for (size_t h = 1; h < phases.count; ++h) knots.push_back(phases.phases[h].start);
            all_times(name, moves[k], end, knots.data(), knots.size());
            from_kept(name, moves[k], end);
        }
    }
    summary();
}

// The times of samples in alternating rounds, in ns per sample. One of a kind: one joint, or `joints` that move together.
static void timed(int rounds, size_t cases, int only) {
    static auto keep = find<keep_phase>(prototype, "quick_keep");
    static auto read = find<kept_sample>(prototype, "quick_kept_sample");
    printf("%-30s %10s %10s %10s %10s %10s\n", only < 0 ? "ns, median of the rounds" : "instructions", "today", "new", "today+jerk", "new+jerk", "kept+jerk");
    for (size_t joints : {1, 7}) for (bool limited : {true, false}) for (const char *start : {"rest", "moving"}) {
        std::vector<motion_trajectory> ones;
        std::vector<motion_move> moves;
        std::vector<double> times;
        while (times.size() < cases) {
            std::vector<motion_joint> q(joints);
            for (motion_joint &x : q) {
                do x = joint("plain"); while (std::isinf(x.limits.j_max) == limited || x.control != MOTION_POSITION);
                if (!std::strcmp(start, "rest")) x.current.v = x.current.a = 0;
                x.target.v = x.target.a = 0;
            }
            double end;
            if (joints == 1) {
                motion_input in = alone(q[0]);
                motion_trajectory one;
                if (today_motion_plan()(&in, &one) != MOTION_OK || today_motion_duration()(&one, &end) != MOTION_OK) continue;
                ones.push_back(one);
            } else {
                std::vector<motion_move> plan(joints);
                if (today_motion_plan_joints()(q.data(), joints, nullptr, plan.data(), joints, nullptr, nullptr) != MOTION_OK) continue;
                if (today_motion_move_duration()(&plan[0], &end) != MOTION_OK) continue;
                moves.insert(moves.end(), plan.begin(), plan.end());
            }
            times.push_back(end * unit());
        }
        std::vector<phase_kept> kept(cases * joints);
        for (size_t i = 0; i < kept.size(); ++i) {
            motion_move m{};
            if (joints == 1) std::memcpy(reinterpret_cast<uint64_t *>(&m) + 1, &ones[i], 14 * 8); else m = moves[i];
            keep(&m, times[i / joints], &kept[i]);
        }
        std::vector<double> ns[5];
        double sum = 0;
        for (int round = -1; round < rounds; ++round) for (int way = 0; way < 5; ++way) {
            if (only >= 0 && way != only) continue;
            const int repeats = only < 0 ? 20 : 1;
            if (only >= 0) CALLGRIND_TOGGLE_COLLECT;
            motion_state s;
            quick x;
            double jerk = 0, from = now();
            for (int again = 0; again < repeats; ++again) for (size_t i = 0; i < cases; ++i) for (size_t k = 0; k < joints; ++k) {
                double t = times[i];
                if (way == 4) {
                    read(&kept[i * joints + k], t, &x);
                } else if (joints == 1) {
                    if (way % 2) ways<motion_trajectory>::quickly(&ones[i], t, way == 3, &x);
                    else ways<motion_trajectory>::sample(&ones[i], t, &s), way == 2 && ways<motion_trajectory>::jerk(&ones[i], t, &jerk);
                } else {
                    const motion_move &m = moves[i * joints + k];
                    if (way % 2) ways<motion_move>::quickly(&m, t, way == 3, &x);
                    else ways<motion_move>::sample(&m, t, &s), way == 2 && ways<motion_move>::jerk(&m, t, &jerk);
                }
                sum += way % 2 || way == 4 ? x.state.p : s.p;
            }
            if (only >= 0) CALLGRIND_TOGGLE_COLLECT;
            if (round >= 0) ns[way].push_back((now() - from) / (repeats * cases));
        }
        if (only >= 0) {
            const std::string name = std::to_string(joints) + " " + start + " " + jerkless[!limited];
            CALLGRIND_DUMP_STATS_AT(name.c_str());
            continue;
        }
        for (auto &x : ns) std::sort(x.begin(), x.end());
        std::printf("%zu %-7s %-20s %10.1f %10.1f %10.1f %10.1f %10.1f%s\n", joints, start, jerkless[!limited], ns[0][rounds / 2], ns[1][rounds / 2],
                    ns[2][rounds / 2], ns[3][rounds / 2], ns[4][rounds / 2], sum == 0.5 ? " " : "");
    }
}

// The same for cycles of 5 ms: all cycles of a motion that is followed, without the ones that plan. `forget` keeps no phase.
static void timed_cycles(int rounds, size_t cases, int only) {
    static auto quickly = find<joints_cycle>(prototype, "quick_joints_update");
    static auto alone_quickly = find<one_cycle>(prototype, "quick_update");
    printf("%-34s %10s %10s %10s\n", "ns per cycle of 5 ms", "today", "new", "forgetful");
    for (size_t n : {1, 7}) for (bool limited : {true, false}) {
        std::vector<double> ns[3];
        long slow = 0, all = 0;
        for (int round = -1; round < rounds; ++round) for (int way = 0; way < 3; ++way) {
            if ((n == 1 && way == 2) || (only >= 0 && way != only)) continue;
            random_.seed(7);
            double spent = 0;
            long cycles = 0;
            for (size_t i = 0; i < cases; ++i) {
                std::vector<motion_joint> q(n);
                for (motion_joint &x : q) {
                    do x = joint("plain"); while (std::isinf(x.limits.j_max) == limited || x.control != MOTION_POSITION);
                    x.target.v = x.target.a = 0;
                }
                motion_input in = alone(q[0]);
                std::vector<motion_joint_place> places(n);
                std::vector<phase_kept> kept(n, phase_kept{});
                std::vector<motion_output> out(n);
                motion_joints_head head;
                motion_joints_flags flags{};
                motion_controller one;
                if (n == 1) {
                    today_motion_controller_init()(&one, 0.005);
                    if (today_motion_controller_update()(&one, &in, &out[0]) != MOTION_OK) continue;
                } else {
                    today_motion_joints_controller_init()(&head, places.data(), n, 0.005);
                    if (today_motion_joints_controller_update()(&head, places.data(), n, q.data(), n, nullptr, out.data(), n, &flags, nullptr) != MOTION_OK) continue;
                }
                auto today = n == 1 ? nullptr : today_motion_joints_controller_update();
                auto today_alone = today_motion_controller_update();
                if (only >= 0) CALLGRIND_TOGGLE_COLLECT;
                double from = now();
                for (int k = 0; k < 2000; ++k) {
                    bool open = way == 0;
                    if (n == 1) {
                        in.current = out[0].state;
                        if (way) open = alone_quickly(&one, &kept[0], &in, &out[0]);
                        if (open) today_alone(&one, &in, &out[0]);
                    } else {
                        for (size_t h = 0; h < n; ++h) q[h].current = out[h].state;
                        if (way) open = quickly(&head, places.data(), n, kept.data(), n, q.data(), n, way == 2, out.data(), n, &flags);
                        if (open) today(&head, places.data(), n, q.data(), n, nullptr, out.data(), n, &flags, nullptr);
                    }
                    ++cycles, slow += way && open, all += way != 0;
                    if (n == 1 ? out[0].finished : flags.finished) break;
                }
                spent += now() - from;
                if (only >= 0) CALLGRIND_TOGGLE_COLLECT;
            }
            if (round >= 0) ns[way].push_back(spent / cycles);
            const std::string name = "cycles " + std::to_string(cycles) + " " + std::to_string(n) + " " + jerkless[!limited];
            if (only >= 0) CALLGRIND_DUMP_STATS_AT(name.c_str());
        }
        if (only >= 0) continue;
        for (auto &x : ns) std::sort(x.begin(), x.end());
        std::printf("%zu %-32s %10.1f %10.1f %10.1f   cycles for today's way: %ld of %ld\n", n, jerkless[!limited], ns[0][rounds / 2], ns[1][rounds / 2],
                    n == 1 ? 0. : ns[2][rounds / 2], slow, all);
    }
}

// A line of the file: what the answer was wrong for, one or move, the time (or, after `kept`, that of the phase and that of the sample),
// the wrong state and jerk, the right ones or four times `refuse`, and the words of the motion, all numbers as their bits. The library has
// to give the right answer, and the prototype that one or none.
static void cases(const char *file) {
    static auto keep = find<keep_phase>(prototype, "quick_keep");
    static auto read = find<kept_sample>(prototype, "quick_kept_sample");
    std::FILE *in = std::fopen(file, "r");
    if (!in) std::exit(1);
    char why[64], kind[16];
    long missed = 0;
    auto word = [&] { unsigned long long w = 0; if (std::fscanf(in, "%llx", &w) != 1) std::exit(1); return uint64_t(w); };
    auto number_of = [](uint64_t w) { double d; std::memcpy(&d, &w, 8); return d; };
    while (std::fscanf(in, "%63s %15s", why, kind) == 2) {
        double at = number_of(word()), t = number_of(word());
        uint64_t wrong[4];
        for (uint64_t &w : wrong) w = word();
        bool refuses = false;
        uint64_t due[4];
        for (uint64_t &w : due) {
            char text[32];
            if (std::fscanf(in, "%31s", text) != 1) std::exit(1);
            refuses = !std::strcmp(text, "refuse"), w = std::strtoull(text, nullptr, 16);
        }
        motion_trajectory one;
        motion_move move;
        const bool alone_ = !std::strcmp(kind, "one");
        uint64_t *words = alone_ ? reinterpret_cast<uint64_t *>(&one) : reinterpret_cast<uint64_t *>(&move);
        for (size_t i = 0; i < (alone_ ? sizeof one : sizeof move) / 8; ++i) words[i] = word();
        motion_state want{};
        double jerk = 0;
        bool right = alone_ ? today_motion_sample()(&one, t, &want) == MOTION_OK && today_motion_jerk()(&one, t, &jerk) == MOTION_OK
                            : today_motion_move_sample()(&move, t, &want) == MOTION_OK && today_motion_move_jerk()(&move, t, &jerk) == MOTION_OK;
        quick got;
        phase_kept k;
        uint32_t how = !std::strcmp(kind, "kept") ? keep(&move, at, &k) || read(&k, t, &got)
                     : alone_ ? ways<motion_trajectory>::quickly(&one, t, 1, &got) : ways<motion_move>::quickly(&move, t, 1, &got);
        bool same_ = right && same(want.p, got.state.p) && same(want.v, got.state.v) && same(want.a, got.state.a) && same(jerk, got.jerk);
        const uint64_t now_[4] = {bits(want.p), bits(want.v), bits(want.a), bits(jerk)};
        // The library agrees with the file, and the wrong answer is one: otherwise the case tests nothing.
        bool still = right != refuses && (!right || (!std::memcmp(now_, due, sizeof due) && std::memcmp(now_, wrong, sizeof wrong)));
        const char *verdict = !still ? "no case" : how ? "refused" : same_ ? "right" : "missed";
        std::printf("%-28s %-5s %s\n", why, kind, verdict);
        missed += !still || (!how && !same_);
    }
    std::fclose(in);
    if (missed) std::exit(1);
}

int main(int argc, char **argv) {
    if (argc < 7) return 2;
    library = dlopen(argv[1], RTLD_NOW | RTLD_LOCAL), prototype = dlopen(argv[2], RTLD_NOW | RTLD_LOCAL);
    if (!library || !prototype) return std::fprintf(stderr, "%s\n", dlerror()), 1;
    random_.seed(std::strtoull(argv[6], nullptr, 10));
    if (std::string(argv[3]) == "check") check(argv[4], std::atol(argv[5]));
    else if (std::string(argv[3]) == "cases") cases(argv[4]);
    else if (std::string(argv[3]) == "count") timed(0, std::atol(argv[5]), std::atoi(argv[4])), timed_cycles(0, std::max(2l, std::atol(argv[5]) / 20), std::atoi(argv[4]));
    else timed(std::atoi(argv[4]), std::atol(argv[5]), -1), timed_cycles(std::atoi(argv[4]), std::max(2l, std::atol(argv[5]) / 20), -1);
}
