// Times motion_plan_joints of include/motion.h for groups that move, natively on x86-64 Linux, and compares two builds of it:
//     g++ -O2 -std=c++17 -Iinclude tests/time_groups.cpp -ldl -o build/time_groups
//     build/time_groups GROUPS REPEATS BEFORE.so AFTER.so
// Every group is planned by both in turn, so that other work on the machine hits both alike. For each size of the table it prints the
// median and the 99th percentile over the calls, in us. For 2 to 32 joints it compares every word of the answers, and fails if one
// differs or if no group is answered. So it does for groups with infinite, zero, huge and tiny limits, next to a joint that can only go on
// or whose speed jumps, and for groups that are planned again on the way, where the limits are raised by a hair. Those are not timed, and
// it fails if less than a tenth of a kind is answered, or less than one in 200 of the last kind is raised. No group is on a line.
#include <dlfcn.h>

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <random>
#include <vector>
#include "motion.h"

using Clock = std::chrono::steady_clock;
using Plan = decltype(&motion_plan_joints);

constexpr uint32_t MOST = 32;  // joints of a group here
struct Group {
    uint32_t count;
    motion_joints_settings settings;
    motion_joint joints[MOST];
};
struct Moves {
    uint64_t cycles;
    motion_move joints[MOST];
};
static uint32_t call(Plan plan, const Group &g, Moves &out, uint32_t &joint) {
    return plan(g.joints, g.count, &g.settings, out.joints, g.count, &out.cycles, &joint);
}

static std::mt19937_64 source(1);
static double uniform(double a, double b) { return a + (b - a) * ((source() >> 11) * 0x1p-53); }

// A state from which no limit has to be broken.
static motion_state state(const motion_limits &l) {
    double a = uniform(-0.8, 0.8) * l.a_max, room = l.v_max - a * a / (2 * l.j_max);
    while (room <= 0) { a /= 2; room = l.v_max - a * a / (2 * l.j_max); }
    double v = uniform(-0.8, 0.8) * room;
    return {uniform(-3, 3), v, a};
}

static void group(Group &g, uint32_t n) {
    g = {};
    g.count = n;
    for (uint32_t i = 0; i < n; i++) {
        motion_joint &q = g.joints[i];
        q.mode = MOTION_TIME, q.control = MOTION_POSITION;
        q.limits = {uniform(0.5, 3), uniform(1, 10), uniform(10, 100)};
        q.current = state(q.limits);
        q.target = state(q.limits);
        if (uniform(0, 1) < 0.5) q.target.v = q.target.a = 0;
    }
}

// Groups with limits that the solvers do not get as they are given (spec/unlimited-and-zero-limits.md, spec/library-and-online-loop.md).
enum Kind { ORDINARY, INFINITE, ZERO, CRUISE, JUMP, HUGE_AND_TINY, ON_THE_WAY, KINDS };
static const char *const NAMES[] = {"ordinary limits", "infinite limits", "a limit of zero", "next to a cruise, whose time the group takes",
                                    "next to a speed that jumps", "huge and tiny limits", "planned again on the way"};

static motion_state limited(const motion_limits &l) {
    motion_limits m = {std::fmin(l.v_max, 3), std::fmin(l.a_max, 10), std::fmin(l.j_max, 100)};
    if (m.v_max == 0) return {uniform(-3, 3), 0, 0};
    if (m.a_max == 0) return {uniform(-3, 3), uniform(-0.8, 0.8) * m.v_max, 0};
    if (m.j_max == 0) return {uniform(-3, 3), uniform(-0.8, 0.8) * m.v_max, 0};
    motion_state s = state(m);
    if (std::isinf(l.j_max)) s.a = 0;
    return s;
}

// The first joint can only go on with the acceleration that it has, 0 or not, so it has one duration, and the group takes it. All its numbers are
// short binary fractions, since its motion has to be exact. Some of the others can only go on too, for any time.
static void cruise(Group &g) {
    motion_joint &q = g.joints[0];
    const double t = 2 + source() % 7 + (source() % 8) / 8.0, a = source() % 2 ? (1 + source() % 4) / 16.0 : 0;
    const double v = (1 + source() % 16) / 16.0, sign = source() % 2 ? 1 : -1;
    q.control = MOTION_POSITION;
    q.limits = {4, a > 0 ? 1.0 : 0.0, a > 0 ? 0.0 : 20.0};
    q.current = {(source() % 16) / 8.0, sign * v, sign * a};
    q.target = {q.current.p + sign * (v * t + a * t * t / 2), sign * (v + a * t), sign * a};
    for (uint32_t i = 1; i < g.count; i++) {
        if (source() % 4) continue;
        motion_joint &r = g.joints[i];
        r.control = MOTION_VELOCITY;
        if (source() % 2) r.limits.a_max = 0; else r.limits.a_max = r.limits.j_max = INFINITY;
        r.current.a = r.target.a = 0;
        r.target.v = r.current.v;
    }
}

static void special(Group &g, uint32_t n, Kind kind) {
    group(g, n);
    const bool odd = uniform(0, 1) < 0.1;  // such a group may hold what is refused in a group
    for (uint32_t i = 0; i < n; i++) {
        motion_joint &q = g.joints[i];
        const uint64_t which = source() % 8;
        double *limits[] = {&q.limits.v_max, &q.limits.a_max, &q.limits.j_max}, way = 0;
        if (kind == INFINITE)
            for (int k = 0; k < 3; k++) if (which >> k & 1 && (k < 2 || odd || !(which & 2))) *limits[k] = INFINITY;
        if (kind == ZERO && which < 3) {
            *limits[which] = 0;
            if (!odd) q.mode = MOTION_INDEPENDENT;  // in a group two such joints seldom fit together
        }
        if (kind == HUGE_AND_TINY && which < 5)
            for (int k = 0; k < 3; k++)
                if (which >> k & 1) *limits[k] = source() % 2 ? std::nextafter(1e9, 0) - (source() % 4) * 0.4 : std::pow(10, uniform(5, 9));
        if (kind == HUGE_AND_TINY && which >= 5) {
            way = std::pow(10, uniform(-5, -1));
            for (double *x : limits) *x *= way;
        }
        if (uniform(0, 1) < 0.25) q.control = MOTION_VELOCITY;
        q.current = limited(q.limits);
        q.target = limited(q.limits);
        if (way > 0) q.target.p = q.current.p + way * uniform(-3, 3);
        if (uniform(0, 1) < 0.3) q.target.v = q.target.a = 0;
        if (kind == ZERO && which < 3) {  // only a joint that keeps what the limit does not let it change has a motion
            if (which > 0) q.target.v = q.current.v;
            if (which == 0 || uniform(0, 1) < 0.2) q.target.p = q.current.p;
        }
    }
    if (kind == CRUISE) cruise(g);
    if (kind == JUMP)
        for (uint32_t i = 0; i < n; i++) {
            motion_joint &q = g.joints[i];
            if (i > 0 && source() % 3) continue;
            q.control = MOTION_POSITION;
            q.limits.a_max = q.limits.j_max = INFINITY;
            q.current.a = q.target.a = 0;
        }
    const double wish = uniform(0, 1);
    if (wish < 0.2) g.settings.min_duration = uniform(0, 5);
    else if (wish < 0.4) g.settings.cycle = 0.004;
}

int main(int argc, char **argv) {
    if (argc != 5) { std::fprintf(stderr, "usage: time_groups GROUPS REPEATS BEFORE.so AFTER.so\n"); return 2; }
    const int groups = std::atoi(argv[1]), repeats = std::atoi(argv[2]);
    if (groups < 1 || repeats < 1) { std::fprintf(stderr, "GROUPS and REPEATS are at least 1\n"); return 2; }
    std::vector<Plan> plans;
    for (int i = 3; i < argc; i++) {
        void *library = dlopen(argv[i], RTLD_NOW | RTLD_LOCAL);
        if (!library) { std::fprintf(stderr, "%s\n", dlerror()); return 2; }
        plans.push_back(reinterpret_cast<Plan>(dlsym(library, "motion_plan_joints")));
        if (!plans.back()) { std::fprintf(stderr, "%s has no motion_plan_joints\n", argv[i]); return 2; }
    }
    auto in = std::make_unique<Group>();
    auto out = std::make_unique<Moves[]>(plans.size());
    int different = 0, refused = 0, compared = 0;
    auto run = [&](uint32_t n, std::vector<double> *us) {
        group(*in, n);
        for (int r = 0; r < repeats; r++)
            for (size_t k = 0; k < plans.size(); k++) {
                std::memset(&out[k], 0, sizeof out[k]);
                uint32_t joint;
                auto start = Clock::now();
                uint32_t code = call(plans[k], *in, out[k], joint);
                auto end = Clock::now();
                if (us) us[k].push_back(std::chrono::duration<double, std::micro>(end - start).count());
                if (r == 0 && k == 0) refused += code != MOTION_OK, compared++;
                if (r == 0 && k > 0) different += std::memcmp(&out[0], &out[k], sizeof out[k]) != 0;
            }
    };
    for (uint32_t n : {2, 3, 6, 12, 32}) {
        std::vector<std::vector<double>> us(plans.size());
        for (int i = 0; i < groups; i++) run(n, us.data());
        std::printf("| %u |", n);
        for (auto &t : us) {
            std::sort(t.begin(), t.end());
            std::printf(" %.1f, %.1f |", t[t.size() / 2], t[t.size() * 99 / 100]);
        }
        std::printf("\n");
    }
    for (int i = 0; i < 10 * groups; i++) run(2 + source() % 31, nullptr);
    std::printf("%d groups, %d refused, %d answers differ\n", compared, refused, different);
    bool wrong = different != 0 || refused == compared;

    // The other kinds are compared and not timed.
    const Kind ways[] = {ORDINARY, ORDINARY, INFINITE, JUMP};
    void *first = dlopen(argv[3], RTLD_NOW | RTLD_LOCAL);
    auto sample = reinterpret_cast<decltype(&motion_move_sample)>(dlsym(first, "motion_move_sample"));
    auto length = reinterpret_cast<decltype(&motion_move_duration)>(dlsym(first, "motion_move_duration"));
    if (!sample || !length) return 2;
    for (int kind = ORDINARY; kind < KINDS; kind++) {
        int answered = 0, unequal = 0, raised = 0;
        for (int i = 0; i < 10 * groups; i++) {
            const bool again = kind == ON_THE_WAY;
            const uint32_t n = again ? 1 + source() % 6 : 2 + source() % 31;
            special(*in, n, again ? ways[source() % 4] : Kind(kind));
            uint32_t joint[2], code[2];
            if (again) {  // the rounded states on the way, to the same targets, all of them in motion
                for (uint32_t k = 0; k < n; k++)
                    if (in->joints[k].target.v == 0 && in->joints[k].limits.v_max > 0) in->joints[k].target = limited(in->joints[k].limits);
                in->settings = {0, 0};
                double seconds;
                if (call(plans[0], *in, out[0], joint[0]) != MOTION_OK || length(&out[0].joints[0], &seconds) != MOTION_OK) continue;
                const double t = seconds * uniform(0.05, 0.95);
                bool read = true;
                for (uint32_t k = 0; k < n; k++) read = sample(&out[0].joints[k], t, &in->joints[k].current) == MOTION_OK && read;
                if (!read) continue;
            }
            for (int k = 0; k < 2; k++) {
                std::memset(&out[k], 0, sizeof out[k]);
                code[k] = call(plans[k], *in, out[k], joint[k]);
            }
            unequal += code[0] != code[1] || joint[0] != joint[1] || std::memcmp(&out[0], &out[1], sizeof out[0]) != 0;
            answered += code[0] == MOTION_OK;
            // The jerk limit of a motion is its word 16. Only a raise makes it another one than that given.
            bool more = false;
            for (uint32_t k = 0; k < n && code[0] == MOTION_OK; k++) {
                double jerk;
                std::memcpy(&jerk, &out[0].joints[k].words[16], sizeof jerk);
                more = more || (std::isfinite(in->joints[k].limits.j_max) && jerk > in->joints[k].limits.j_max && jerk < in->joints[k].limits.j_max * (1 + 1e-12));
            }
            raised += more;
        }
        std::printf("%s: %d groups, %d answered, %d under raised limits, %d differ\n", NAMES[kind], 10 * groups, answered, raised, unequal);
        // A tenth of the groups is answered, and one in 200 that is planned again is raised: less would test too little.
        wrong = wrong || unequal != 0 || answered < groups || (kind == ON_THE_WAY && 20 * raised < groups);
    }
    return wrong;
}
