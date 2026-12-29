// table SCALE ROUNDS SEED NAME=LIB..: times the C interface of each library and the C++ interface of Ruckig on the same seeded requests, in one
// process, in turns. Prints one JSON object for each row. SCALE 1 is 20000 requests of one joint and 5000 of seven (ties: 1500). All limits differ by joint.
// Only requests that every side answers are timed. The mean is that of whole passes (the median of the rounds). The other numbers are over the
// calls, each at its fastest round, so that an interruption does not count.
// Built with g++ -std=c++17 -O3 -DNDEBUG, include/ of this repository, and Ruckig as in tools/library_speed.py; run alone on one core.
// Starts: rest; moving; through (the target moves too); sampled (on a motion from rest, the same target); aimed (the same, another target);
// onward (on a motion to a moving target, the same target); tie (one joint within 1e-9 of a jump of its own least time, the others through);
// ties (each joint so);
// speed, accel, both (one joint starts outside by 1e-6 to 1 times the limit, the others move); all (each joint starts outside, one of the
// three ways); halved (moving, then the limits of speed and acceleration are halved); mixed (moving, about half of the joints without a jerk limit).
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <dlfcn.h>
#include <random>
#include <string>
#include <vector>
#include <x86intrin.h>
#include <ruckig/ruckig.hpp>
#include "motion.h"
#include "motion_joints_controller.h"

struct Lib {
    std::string name;
    decltype(&motion_plan) plan;
    decltype(&motion_plan_joints) joints;
    decltype(&motion_sample) sample;
    decltype(&motion_move_sample) move_sample;
    decltype(&motion_duration) duration;
    decltype(&motion_move_duration) move_duration;
    decltype(&motion_controller_init) init;
    decltype(&motion_controller_update) update;
    decltype(&motion_joints_controller_init) joints_init;
    decltype(&motion_joints_controller_update) joints_update;
};

template <class F> static void find(void *h, const char *name, F &f) {
    f = reinterpret_cast<F>(dlsym(h, name));
    if (!f) { std::fprintf(stderr, "no %s\n", name); std::exit(1); }
}

static Lib load(const std::string &arg) {
    const size_t cut = arg.find('=');
    void *h = dlopen(arg.substr(cut + 1).c_str(), RTLD_NOW | RTLD_LOCAL);
    if (!h) { std::fprintf(stderr, "%s\n", dlerror()); std::exit(1); }
    Lib l;
    l.name = arg.substr(0, cut);
    find(h, "motion_plan", l.plan), find(h, "motion_plan_joints", l.joints), find(h, "motion_sample", l.sample);
    find(h, "motion_move_sample", l.move_sample), find(h, "motion_duration", l.duration), find(h, "motion_move_duration", l.move_duration);
    find(h, "motion_controller_init", l.init), find(h, "motion_controller_update", l.update);
    find(h, "motion_joints_controller_init", l.joints_init), find(h, "motion_joints_controller_update", l.joints_update);
    return l;
}

static double raw() {
    timespec t;
    clock_gettime(CLOCK_MONOTONIC_RAW, &t);
    return 1e9 * t.tv_sec + t.tv_nsec;
}
static double tick_ns, clock_ticks;
static inline uint64_t ticks() {
    _mm_lfence();
    const uint64_t t = __rdtsc();
    _mm_lfence();
    return t;
}
static void set_clock() {
    const double t0 = raw();
    const uint64_t c0 = ticks();
    while (raw() < t0 + 2e8) {}
    tick_ns = (raw() - t0) / double(ticks() - c0);
    std::vector<uint64_t> all(100001);
    for (auto &x : all) { const uint64_t t = ticks(); x = ticks() - t; }
    std::sort(all.begin(), all.end());
    clock_ticks = double(all[all.size() / 2]);
}

static double sink = 0;  // keeps the answers

struct Side {
    std::string name;
    std::vector<double> means, best, round;
    void end(bool warm, double mean) {
        if (!warm) {
            means.push_back(mean);
            if (best.empty()) best = round;
            for (size_t i = 0; i < round.size(); ++i) best[i] = std::min(best[i], round[i]);
        }
        round.clear();
    }
    void print() {
        std::sort(best.begin(), best.end()), std::sort(means.begin(), means.end());
        const size_t n = best.size();
        std::printf(", \"%s\": {\"mean\": %.1f, \"median\": %.0f, \"p99\": %.0f, \"p999\": %.0f, \"slowest\": %.0f}", name.c_str(),
                    means[means.size() / 2], best[n / 2], best[n - 1 - n / 100], best[n - 1 - n / 1000], best[n - 1]);
    }
};

template <class Call> static void pass(Side &side, size_t n, bool warm, Call call) {
    const uint64_t t0 = ticks();
    for (size_t i = 0; i < n; ++i) call(i);
    const double mean = double(ticks() - t0) * tick_ns / n;
    for (size_t i = 0; i < n; ++i) {
        const uint64_t t = ticks();
        call(i);
        side.round.push_back(std::max(0.0, (double(ticks() - t) - clock_ticks) * tick_ns));
    }
    side.end(warm, mean);
}

template <size_t N> struct Row {
    using Joints = std::array<motion_joint, N>;
    std::vector<Lib> &libs;
    std::mt19937_64 random;
    Lib &here;
    Row(std::vector<Lib> &l, uint64_t seed) : libs(l), random(seed), here(l[0]) {}

    double draw(double low, double high) { return low + (high - low) * ((random() >> 11) * 0x1p-53); }
    double sign() { return random() & 1 ? 1 : -1; }
    static double reach(const motion_joint &q) {
        return std::fabs(q.current.v + (std::isinf(q.limits.j_max) ? 0 : q.current.a * std::fabs(q.current.a) / (2 * q.limits.j_max)));
    }

    motion_joint joint(bool moving, bool through, bool jerk) {
        motion_joint q{};
        q.mode = MOTION_TIME, q.control = MOTION_POSITION;
        q.limits.v_max = draw(0.5, 3), q.limits.a_max = draw(1, 10), q.limits.j_max = jerk ? draw(10, 100) : INFINITY;
        q.current.p = draw(-3, 3), q.target.p = draw(-3, 3);
        if (moving) do {
            q.current.v = draw(-.8, .8) * q.limits.v_max;
            q.current.a = jerk ? draw(-.8, .8) * q.limits.a_max : 0;
        } while (reach(q) > .99 * q.limits.v_max);
        if (through) q.target.v = draw(-.8, .8) * q.limits.v_max;
        return q;
    }

    // Outside in the speed (0), the acceleration (1) or both (2).
    void push_out(motion_joint &q, int way, bool jerk) {
        const double past = 1 + std::pow(10, draw(-6, 0));
        if (way != 1) q.current.v = sign() * q.limits.v_max * past;
        if (way == 0) q.current.a = 0;
        if (way == 1) q.current.v = draw(-.3, .3) * q.limits.v_max;
        if (way && jerk) q.current.a = sign() * q.limits.a_max * (way == 1 ? past : 1 + std::pow(10, draw(-6, 0)));
    }

    double lasts(const motion_joint &q) {
        motion_input in{q.control, q.current, q.target, q.limits};
        motion_trajectory t;
        double s;
        return here.plan(&in, &t) == MOTION_OK && here.duration(&t, &s) == MOTION_OK ? s : -1;
    }

    motion_joint tie(bool jerk) {
        for (;;) {
            motion_joint q = joint(true, true, jerk);
            motion_input in{MOTION_VELOCITY, q.current, q.target, q.limits};
            motion_trajectory t;
            double s;
            motion_state e;
            if (here.plan(&in, &t) != MOTION_OK || here.duration(&t, &s) != MOTION_OK || here.sample(&t, s, &e) != MOTION_OK) continue;
            motion_joint low = q, high = q;
            low.target.p = e.p - 1e-6, high.target.p = e.p + 1e-6;
            const double a = lasts(low), b = lasts(high);
            if (a < 0 || b < 0 || std::fabs(a - b) < .01 * std::max(a, b)) continue;
            const double off = random() % 4 ? sign() * std::pow(10, draw(-16, -9)) : 0;
            q.target.p = e.p + off;
            return q;
        }
    }

    // Moves all joints to a place on their motion.
    bool on_the_way(Joints &j) {
        std::array<motion_move, N> plan;
        motion_input in{j[0].control, j[0].current, j[0].target, j[0].limits};
        motion_trajectory one;
        double all = 0, s;
        if (N == 1) {
            if (here.plan(&in, &one) != MOTION_OK || here.duration(&one, &all) != MOTION_OK) return false;
        } else {
            if (here.joints(j.data(), N, nullptr, plan.data(), N, nullptr, nullptr) != MOTION_OK) return false;
            for (auto &m : plan) { if (here.move_duration(&m, &s) != MOTION_OK) return false; all = std::max(all, s); }
        }
        const double t = all * draw(0, 1);
        for (size_t k = 0; k < N; ++k) {
            motion_state e;
            if ((N == 1 ? here.sample(&one, t, &e) : here.move_sample(&plan[k], t, &e)) != MOTION_OK) return false;
            if (std::isinf(j[k].limits.j_max)) e.a = 0;
            j[k].current = e;
        }
        return true;
    }

    Joints request(const std::string &kind, bool jerk) {
        for (;;) {
            Joints j;
            const bool rest = kind == "rest" || kind == "sampled" || kind == "aimed" || kind == "onward";
            for (auto &q : j) q = kind == "ties" ? tie(jerk) : joint(!rest, kind == "through" || kind == "onward" || kind == "tie", jerk);
            if (kind == "tie") j[random() % N] = tie(jerk);
            if (kind == "sampled" || kind == "aimed" || kind == "onward") if (!on_the_way(j)) continue;
            if (kind == "aimed") for (auto &q : j) q.target.p = draw(-3, 3);
            if (kind == "speed") push_out(j[random() % N], 0, jerk);
            if (kind == "accel") push_out(j[random() % N], 1, jerk);
            if (kind == "both") push_out(j[random() % N], 2, jerk);
            if (kind == "all") for (auto &q : j) push_out(q, jerk ? random() % 3 : 0, jerk);
            if (kind == "halved") for (auto &q : j) q.limits.v_max /= 2, q.limits.a_max /= 2;
            if (kind == "mixed") for (auto &q : j) if (random() & 1) q.limits.j_max = INFINITY, q.current.a = 0;
            return j;
        }
    }

    static ruckig::InputParameter<N> theirs(const Joints &j) {
        ruckig::InputParameter<N> r;
        for (size_t i = 0; i < N; ++i) {
            const motion_joint &q = j[i];
            r.current_position[i] = q.current.p, r.current_velocity[i] = q.current.v, r.current_acceleration[i] = q.current.a;
            r.target_position[i] = q.target.p, r.target_velocity[i] = q.target.v, r.target_acceleration[i] = q.target.a;
            r.max_velocity[i] = q.limits.v_max, r.max_acceleration[i] = q.limits.a_max;
            if (std::isfinite(q.limits.j_max)) r.max_jerk[i] = q.limits.j_max;
        }
        return r;
    }

    bool planned(Lib &l, const Joints &j, motion_trajectory &one, std::array<motion_move, N> &many, double &time) {
        motion_input in{j[0].control, j[0].current, j[0].target, j[0].limits};
        time = 0;
        if (N == 1) return l.plan(&in, &one) == MOTION_OK && l.duration(&one, &time) == MOTION_OK;
        if (l.joints(j.data(), N, nullptr, many.data(), N, nullptr, nullptr) != MOTION_OK) return false;
        double s;
        for (auto &m : many) { if (l.move_duration(&m, &s) != MOTION_OK) return false; time = std::max(time, s); }
        return true;
    }

    void head(const char *what, const std::string &kind, bool jerk, size_t asked, size_t timed) {
        std::printf("{\"what\": \"%s\", \"joints\": %zu, \"jerk\": %s, \"kind\": \"%s\", \"asked\": %zu, \"timed\": %zu", what, N, jerk ? "true" : "false",
                    kind.c_str(), asked, timed);
    }

    // Plans, and with `sample` samples at a random time of them.
    void plans(const std::string &kind, bool jerk, bool sample, size_t cases, int rounds) {
        const size_t L = libs.size();
        std::vector<Joints> asked;
        std::vector<motion_input> single;
        std::vector<ruckig::InputParameter<N>> other;
        std::vector<ruckig::Trajectory<N>> paths;
        std::vector<std::vector<motion_trajectory>> ones(L);
        std::vector<std::vector<std::array<motion_move, N>>> manys(L);
        std::vector<double> times;
        std::vector<size_t> refused(L + 1), shorter(L), longer(L);
        ruckig::Ruckig<N> otg;
        ruckig::Trajectory<N> path;
        for (size_t i = 0; i < cases; ++i) {
            const Joints j = request(kind, jerk);
            const auto r = theirs(j);
            bool ok = int(otg.calculate(r, path)) >= 0;
            refused[L] += !ok;
            std::vector<motion_trajectory> one(L);
            std::vector<std::array<motion_move, N>> many(L);
            std::vector<double> time(L);
            for (size_t l = 0; l < L; ++l) {
                const bool good = planned(libs[l], j, one[l], many[l], time[l]);
                refused[l] += !good, ok &= good;
            }
            if (!ok) continue;
            for (size_t l = 0; l < L; ++l) {
                const double off = time[l] - path.get_duration();
                shorter[l] += off < -1e-9 * std::max(1.0, time[l]), longer[l] += off > 1e-9 * std::max(1.0, time[l]);
            }
            asked.push_back(j), single.push_back({j[0].control, j[0].current, j[0].target, j[0].limits}), other.push_back(r);
            if (!sample) continue;
            paths.push_back(path), times.push_back(draw(0, 1) * path.get_duration());
            for (size_t l = 0; l < L; ++l) ones[l].push_back(one[l]), manys[l].push_back(many[l]);
        }
        const size_t n = asked.size();
        std::vector<Side> sides(L + 1);
        for (size_t l = 0; l < L; ++l) sides[l].name = libs[l].name;
        sides[L].name = "ruckig";
        for (int round = -1; round < rounds; ++round)
            for (size_t turn = 0; turn <= L; ++turn) {
                const size_t s = (turn + round + 1) % (L + 1);
                const bool warm = round < 0;
                if (s == L && sample) pass(sides[s], n, warm, [&](size_t i) {
                    std::array<double, N> p{}, v{}, a{};
                    paths[i].at_time(times[i], p, v, a);
                    for (size_t k = 0; k < N; ++k) sink += p[k] + v[k] + a[k];
                });
                else if (s == L) pass(sides[s], n, warm, [&](size_t i) { otg.calculate(other[i], path), sink += path.get_duration(); });
                else if (sample) pass(sides[s], n, warm, [&](size_t i) {
                    for (size_t k = 0; k < N; ++k) {
                        motion_state e{};
                        if (N == 1) libs[s].sample(&ones[s][i], times[i], &e);
                        else libs[s].move_sample(&manys[s][i][k], times[i], &e);
                        sink += e.p + e.v + e.a;
                    }
                });
                else if (N == 1) pass(sides[s], n, warm, [&](size_t i) { motion_trajectory t; libs[s].plan(&single[i], &t), sink += t.row; });
                else pass(sides[s], n, warm, [&](size_t i) {
                    std::array<motion_move, N> out;
                    libs[s].joints(asked[i].data(), N, nullptr, out.data(), N, nullptr, nullptr), sink += out[N - 1].shared;
                });
            }
        head(sample ? "sample" : "plan", kind, jerk, cases, n);
        std::printf(", \"refused\": {");
        for (size_t l = 0; l <= L; ++l) std::printf("%s\"%s\": %zu", l ? ", " : "", sides[l].name.c_str(), refused[l]);
        std::printf("}, \"longer than ruckig\": {");
        for (size_t l = 0; l < L; ++l) std::printf("%s\"%s\": %zu", l ? ", " : "", sides[l].name.c_str(), longer[l]);
        std::printf("}, \"shorter than ruckig\": {");
        for (size_t l = 0; l < L; ++l) std::printf("%s\"%s\": %zu", l ? ", " : "", sides[l].name.c_str(), shorter[l]);
        std::printf("}");
        for (Side &s : sides) s.print();
        std::printf("}\n"), std::fflush(stdout);
    }

    // A control loop with cycles of 5 ms: 20 cycles that follow, then a cycle with a new target, five times. Each side goes on from its own states.
    void cycles(bool jerk, size_t cases, int rounds) {
        const size_t L = libs.size();
        std::vector<Side> follow(L + 1), replan(L + 1);
        for (size_t l = 0; l <= L; ++l) follow[l].name = replan[l].name = l < L ? libs[l].name : "ruckig";
        size_t errors = 0, unexpected = 0;
        const auto seeded = random;
        for (int round = -1; round < rounds; ++round)
            for (size_t turn = 0; turn <= L; ++turn) {
                const size_t s = (turn + round + 1) % (L + 1);
                random = seeded;
                for (size_t i = 0; i < cases; ++i) {
                    Joints j;
                    for (auto &q : j) q = joint(false, false, jerk);
                    auto r = theirs(j);
                    ruckig::Ruckig<N> otg{0.005};
                    ruckig::OutputParameter<N> answer;
                    motion_input in{j[0].control, j[0].current, j[0].target, j[0].limits};
                    motion_controller one{};
                    motion_joints_head top{};
                    std::array<motion_joint_place, N> places;
                    if (s < L && (N == 1 ? libs[s].init(&one, 0.005) : libs[s].joints_init(&top, places.data(), N, 0.005)) != MOTION_OK) std::exit(1);
                    auto update = [&](Side *side) {
                        bool ok, fresh;
                        const uint64_t t = ticks();
                        if (s == L) {
                            ok = int(otg.update(r, answer)) >= 0, fresh = answer.new_calculation;
                            if (ok) answer.pass_to_input(r);
                        } else if (N == 1) {
                            motion_output out;
                            ok = libs[s].update(&one, &in, &out) == MOTION_OK, fresh = ok && out.new_calculation;
                            if (ok) in.current = out.state;
                        } else {
                            std::array<motion_output, N> out;
                            motion_joints_flags flags;
                            ok = libs[s].joints_update(&top, places.data(), N, j.data(), N, nullptr, out.data(), N, &flags, nullptr) == MOTION_OK;
                            fresh = ok && flags.new_calculation;
                            if (ok) for (size_t k = 0; k < N; ++k) j[k].current = out[k].state;
                        }
                        const double ns = (double(ticks() - t) - clock_ticks) * tick_ns;
                        errors += !ok;
                        if (side) side->round.push_back(std::max(0.0, ns));
                        return fresh;
                    };
                    update(nullptr);
                    for (int part = 0; part < 5; ++part) {
                        for (int k = 0; k < 20; ++k) unexpected += update(&follow[s]);
                        for (size_t k = 0; k < N; ++k) {
                            const double p = draw(-3, 3);
                            j[k].target.p = r.target_position[k] = p;
                            if (k == 0) in.target.p = p;
                        }
                        unexpected += !update(&replan[s]);
                    }
                }
                for (Side *side : {&follow[s], &replan[s]}) {
                    double sum = 0;
                    for (double x : side->round) sum += x;
                    side->end(round < 0, sum / side->round.size());
                }
            }
        for (auto *sides : {&follow, &replan}) {
            head(sides == &follow ? "cycle that follows" : "cycle that plans", "control loop", jerk, (*sides)[0].best.size(), (*sides)[0].best.size());
            std::printf(", \"errors\": %zu, \"unexpected\": %zu", errors, unexpected);
            for (Side &s : *sides) s.print();
            std::printf("}\n"), std::fflush(stdout);
        }
    }
};

template <size_t N> static void all(std::vector<Lib> &libs, double scale, int rounds, uint64_t seed) {
    const size_t cases = size_t(scale * (N == 1 ? 20000 : 5000));
    std::vector<std::string> kinds{"rest", "moving", "through", "sampled", "aimed", "onward", "tie", "ties", "speed", "accel", "both", "all", "halved", "mixed"};
    for (bool jerk : {true, false}) {
        for (const auto &kind : kinds) {
            if (!jerk && (kind == "accel" || kind == "both" || kind == "mixed")) continue;
            if (N == 1 && (kind == "ties" || kind == "all" || kind == "mixed")) continue;
            Row<N>(libs, seed).plans(kind, jerk, false, kind == "ties" ? cases * 3 / 10 : cases, rounds);
        }
        for (const char *kind : {"moving", "through"}) Row<N>(libs, seed).plans(kind, jerk, true, cases / 4, rounds);
        Row<N>(libs, seed).cycles(jerk, cases / 20, rounds);
    }
}

int main(int argc, char **argv) {
    if (argc < 5) return 2;
    std::vector<Lib> libs;
    for (int i = 4; i < argc; ++i) libs.push_back(load(argv[i]));
    set_clock();
    std::fprintf(stderr, "a tick is %.4f ns, the clock takes %.0f ns\n", tick_ns, clock_ticks * tick_ns);
    const uint64_t seed = std::strtoull(argv[3], nullptr, 10);
    all<1>(libs, std::atof(argv[1]), std::atoi(argv[2]), seed);
    all<7>(libs, std::atof(argv[1]), std::atoi(argv[2]), seed);
    std::fprintf(stderr, "checksum %g\n", sink);
}
