// Compares the unproved samples of rattle/quick_sample bit for bit with the library, and times both in one process.
//     quick_speed LIBRARY PROTOTYPE check KIND CASES SEED      KIND: plain, round, wide or broken
//     quick_speed LIBRARY PROTOTYPE time ROUNDS CASES SEED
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
#include "motion.h"
#include "motion_queries.h"

struct quick { motion_state state; double jerk; uint32_t open, jerk_known; };

static void *library, *prototype;
template <class F> static F *find(void *from, const char *name) {
    void *f = dlsym(from, name);
    if (!f) std::fprintf(stderr, "no %s\n", name), std::exit(1);
    return reinterpret_cast<F *>(f);
}
#define TODAY(name) static decltype(&name) today_##name() { static auto f = find<std::remove_pointer_t<decltype(&name)>>(library, #name); return f; }
TODAY(motion_plan) TODAY(motion_sample) TODAY(motion_jerk) TODAY(motion_duration) TODAY(motion_phases)
TODAY(motion_plan_joints) TODAY(motion_move_sample) TODAY(motion_move_jerk) TODAY(motion_move_duration) TODAY(motion_move_phases)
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
        bad |= ways<M>::jerk(&m, t, &jerk) != MOTION_OK || !(jerk == got.jerk);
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

static const char *const jerkless[] = {"jerk limit", "no jerk limit"};

static motion_input alone(const motion_joint &q) {
    motion_input in{};
    in.control = q.control, in.current = q.current, in.target = q.target, in.limits = q.limits;
    return in;
}

static void check(const std::string &kind, long cases) {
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
        }
    }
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

// The times of samples in alternating rounds, in ns per sample. One of a kind: one joint, or `joints` that move together.
static void timed(int rounds, size_t cases) {
    printf("%-34s %10s %10s %10s %10s\n", "ns, median of the rounds", "today", "new", "today+jerk", "new+jerk");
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
        std::vector<double> ns[4];
        double sum = 0;
        for (int round = -1; round < rounds; ++round) for (int way = 0; way < 4; ++way) {
            motion_state s;
            quick x;
            double jerk = 0, from = now();
            for (int again = 0; again < 20; ++again) for (size_t i = 0; i < cases; ++i) for (size_t k = 0; k < joints; ++k) {
                double t = times[i];
                if (joints == 1) {
                    if (way % 2) ways<motion_trajectory>::quickly(&ones[i], t, way == 3, &x);
                    else ways<motion_trajectory>::sample(&ones[i], t, &s), way == 2 && ways<motion_trajectory>::jerk(&ones[i], t, &jerk);
                } else {
                    const motion_move &m = moves[i * joints + k];
                    if (way % 2) ways<motion_move>::quickly(&m, t, way == 3, &x);
                    else ways<motion_move>::sample(&m, t, &s), way == 2 && ways<motion_move>::jerk(&m, t, &jerk);
                }
                sum += way % 2 ? x.state.p : s.p;
            }
            if (round >= 0) ns[way].push_back((now() - from) / (20 * cases));
        }
        for (auto &x : ns) std::sort(x.begin(), x.end());
        std::printf("%zu %-7s %-20s %10.1f %10.1f %10.1f %10.1f%s\n", joints, start, jerkless[!limited], ns[0][rounds / 2], ns[1][rounds / 2],
                    ns[2][rounds / 2], ns[3][rounds / 2], sum == 0.5 ? " " : "");
    }
}

int main(int argc, char **argv) {
    if (argc < 7) return 2;
    library = dlopen(argv[1], RTLD_NOW | RTLD_LOCAL), prototype = dlopen(argv[2], RTLD_NOW | RTLD_LOCAL);
    if (!library || !prototype) return std::fprintf(stderr, "%s\n", dlerror()), 1;
    random_.seed(std::strtoull(argv[6], nullptr, 10));
    if (std::string(argv[3]) == "check") check(argv[4], std::atol(argv[5]));
    else timed(std::atoi(argv[4]), std::atol(argv[5]));
}
