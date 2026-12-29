// steps LIBRARY FAST.. : on ordinary requests (from rest, moving, moving target), the median and mean time in ns of a plan by the library, and by
// the planner in floating point alone in each FAST (fast_shared of a version), and of its test for shorter motions. One line for each kind.
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <dlfcn.h>
#include <functional>
#include <random>
#include <vector>
#include <x86intrin.h>
#include "motion.h"
template <class F> static F get(void *h, const char *n) { return reinterpret_cast<F>(dlsym(h, n)); }
static uint64_t ticks() { _mm_lfence(); uint64_t t = __rdtsc(); _mm_lfence(); return t; }
int main(int n, char **a) {
    std::vector<void *> h;
    for (int i = 1; i < n; ++i) { h.push_back(dlopen(a[i], RTLD_NOW | RTLD_LOCAL)); if (!h.back()) { puts(dlerror()); return 1; } }
    using One = uint32_t (*)(const void *, void *);
    using Raised = uint32_t (*)(const void *, void *, uint32_t *);
    using Group = uint32_t (*)(const void *, size_t, void *, size_t);
    using GroupRaised = uint32_t (*)(const void *, size_t, void *, size_t, uint32_t *);
    using Test = uint32_t (*)(const void *, double);
    using GroupTest = uint32_t (*)(const void *, size_t, double);
    double tick; { timespec s, e; clock_gettime(CLOCK_MONOTONIC_RAW, &s); uint64_t c = ticks(); do clock_gettime(CLOCK_MONOTONIC_RAW, &e); while (e.tv_sec == s.tv_sec); tick = (1e9 * (e.tv_sec - s.tv_sec) + e.tv_nsec - s.tv_nsec) / (ticks() - c); }
    alignas(64) static char out[16384], out2[16384];
    for (int J : {1, 7}) for (bool jerk : {true, false}) for (const char *start : {"rest", "moving", "through"}) {
        std::mt19937_64 random(1);
        auto draw = [&](double lo, double hi) { return lo + (hi - lo) * ((random() >> 11) * 0x1p-53); };
        const size_t N = J == 1 ? 8000 : 2000;
        std::vector<std::vector<motion_joint>> all(N);
        std::vector<double> time(N);
        for (auto &j : all) for (int k = 0; k < J; ++k) {
            motion_joint q{};
            q.limits.v_max = draw(0.5, 3), q.limits.a_max = draw(1, 10), q.limits.j_max = draw(10, 100), q.current.p = draw(-3, 3), q.target.p = draw(-3, 3);
            if (*start != 'r') do q.current.v = draw(-.8, .8) * q.limits.v_max, q.current.a = jerk ? draw(-.8, .8) * q.limits.a_max : 0;
            while (std::fabs(q.current.v + q.current.a * std::fabs(q.current.a) / (2 * q.limits.j_max)) > .99 * q.limits.v_max);
            if (*start == 't') q.target.v = draw(-.8, .8) * q.limits.v_max;
            if (!jerk) q.limits.j_max = INFINITY;
            j.push_back(q);
        }
        auto lib_joints = get<decltype(&motion_plan_joints)>(h[0], "motion_plan_joints");
        auto lib_one = get<decltype(&motion_plan)>(h[0], "motion_plan");
        auto lib_time = get<decltype(&motion_move_duration)>(h[0], "motion_move_duration");
        auto one_time = get<decltype(&motion_duration)>(h[0], "motion_duration");
        std::vector<std::pair<const char *, std::function<bool(size_t)>>> calls;
        // motion_input is a motion_joint without its mode.
        auto input = [&](size_t i) { return reinterpret_cast<const motion_input *>(&all[i][0].control); };
        std::vector<std::vector<double>> inputs(N, std::vector<double>(16));
        for (size_t i = 0; i < N; ++i) { motion_input in{all[i][0].control, all[i][0].current, all[i][0].target, all[i][0].limits}; memcpy(inputs[i].data(), &in, sizeof in); } (void)input;
        calls.push_back({"library", [&](size_t i) { return J == 1 ? !lib_one((const motion_input *)inputs[i].data(), (motion_trajectory *)out) : !lib_joints(all[i].data(), J, nullptr, (motion_move *)out, J, nullptr, nullptr); }});
        for (size_t i = 0; i < N; ++i) { calls[0].second(i); if (J == 1) one_time((motion_trajectory *)out, &time[i]); else lib_time((motion_move *)out, &time[i]); }
        for (size_t v = 1; v < h.size(); ++v) {
            if (J == 1) { auto f = get<Raised>(h[v], jerk ? "fast_raised_plan" : "fast_raised_plain"); if (f) calls.push_back({"fast", [&, f](size_t i) { uint32_t t = 0; return !f(inputs[i].data(), out2, &t); }}); }
            else { auto f = get<GroupRaised>(h[v], jerk ? "fast_raised_group" : "fast_raised_plain_group"); if (f) calls.push_back({"fast", [&, f](size_t i) { uint32_t t = 0; return !f(all[i].data(), J, out2, J, &t); }}); }
            auto t = get<Test>(h[v], "fast_unbeaten"); auto g = get<GroupTest>(h[v], "fast_group_unbeaten");
            if (jerk && J == 1 && t) calls.push_back({"read+test", [&, t](size_t i) { return !t(inputs[i].data(), time[i]); }});
            if (jerk && J == 7 && g) calls.push_back({"read+test", [&, g](size_t i) { return !g(all[i].data(), J, time[i]); }});
        }
        printf("%d %-6s %-8s", J, jerk ? "jerk" : "-", start);
        for (auto &[name, call] : calls) {
            std::vector<double> best(N, 1e18); size_t bad = 0;
            for (int r = 0; r < 12; ++r) for (size_t i = 0; i < N; ++i) { uint64_t t = ticks(); bool ok = call(i); double x = (ticks() - t) * tick - 10; best[i] = std::min(best[i], x); if (!r) bad += !ok; }
            double mean = 0; for (double x : best) mean += x / N;
            std::nth_element(best.begin(), best.begin() + N / 2, best.end());
            printf(" | %s %.0f / %.0f%s", name, best[N / 2], mean, bad ? (" (" + std::to_string(bad) + " no)").c_str() : "");
        }
        puts("");
    }
}
