// Compares the samples and cycles of tests/programs/quick_sample bit for bit with the library, and times both in one process. What it
// leaves open is asked of the library, in the times and the counts too.
//     quick_speed LIBRARY PROTOTYPE check KIND CASES SEED      KIND: plain, round, wide, broken or cycles
//     quick_speed LIBRARY PROTOTYPE time ROUNDS CASES SEED
//     quick_speed LIBRARY PROTOTYPE count WAY CASES SEED       for callgrind with --collect-atstart=no: WAY 0 is today's
//     quick_speed LIBRARY PROTOTYPE cases FILE 0 0
// `check` prints one line per kind of motion and time: samples, those left open, those of which only the jerk is, wrong ones. It fails
// for a wrong one, for a kind that nothing was compared of, and where more is left open than `allowed` says.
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
#include <xmmintrin.h>
#include <valgrind/callgrind.h>
#include "motion_controller.h"
#include "motion_joints_controller.h"
#include "motion_queries.h"

// A phase of a motion that a caller keeps: tests/programs/quick_sample/src/kept.rt.
struct phase_kept { double from, until, numbers[12]; uint64_t ended, walks; };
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
    if (kind == "whole") return std::nearbyint(x);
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
        // Whole numbers: speed control often comes to rest at exactly a float then.
        if (kind == "whole") v = 3, a = 1 + random_() % 3, j = 1 + random_() % 3;
        q = motion_joint{};
        q.mode = MOTION_TIME, q.control = random_() % 4 && kind != "whole" ? MOTION_POSITION : MOTION_VELOCITY;
        q.limits.v_max = v, q.limits.a_max = a, q.limits.j_max = random_() % 3 ? j : INFINITY;
        double way = kind == "wide" ? v * std::pow(10, draw(-3, 3)) : 3;
        q.current.p = number(kind, -way, way), q.target.p = number(kind, -way, way);
        int start = random_() % 4;
        if (start) {
            q.current.v = kind == "whole" ? number(kind, -3, 3) : number(kind, -1, 1) * 0.8 * v;
            if (std::isfinite(q.limits.j_max) && kind != "whole") q.current.a = number(kind, -1, 1) * 0.8 * a;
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

struct count { long all = 0, slow = 0, jerks = 0, wrong = 0, refused = 0, open[8] = {}; };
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
    if (how) {
        if (!got.open) {
            // Only the jerk is left open: the state is an answer.
            const bool wrong = ways<M>::sample(&m, t, &want) != MOTION_OK || !same(want.p, got.state.p) || !same(want.v, got.state.v) || !same(want.a, got.state.a);
            ++c.jerks;
            if (wrong && ++c.wrong <= 3) std::printf("WRONG state beside an open jerk: %s t=%a\n", name.c_str(), t);
            return;
        }
        // The library refuses most of what is left open for its words.
        if (ways<M>::sample(&m, t, &want) != MOTION_OK) { ++c.refused; return; }
        ++c.slow;
        for (int i = 0; i < 8; ++i) c.open[i] += got.open >> i & 1;
        return;
    }
    bool refused = ways<M>::sample(&m, t, &want) != MOTION_OK, bad = refused || !same(want.p, got.state.p) || !same(want.v, got.state.v)
        || !same(want.a, got.state.a);
    double jerk;
    bad |= !got.jerk_known || ways<M>::jerk(&m, t, &jerk) != MOTION_OK || !same(jerk, got.jerk);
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
    // The steps after 0 are among the tiny times.
    for (size_t i = 0; i < n; ++i) if (knots[i] > 0)
        for (int k : {-1000, -2, -1, 0, 1, 2, 1000}) compare(name + " next to a switch", m, nudged(knots[i], k));
    for (double t : {0.0, 5e-324, 1e-310, 1e-200, 1e-30, 1e-12, 1e6, 1e14, 1e30, 1e300}) compare(name + " at tiny and huge times", m, t);
}

// Samples soon after a way back: what is left of the time is what three floats leave, and often a short number but for the last of them.
static void after_way_back(const std::string &name, const motion_move &m) {
    if (!m.lead) return;
    double d1, d2;
    std::memcpy(&d1, &m.way[4], 8), std::memcpy(&d2, &m.way[5], 8);
    for (int i = 1; i <= 8; ++i) {
        for (double from : {d1, d2, d1 + d2}) if (from + i / 64. > d1 + d2) compare(name + " after a way back", m, from + i / 64.);
        compare(name + " after a way back", m, (d1 + d2) * (1 + std::exp2(-draw(0, 50))));
    }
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
static long settled = 0, settled_joints = 0;  // cycles at rest

// Whether the prototype takes the words of a motion at all.
static bool within(const motion_move &m, double t) {
    static auto f = find<move_sample>(prototype, "quick_move_sample");
    quick x{};
    f(&m, t, 1, &x);
    return x.open < 16;
}

// Whether the cycle time changed under the motion of a joint: then the prototype does not count.
static bool passed(const std::vector<motion_joint_place> &places) {
    for (const motion_joint_place &x : places) if (x.now.passed_low || x.now.passed_high) return true;
    return false;
}

static void loops(const std::string &source, long cases) {
    static auto quickly = find<joints_cycle>(prototype, "quick_joints_update");
    static auto alone_quickly = find<one_cycle>(prototype, "quick_update");
    for (long i = 0; i < cases; ++i) {
        size_t n = 1 + random_() % 7;
        double pace = source == "whole" ? 1 : paces[random_() % 8];
        std::vector<motion_joint> want(n);
        for (motion_joint &q : want) q = joint(source), q.mode = random_() % 6 ? MOTION_TIME : MOTION_INDEPENDENT;
        if (source == "whole" && random_() % 2) for (motion_joint &q : want) q.mode = MOTION_LINE, q.limits = want[0].limits;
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
        long at_rest = 0, all_at_rest = 0;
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
            const std::vector<phase_kept> before_all = kept;
            const uint32_t left_all = quickly(&heads[1], places[1].data(), n, kept.data(), n, want.data(), n, forget, out[1].data(), n, &flags[1]);
            if (left_all) {
                other = today_motion_joints_controller_update()(&heads[1], places[1].data(), n, want.data(), n, nullptr, out[1].data(), n, &flags[1], nullptr);
                // A cycle that plans, stops or fails is not one that follows.
                bool other_kind = other != MOTION_OK || flags[1].new_calculation || heads[1].mode != 1 || passed(places[1]);
                if (!other_kind) ++c.slow;
                c.refused += other_kind;
            }
            ++c.all;
            bool bad = status != other || std::memcmp(&heads[0], &heads[1], sizeof heads[0]) || std::memcmp(&flags[0], &flags[1], sizeof flags[0])
                || std::memcmp(out[0].data(), out[1].data(), n * sizeof out[0][0]);
            for (size_t h = 0; h < n; ++h) bad |= std::memcmp(&places[0][h].now, &places[1][h].now, sizeof places[0][h].now) != 0;
            if (bad && ++c.wrong <= 3) std::printf("WRONG cycle %d of %zu joints, %u %u\n", k, n, status, other);
            if (status != MOTION_OK || bad) break;
            bool all_rest = flags[0].finished && !flags[0].new_calculation && !forget;
            for (const motion_output &x : out[0]) all_rest &= x.finished && x.state.v == 0 && x.state.a == 0;
            all_at_rest = all_rest ? all_at_rest + 1 : 0;
            all_rest &= heads[1].mode == 1 && !passed(places[1]);
            for (size_t h = 0; h < n && all_rest; ++h) all_rest &= within(places[1][h].now.motion, out[0][h].time);
            if (all_rest && all_at_rest > 2) {
                bool walked = left_all;
                for (size_t h = 0; h < n; ++h) walked |= before_all[h].walks != kept[h].walks;
                ++settled_joints;
                if (walked && ++c.wrong <= 3) std::printf("WRONG: joints at rest walked again in cycle %d\n", k);
            }
            for (size_t h = 0; h < n; ++h) want[h].current = out[0][h].state;

            if (random_() % 150 == 0) ask.target.p = number(source, -3, 3);
            uint32_t one = today_motion_controller_update()(&single[0], &ask, &told[0]), two = MOTION_OK;
            const phase_kept before = kept_one;
            const uint32_t left = alone_quickly(&single[1], &kept_one, &ask, &told[1]);
            if (left) {
                two = today_motion_controller_update()(&single[1], &ask, &told[1]);
                if (two == MOTION_OK && !told[1].new_calculation) ++d.slow; else ++d.refused;
            }
            const bool rests = one == MOTION_OK && !told[0].new_calculation && told[0].finished && told[0].state.v == 0 && told[0].state.a == 0;
            at_rest = rests ? at_rest + 1 : 0;
            if (at_rest > 2 && within(single[1].motion, told[0].time) && (++settled, left || before.walks != kept_one.walks) && ++d.wrong <= 3)
                std::printf("WRONG: a motion at rest walked again in cycle %d\n", k);
            ++d.all;
            if (one != two || std::memcmp(&single[0], &single[1], sizeof single[0]) || std::memcmp(&told[0], &told[1], sizeof told[0]))
                if (++d.wrong <= 3) std::printf("WRONG cycle %d of one joint, %u %u: %a %a %a %a / %a %a %a %a\n", k, one, two, told[0].state.p, told[0].state.v, told[0].state.a, told[0].jerk,
                    told[1].state.p, told[1].state.v, told[1].state.a, told[1].jerk);
            if (one == MOTION_OK) ask.current = told[0].state;
        }
    }
}

// A word at an end of a range, or one of a motion with a bit changed or from another place.
static uint64_t damaged(uint64_t old, uint64_t other) {
    static const uint64_t ends[] = {0, 1, 2, 3, 0x000fffffffffffff, 0x0010000000000000, 0x3cb0000000000000, 0x3ff0000000000000, 0x3ff0000000000001,
                                    0x4620000000000000, 0x4630000000000000, 0x7fdfffffffffffff, 0x7fefffffffffffff, 0x7ff0000000000000, 0x7ff8000000000000};
    switch (random_() % 4) {
        case 0: return other;
        case 1: return ends[random_() % (sizeof ends / 8)] | random_() << 63;
        default: return old ^ uint64_t(1) << (random_() % 64);
    }
}

static void broken(motion_trajectory m, double end) {
    uint64_t *w = reinterpret_cast<uint64_t *>(&m);
    for (int i = 0; i < 40; ++i) {
        uint64_t before = w[random_() % 21], *at = &w[random_() % 21];
        uint64_t old = *at;
        *at = damaged(old, before);
        for (int k = 0; k < 3; ++k) compare("one, broken words", m, end * draw(0, 1.2));
        if (random_() % 4) *at = old;
    }
}
static void broken(motion_move m, double end) {
    uint64_t *w = reinterpret_cast<uint64_t *>(&m);
    for (int i = 0; i < 40; ++i) {
        size_t from = m.shared ? 15 : 1, many = m.shared ? 27 : 14;
        uint64_t *at = &w[from + random_() % many], before = w[from + random_() % many], old = *at;
        *at = damaged(old, before);
        for (int k = 0; k < 3; ++k) compare("group, broken words", m, end * draw(0, 1.2));
        if (random_() % 4) *at = old;
    }
}

// The largest part, in percent, of the samples and cycles of a kind that may be left open.
static double allowed(const std::string &name) {
    auto has = [&](const char *part) { return name.find(part) != name.npos; };
    if (has("broken") || has("tiny and huge")) return 100;  // most of them are no motion, or states below any bound
    if (has("next to a switch")) return 20;
    if (has("phases kept")) return 25;
    if (has("cycles") || has("after a way back")) return 15;
    if (has("from a kept phase")) return 5;
    return 1;
}

static void summary(const std::vector<std::string> &kinds) {
    bool failed = false;
    for (const auto &c : counts) {
        const count &x = c.second;
        const double part = 100. / std::max(1L, x.all);
        const bool often = part * (x.slow + x.jerks) > allowed(c.first) && x.slow + x.jerks > 5;
        std::printf("%-45s %10ld refused %ld, open %.4f%% (a %.4f v %.4f p %.4f phase %.4f words %.4f scale %.4f range %.4f), jerk alone %.4f%%, wrong %ld%s\n",
                    c.first.c_str(), x.all, x.refused, part * x.slow, part * x.open[0], part * x.open[1], part * x.open[2], part * x.open[3], part * x.open[4],
                    part * x.open[5], part * x.open[6], part * x.jerks, x.wrong, often ? "  TOO OFTEN" : "");
        failed |= x.wrong || often;
    }
    for (const std::string &kind : kinds) {
        long compared = 0;
        for (const auto &c : counts) if (c.first.find(kind) != c.first.npos) compared += c.second.all - c.second.slow - c.second.jerks - c.second.refused;
        if (compared < 100) std::printf("only %ld answers were compared of: %s\n", compared, kind.c_str()), failed = true;
    }
    if (failed) std::exit(1);
}

static void check(const std::string &kind, long cases) {
    if (kind == "cycles") {
        for (const char *source : {"plain", "round", "wide", "whole"}) loops(source, cases);
        if (settled < 100 || settled_joints < 100) std::printf("only %ld and %ld cycles at rest\n", settled, settled_joints), std::exit(1);
        return summary({"cycles of joints, plain", "cycles of joints, round", "cycles of joints, wide", "cycles of joints, whole",
                        "cycles of one joint, plain", "cycles of one joint, round", "cycles of one joint, wide", "cycles of one joint, whole"});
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
        for (motion_joint &x : joints) {
            x = joint(source);
            // Often too fast at the start: then a way back comes first.
            if (random_() % 4 == 0 && std::fabs(x.target.v) < 0.25 * x.limits.v_max) x.limits.v_max *= random_() % 2 ? 0.5 : 0.25;
        }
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
            after_way_back(name, moves[k]);
            from_kept(name, moves[k], end);
        }
    }
    if (kind == "broken") return summary({"one, broken words", "group, broken words"});
    std::vector<std::string> kinds;
    for (const char *what : {"one, jerk limit", "one, no jerk limit", "group, jerk limit", "group, no jerk limit"})
        for (const char *when : {" on the way", " after the end", " at round times", " next to a switch"}) kinds.push_back(std::string(what) + when);
    for (const char *what : {"group, jerk limit", "group, no jerk limit"}) for (const char *when : {" from a kept phase", " after a way back"}) kinds.push_back(std::string(what) + when);
    summary(kinds);
}

// The times of samples in alternating rounds, in ns per sample. One of a kind: one joint, or `joints` that move together.
static void timed(int rounds, size_t cases, int only) {
    static auto keep = find<keep_phase>(prototype, "quick_keep");
    static auto read = find<kept_sample>(prototype, "quick_kept_sample");
    printf("%-30s %10s %10s %10s %10s %10s\n", only < 0 ? "ns, median of the rounds" : "instructions", "library", "new", "library+jerk", "new+jerk", "kept+jerk");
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
        std::vector<char> no_phase(cases * joints);
        long asked = 0;
        for (size_t i = 0; i < kept.size(); ++i) {
            motion_move m{};
            if (joints == 1) std::memcpy(reinterpret_cast<uint64_t *>(&m) + 1, &ones[i], 14 * 8); else m = moves[i];
            no_phase[i] = keep(&m, times[i / joints], &kept[i]) != 0;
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
                const bool jerky = way >= 2;
                bool left = way == 0 || way == 2;
                if (way == 4) left = no_phase[i * joints + k] || read(&kept[i * joints + k], t, &x);
                else if (!left) left = joints == 1 ? ways<motion_trajectory>::quickly(&ones[i], t, jerky, &x) : ways<motion_move>::quickly(&moves[i * joints + k], t, jerky, &x);
                asked += left && way != 0 && way != 2;
                if (!left) {
                    sum += x.state.p;
                    continue;
                }
                if (joints == 1) {
                    ways<motion_trajectory>::sample(&ones[i], t, &s), jerky && ways<motion_trajectory>::jerk(&ones[i], t, &jerk);
                } else {
                    const motion_move &m = moves[i * joints + k];
                    ways<motion_move>::sample(&m, t, &s), jerky && ways<motion_move>::jerk(&m, t, &jerk);
                }
                sum += s.p;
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
        std::printf("%zu %-7s %-20s %10.1f %10.1f %10.1f %10.1f %10.1f   samples asked of the library: %ld%s\n", joints, start, jerkless[!limited], ns[0][rounds / 2], ns[1][rounds / 2],
                    ns[2][rounds / 2], ns[3][rounds / 2], ns[4][rounds / 2], asked, sum == 0.5 ? " " : "");
    }
}

// The same for cycles of 5 ms: all cycles of a motion that is followed, without the ones that plan. `forget` keeps no phase.
static void timed_cycles(int rounds, size_t cases, int only) {
    static auto quickly = find<joints_cycle>(prototype, "quick_joints_update");
    static auto alone_quickly = find<one_cycle>(prototype, "quick_update");
    printf("%-34s %10s %10s %10s\n", "ns per cycle of 5 ms", "library", "new", "forgetful");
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
        std::printf("%zu %-32s %10.1f %10.1f %10.1f   cycles asked of the library: %ld of %ld\n", n, jerkless[!limited], ns[0][rounds / 2], ns[1][rounds / 2],
                    n == 1 ? 0. : ns[2][rounds / 2], slow, all);
    }
}

// The reasons in `open`, by their bits.
static const char *const reasons[] = {"acceleration", "speed", "place", "phase", "words", "scale", "range", "settings"};

// A line of the file: the reason for which the prototype has to leave the call open, or `right` where it has to answer; one or move, the
// time (after `kept`, that of the phase and that of the sample), a wrong state and jerk, the right ones or four times `refuse`, and
// the words of the motion, all numbers as their bits. The library has to give the right answer.
static long cases(const char *file) {
    static auto keep = find<keep_phase>(prototype, "quick_keep");
    static auto read = find<kept_sample>(prototype, "quick_kept_sample");
    std::FILE *in = std::fopen(file, "r");
    if (!in) std::exit(1);
    char due_to[64], kind[16];
    long failed = 0, all = 0;
    auto word = [&] { unsigned long long w = 0; if (std::fscanf(in, "%llx", &w) != 1) std::exit(1); return uint64_t(w); };
    auto number_of = [](uint64_t w) { double d; std::memcpy(&d, &w, 8); return d; };
    while (std::fscanf(in, "%63s %15s", due_to, kind) == 2) {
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
        const uint64_t now_[4] = {bits(want.p), bits(want.v), bits(want.a), bits(jerk)};
        // The library agrees with the file, and the wrong answer is one: otherwise the case tests nothing.
        bool still = right != refuses && (!right || (!std::memcmp(now_, due, sizeof due) && std::memcmp(now_, wrong, sizeof wrong)));
        quick got{};
        phase_kept k;
        uint32_t left = !std::strcmp(kind, "kept") ? keep(&move, at, &k) || read(&k, t, &got)
                      : alone_ ? ways<motion_trajectory>::quickly(&one, t, 1, &got) : ways<motion_move>::quickly(&move, t, 1, &got);
        std::string verdict;
        if (!still) verdict = "no case";
        else if (!left) verdict = right && same(want.p, got.state.p) && same(want.v, got.state.v) && same(want.a, got.state.a) && same(jerk, got.jerk) ? "right" : "missed";
        else for (int i = 0; i < 8; ++i) if (got.open >> i & 1) verdict += (verdict.empty() ? "" : "+") + std::string(reasons[i]);
        const bool good = verdict == due_to;
        std::printf("%-6s %s%s\n", kind, verdict.c_str(), good ? "" : (std::string(", and it has to be ") + due_to).c_str());
        failed += !good, ++all;
    }
    std::fclose(in);
    if (!all) std::printf("no case in %s\n", file);
    return failed + !all;
}

// Speed control from -1 to 0 comes to rest at 1 exactly, by a sum of sixths. Every cycle is compared with a controller of the library.
static long rests() {
    static auto one_update = find<one_cycle>(prototype, "quick_update");
    static auto update = find<joints_cycle>(prototype, "quick_joints_update");
    long failed = 0;
    motion_joint q{};
    q.control = MOTION_VELOCITY, q.current.p = 2, q.current.v = -1, q.limits.v_max = q.limits.a_max = q.limits.j_max = 1;
    motion_input ask = alone(q);
    motion_controller one[2]{};
    motion_output told[2]{};
    phase_kept kept{};
    for (motion_controller &x : one) today_motion_controller_init()(&x, 1);
    uint64_t walks = 0;
    for (int k = 0; k < 20; ++k) {
        const uint32_t left = one_update(&one[1], &kept, &ask, &told[1]);
        if (left && today_motion_controller_update()(&one[1], &ask, &told[1]) != MOTION_OK) std::exit(1);
        if (today_motion_controller_update()(&one[0], &ask, &told[0]) != MOTION_OK) std::exit(1);
        failed += std::memcmp(&told[0], &told[1], sizeof told[0]) != 0;
        if (k > 5) failed += left || walks != kept.walks || told[1].state.p != 1;
        walks = kept.walks, ask.current = told[0].state;
    }
    std::printf("one joint at rest: %s\n", failed ? "WRONG" : "no walk");
    // By themselves, together, and together with six that go a third of the way of the first, with a jerk limit and without: the
    // places of the first and of the others.
    static const struct { const char *name; double first, others; } ways[] = {
        {"by themselves", 1, 1}, {"together", 1, 1}, {"at a third", -4, 0},
        {"by themselves without a jerk limit", 1.5, 1.5}, {"together without a jerk limit", 1.5, 1.5}, {"at a third without a jerk limit", -2.5, 0.5},
    };
    for (int way = 0; way < 6; ++way) {
        std::vector<motion_joint> joints(7, q);
        for (size_t h = 0; h < 7; ++h) {
            motion_joint &x = joints[h];
            x.mode = way % 3 ? MOTION_LINE : MOTION_INDEPENDENT;
            if (way % 3 == 2 && h == 0) x.current.v = -3;
            if (way % 3 == 2) x.limits.v_max = 3;
            if (way > 2) x.limits.j_max = HUGE_VAL;
        }
        std::vector<motion_joint_place> places[2];
        std::vector<motion_output> out[2];
        std::vector<phase_kept> all(7, phase_kept{});
        motion_joints_head heads[2] = {};
        motion_joints_flags flags[2] = {};
        for (int w = 0; w < 2; ++w) places[w].resize(7), out[w].resize(7), today_motion_joints_controller_init()(&heads[w], places[w].data(), 7, 1);
        auto today = [&](int w) {
            if (today_motion_joints_controller_update()(&heads[w], places[w].data(), 7, joints.data(), 7, nullptr, out[w].data(), 7, &flags[w], nullptr) != MOTION_OK) std::exit(1);
        };
        long bad = 0;
        for (int k = 0; k < 20; ++k) {
            const std::vector<phase_kept> last = all;
            const uint32_t left = update(&heads[1], places[1].data(), 7, all.data(), 7, joints.data(), 7, 0, out[1].data(), 7, &flags[1]);
            if (left) today(1);
            today(0);
            bad += std::memcmp(out[0].data(), out[1].data(), 7 * sizeof out[0][0]) != 0 || std::memcmp(&flags[0], &flags[1], sizeof flags[0]) != 0;
            for (size_t h = 0; h < 7; ++h) {
                if (k > 7) bad += left || last[h].walks != all[h].walks || !out[1][h].finished || out[1][h].state.p != (h ? ways[way].others : ways[way].first);
                joints[h].current = out[0][h].state;
            }
        }
        std::printf("seven joints at rest %s: %s\n", ways[way].name, bad ? "WRONG" : "no walk");
        failed += bad;
    }
    return failed;
}

// A controller whose memory nobody planned, long after the end of its motion in a group: the prototype takes neither a hold of less
// than no time nor a position that the motion does not have.
static long forged() {
    static auto one_update = find<one_cycle>(prototype, "quick_update");
    static const struct { const char *name; double from, level, p0, current; bool motion; } all[] = {
        {"a hold of -3 seconds", 0, 2, 0, 1, false},
        {"a hold of -2^-100 seconds", 0x1p-100, 0.5, 0, 1, false},
        {"a hold of 2^-100 seconds", -0x1p-100, 0.5, 0, 1, true},
        {"a hold of no time", 0, 0.5, 0, 1, true},
        {"another position", 0, 0.5, 0.875, 5, true},
    };
    long failed = 0;
    for (const auto &c : all) {
        motion_move move{};
        move.shared = 1;
        // The words of a group follow the 14 of a motion of one joint: kind 1, then the numbers in the order of `Shared`.
        uint64_t *w = &move.words[14];
        w[0] = 1;
        w[1] = w[2] = w[25] = w[26] = bits(1), w[3] = bits(c.p0), w[10] = bits(c.level), w[22] = bits(c.from);
        motion_controller today[2]{};
        for (motion_controller &x : today) x.mode = 1, x.cycle = 1, x.count = 2, x.current.p = c.current, x.motion = move;
        motion_input ask{};
        ask.current.p = c.current;
        motion_output told[2]{};
        const uint32_t want = today_motion_controller_update()(&today[0], &ask, &told[0]);
        bool bad = (want == MOTION_OK && !told[0].new_calculation) != c.motion;
        phase_kept kept{};
        const uint32_t left = one_update(&today[1], &kept, &ask, &told[1]);
        bad |= left != !c.motion || (!left && (std::memcmp(&told[0], &told[1], sizeof told[0]) || std::memcmp(&today[0], &today[1], sizeof today[0])));
        std::printf("memory that nobody planned, %s: library %u, prototype %s, %s\n", c.name, want, left ? "refuses" : "answers", bad ? "WRONG" : "right");
        failed += bad;
    }
    return failed;
}

// Cycle 36 of 1 / 3 seconds, soon after a way back of which the first part lasts 2^-57 seconds: the acceleration is less than a float by
// less than 2^-100 of it. The state of the library's own cycle is the right one.
static long cycle_after_way_back() {
    static auto one_update = find<one_cycle>(prototype, "quick_update");
    static const uint64_t words[33] = {
        0, 0x40afefe6989683ab, 0x4059000000000000, 0xc09fef5922fde5b9, 0xbfe0000000000000, 0x4013ffffffffffff, 0, 0xbfb47ae147ae147c, 0xc004000000000000, 0x3ff0000000000000,
        1, 0x400c48c6001f0abe, 0x4014000000000000, 0, 0x4010199999999999, 1, 0x4014000000000000, 0x4014000000000000, 0x40317fffffffffff, 0x401ce66666666666,
        0xc09fef5922fde5b9, 0xbfe0000000000000, 0x4013ffffffffffff, 0xbfb47ae147ae147c, 0xc004000000000000, 0x3ff0000000000000, 0x3ff0000000000000,
        0xc09a69ecdfac5515, 0xc04db9111bfd44f1, 0x4013ffffffffffff, 0x4059000000000000, 0x3c647ae147ae147a, 0x4027940daffdd0c0,
    };
    motion_controller today[2]{};
    for (motion_controller &x : today) {
        x.mode = 1, x.cycle = 1. / 3, x.count = 35, x.motion.shared = 1, x.motion.lead = 1;
        std::memcpy(&x.motion.words[14], words, 27 * 8), std::memcpy(x.motion.way, words + 27, 6 * 8);
    }
    motion_input ask{};
    motion_output told[2]{};
    if (today_motion_controller_update()(&today[0], &ask, &told[0]) != MOTION_OK) return std::printf("the cycle after a way back is no case\n"), 1;
    phase_kept kept{};
    const uint32_t left = one_update(&today[1], &kept, &ask, &told[1]);
    const bool bad = told[0].state.a != 0x1.6aac5f92c5923p+0 || (!left && std::memcmp(&told[0], &told[1], sizeof told[0]) != 0);
    std::printf("a cycle after a way back: %s\n", bad ? "WRONG" : left ? "refused" : "right");
    return bad;
}

// Every call of the prototype leaves a thread with other floating-point settings to the library, which refuses it.
static long settings() {
    motion_move move{};
    const double words[] = {0, 1, 1. / 3, 0, 0, 0, 0, 1, 0, 2, 1};
    std::memcpy(reinterpret_cast<uint64_t *>(&move) + 1, words, sizeof words);
    motion_trajectory one{};
    std::memcpy(&one, words, sizeof words);
    motion_controller controller{};
    today_motion_controller_init()(&controller, 0.01);
    motion_input ask{};
    ask.target.p = 1, ask.limits.v_max = ask.limits.a_max = ask.limits.j_max = 1;
    motion_output told{};
    if (today_motion_controller_update()(&controller, &ask, &told) != MOTION_OK) std::exit(1);
    ask.current = told.state;
    motion_joint joint{};
    joint.target = ask.target, joint.limits = ask.limits;
    motion_joints_head head{};
    motion_joint_place place{};
    motion_joints_flags flags{};
    motion_output out{};
    if (today_motion_joints_controller_init()(&head, &place, 1, 0.01) != MOTION_OK
        || today_motion_joints_controller_update()(&head, &place, 1, &joint, 1, nullptr, &out, 1, &flags, nullptr) != MOTION_OK) std::exit(1);
    joint.current = out.state;
    static auto keep = find<keep_phase>(prototype, "quick_keep");
    static auto read = find<kept_sample>(prototype, "quick_kept_sample");
    static auto one_update = find<one_cycle>(prototype, "quick_update");
    static auto update = find<joints_cycle>(prototype, "quick_joints_update");
    long failed = 0;
    phase_kept phase{};
    if (keep(&move, 0.3, &phase)) ++failed;
    const unsigned usual = _mm_getcsr();
    const std::pair<const char *, unsigned> all[] = {{"usual", 0}, {"up", 0x4000}, {"down", 0x2000}, {"toward zero", 0x6000}, {"flush to zero", 0x8000}, {"denormals are zero", 0x0040}};
    for (const auto &other : all) {
        const bool changed = other.second != 0;
        quick got[4]{};
        phase_kept fresh{}, kept[2]{};
        motion_controller c = controller;
        motion_joints_head h = head;
        motion_joint_place p = place;
        motion_state state;
        _mm_setcsr(usual | other.second);
        uint32_t left[] = {ways<motion_trajectory>::quickly(&one, 0, 1, &got[0]), ways<motion_trajectory>::quickly(&one, 0.5, 0, &got[1]),
                           ways<motion_move>::quickly(&move, 0, 1, &got[2]), ways<motion_move>::quickly(&move, 0.5, 0, &got[3]),
                           keep(&move, 0.3, &fresh), read(&phase, 0.7, &got[0]), one_update(&c, &kept[0], &ask, &told),
                           update(&h, &p, 1, &kept[1], 1, &joint, 1, 0, &out, 1, &flags)};
        uint32_t library_says = ways<motion_move>::sample(&move, 0.5, &state);
        _mm_setcsr(usual);
        bool good = (library_says == MOTION_FLOAT_SETTINGS) == changed;
        for (uint32_t x : left) good &= x == changed;
        for (int i = 1; i < 4 && changed; ++i) good &= got[i].open == 128;
        std::printf("settings: %s, %s\n", other.first, good ? changed ? "left to the library" : "answered" : "WRONG");
        failed += !good;
    }
    return failed;
}

int main(int argc, char **argv) {
    if (argc < 7) return 2;
    library = dlopen(argv[1], RTLD_NOW | RTLD_LOCAL), prototype = dlopen(argv[2], RTLD_NOW | RTLD_LOCAL);
    if (!library || !prototype) return std::fprintf(stderr, "%s\n", dlerror()), 1;
    random_.seed(std::strtoull(argv[6], nullptr, 10));
    if (std::string(argv[3]) == "check") check(argv[4], std::atol(argv[5]));
    else if (std::string(argv[3]) == "cases") return cases(argv[4]) + rests() + forged() + cycle_after_way_back() + settings() != 0;
    else if (std::string(argv[3]) == "count") timed(0, std::atol(argv[5]), std::atoi(argv[4])), timed_cycles(0, std::max(2l, std::atol(argv[5]) / 20), std::atoi(argv[4]));
    else timed(std::atoi(argv[4]), std::atol(argv[5]), -1), timed_cycles(std::atoi(argv[4]), std::max(2l, std::atol(argv[5]) / 20), -1);
}
