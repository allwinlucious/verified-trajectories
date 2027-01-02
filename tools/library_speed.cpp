// Times the C interface of the library in one process, alone or next to Ruckig's C++ interface. Used by tools/library_speed.py.
//     library_speed compare (plan | sided | returning | outside | back | returncycle | sample | batch | stop | extrema | position | speed | planextrema | planposition | planspeed | loop) JOINTS (rest | moving | through) (jerk | nojerk) ROUNDS CASES SEED
// gives both the same seeded moves, in alternating rounds after a warm-up, and prints one JSON object. It fails if a timed call
// gives an error, or if a cycle that should follow plans or the other way round. `moving` starts in motion
// and ends at rest, `through` starts and ends in motion. Only cases that both answer are timed, and the others are counted.
// With one joint, planextrema, planposition and planspeed time the plan and its first query together.
// back and returncycle time the first and following cycles from outside equal and directional limits respectively.
//     library_speed RUNS REPS < cases       a case: KIND CONTROL p v a  p v a  v_max a_max j_max
// Prints for each kind, in one row per run: KIND CASES plan_ns sample_ns, and once: KIND slowest_plan_ns
// (the slowest case, each case at its fastest of the runs, so that interruptions do not count).
//     library_speed (plan | speed | sample | samples | follow | replan) JOINTS (rest | moving | through | own | short | short-moving) (jerk | nojerk) ROUNDS CASES SEED
// uses a build with -DWITHOUT_RUCKIG, for two versions of the library on the same moves. It prints one JSON object with
// the time per call in each round and a digest of each answer. `speed` plans a change of the speed. `samples` reads all joints, 4 or 7, in one call; `own` is in motion, each joint by itself.
// `short` and `short-moving` are loops of the first millisecond with a short cycle, from rest and from a start in motion. With 0 rounds it makes one that callgrind counts (--collect-atstart=no).
//     library_speed starts (outside | returning) JOINTS moving (jerk | nojerk) 0 CASES SEED
// prints each status and its inputs for tests/checks/measure_outside.py with the same build.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <ctime>
#include <map>
#include <random>
#include <string>
#include <vector>
#ifdef WITHOUT_RUCKIG
#include <cstdint>
#include <cstring>
#include <valgrind/callgrind.h>
#else
#include <ruckig/ruckig.hpp>
#endif
#include "motion.h"
#include "motion_queries.h"
#include "motion_joints_controller.h"

// The raw clock: under WSL the other one is sped up or slowed down by some percent while the time is being corrected.
static double now() {
    timespec t;
    clock_gettime(CLOCK_MONOTONIC_RAW, &t);
    return 1e9 * t.tv_sec + t.tv_nsec;
}

static double clock_ns = 0;  // the cost of reading the clock

// The seeded moves of all comparisons.
template <size_t N> struct Moves {
    std::mt19937_64 random;
    double draw(double low, double high) { return low + (high - low) * ((random() >> 11) * 0x1p-53); }

    std::array<motion_joint, N> joints(const std::string &start, bool jerk, double j_max = 0, bool simple = false) {  // 0: a random one
        std::array<motion_joint, N> all;
        for (motion_joint &q : all) {
            q = motion_joint{};
            q.mode = start == "own" ? MOTION_INDEPENDENT : MOTION_TIME, q.control = MOTION_POSITION;
            q.limits.v_max = draw(0.5, 3), q.limits.a_max = draw(1, 10), q.limits.j_max = draw(10, 100);
            if (simple) q.limits.v_max = 1.5, q.limits.a_max = 5, q.limits.j_max = 10;
            if (j_max != 0) q.limits.j_max = j_max;
            q.current.p = draw(-3, 3), q.target.p = draw(-3, 3);
            if (start != "rest") do {
                q.current.v = draw(-.8, .8) * q.limits.v_max;
                q.current.a = jerk ? draw(-.8, .8) * q.limits.a_max : 0;
            } while (std::fabs(q.current.v + q.current.a * std::fabs(q.current.a) / (2 * q.limits.j_max)) > .99 * q.limits.v_max);
            if (start == "through") q.target.v = draw(-.8, .8) * q.limits.v_max;
            if (!jerk) q.limits.j_max = INFINITY;
        }
        return all;
    }

    static motion_input single(const motion_joint &q) { return motion_input{q.control, q.current, q.target, q.limits}; }
};

// Preserve the outside-start timing corpus by consuming its original sample-time draws.
template <size_t N> static bool outside_sample_time(const std::array<motion_joint, N> &joints) {
    return std::all_of(joints.begin(), joints.end(), [](const motion_joint &q) {
        const auto &l = q.limits;
        if (l.v_min == 0 || std::isinf(l.j_max)) return true;
        // The generator's magnitudes are in [0.5, 100]. In units of 2^-53 they are exact
        // integers below 2^60, so both products (including the factor 2) fit in 128 bits.
        auto units = [](double x) -> unsigned __int128 {
            if (!(0.5 <= x && x <= 100)) std::exit(2);
            return x * 0x1p53;
        };
        const auto peak = units(std::max(l.a_max, -l.a_min));
        return 2 * units(l.j_max) * (units(l.v_max) + units(-l.v_min)) >= peak * peak;
    });
}

// The library's control loop.
template <size_t N> struct Controlled {
    std::array<motion_joint, N> joints;
    motion_input in;
    motion_controller one{};
    motion_joints_head head{};
    std::array<motion_joint_place, N> places;

    Controlled(const std::array<motion_joint, N> &start, double cycle) : joints(start), in(Moves<N>::single(start[0])) {
        if ((N == 1 ? motion_controller_init(&one, cycle) : motion_joints_controller_init(&head, places.data(), N, cycle)) != MOTION_OK)
            std::exit(1);
    }
    void aim(size_t k, double target) {
        joints[k].target.p = target;
        if (k == 0) in.target.p = target;
    }
    const motion_state &state(size_t k) const { return N == 1 ? in.current : joints[k].current; }
    // One cycle, with the commanded state passed back.
    bool update(bool &planned) {
        bool ok;
        if (N == 1) {
            motion_output out;
            ok = motion_controller_update(&one, &in, &out) == MOTION_OK;
            if (ok) in.current = out.state;
            planned = ok && out.new_calculation;
        } else {
            std::array<motion_output, N> out;
            motion_joints_flags flags;
            ok = motion_joints_controller_update(&head, places.data(), N, joints.data(), N, nullptr, out.data(), N, &flags,
                                                 nullptr) == MOTION_OK;
            if (ok) for (size_t k = 0; k < N; ++k) joints[k].current = out[k].state;
            planned = ok && flags.new_calculation;
        }
        return ok;
    }
};

const double CYCLE = 0.005;  // of the control loops, in seconds

#ifdef WITHOUT_RUCKIG
// The loops that stay in the first millisecond of a motion: the first cycle, which plans, and 19 that follow. All joints have this jerk limit.
const double SHORT_CYCLE = 0.00005, SHORT_JERK = 7;

#ifdef OF_MAIN  // it may be from before this function: then each joint is a call
extern "C" uint32_t motion_moves_sample(const motion_move *, size_t, double, motion_state *, size_t) __attribute__((weak));
static const bool reads_all = motion_moves_sample != nullptr;
#else
static const bool reads_all = true;
#endif

template <size_t N> struct Versions : Moves<N> {
    std::vector<uint64_t> digests;  // of the bits of every answer
    size_t refused = 0, calls = 0;
    int rounds;
    double ns = 0;
    std::vector<std::array<motion_joint, N>> moves;
    std::vector<motion_input> inputs;
    std::vector<motion_trajectory> singles;
    std::vector<std::array<motion_move, N>> plans;
    std::vector<double> times;
    std::vector<std::array<motion_state, N>> states;

    void digest(double x) {
        uint64_t bits;
        std::memcpy(&bits, &x, sizeof bits);
        digests.back() = (digests.back() ^ bits) * 0x9E3779B97F4A7C15u;
        digests.back() ^= digests.back() >> 32;
    }
    void digest(const motion_state &s) { digest(s.p), digest(s.v), digest(s.a); }

    template <class Call> void measure(Call call) {
        if (rounds) {
            const double start = now();
            call();
            ns += now() - start - clock_ns;
        } else {
            CALLGRIND_TOGGLE_COLLECT;
            call();
            CALLGRIND_TOGGLE_COLLECT;
        }
    }

    static bool sampled(const motion_trajectory &one, const std::array<motion_move, N> &plan, double t, std::array<motion_state, N> &s, bool all = false) {
        if (all && reads_all) return motion_moves_sample(plan.data(), N, t, s.data(), N) == MOTION_OK;
        if (N == 1) return motion_sample(&one, t, &s[0]) == MOTION_OK;
        bool ok = true;
        for (size_t k = 0; k < N; ++k) ok &= motion_move_sample(&plan[k], t, &s[k]) == MOTION_OK;
        return ok;
    }

    void plan_or_sample(bool sample, bool all, bool speed, const std::string &start, bool jerk, bool last, size_t cases) {
        auto plan = [&](size_t i) {
            return N == 1 ? motion_plan(&inputs[i], &singles[i])
                          : motion_plan_joints(moves[i].data(), N, nullptr, plans[i].data(), N, nullptr, nullptr);
        };
        if (moves.empty()) {
            singles.resize(cases), plans.resize(cases), states.resize(cases);
            for (size_t i = 0; i < cases; ++i) {
                moves.push_back(this->joints(start, jerk));
                if (speed) for (motion_joint &q : moves[i]) q.control = MOTION_VELOCITY, q.target.v = this->draw(-1, 1) * q.limits.v_max;
                inputs.push_back(this->single(moves[i][0]));
                motion_span span{};
                if (plan(i) == MOTION_OK && (N == 1 ? motion_duration(&singles[i], &span.last)
                                                    : motion_moves_duration(plans[i].data(), N, &span)) != MOTION_OK)
                    std::exit(1);
                times.push_back(span.last * this->draw(0, 1));
            }
        }
        size_t errors = 0;
        measure([&] {
            if (sample) for (size_t i = 0; i < cases; ++i) errors += !sampled(singles[i], plans[i], times[i], states[i], all);
            else for (size_t i = 0; i < cases; ++i) errors += plan(i) != MOTION_OK;
        });
        calls += cases, refused += errors;
        if (!last) return;
        for (size_t i = 0; i < cases; ++i) {
            digests.push_back(0);
            motion_span span{};
            const bool ok = (N == 1 ? motion_duration(&singles[i], &span.last)
                                    : motion_moves_duration(plans[i].data(), N, &span)) == MOTION_OK;
            digest(ok ? span.last : -1);
            if (sample) for (const motion_state &s : states[i]) digest(s);
            else for (double part : {0.25, 0.5, 0.75}) {
                std::array<motion_state, N> s{};
                sampled(singles[i], plans[i], span.last * part, s);
                for (const motion_state &q : s) digest(q);
            }
        }
    }

    // From rest: the first cycle, which plans, and the 20 that follow it. In motion: the cycles of the loop next to Ruckig, a new target after
    // every 20 that follow.
    void loop(bool replan, bool moving, const std::string &start, bool jerk, bool brief, bool last, size_t cases) {
        for (size_t i = 0; i < cases; ++i) {
            Controlled<N> loop(this->joints(start, jerk, brief ? SHORT_JERK : 0), brief ? SHORT_CYCLE : CYCLE);
            if (last) digests.push_back(0);
            auto cycles = [&](bool wanted, int count) {
                std::array<motion_state, 20> states;
                size_t errors = 0, plans = 0;
                auto run = [&] {
                    for (int c = 0; c < count; ++c) {
                        bool planned;
                        errors += !loop.update(planned), plans += planned;
                        states[c] = loop.state(c % N);
                    }
                };
                if (wanted) measure(run), calls += count, refused += errors;
                else run();
                if (!last) return;
                digest(double(errors)), digest(double(plans));
                for (int c = 0; c < count; ++c) digest(states[c]);
                for (size_t k = 0; k < N; ++k) digest(loop.state(k));
            };
            cycles(replan && !moving, 1);
            for (int part = 0; part < (moving ? 5 : 1); ++part) {
                cycles(!replan, brief ? 19 : 20);
                if (!moving) continue;
                for (size_t k = 0; k < N; ++k) loop.aim(k, this->draw(-3, 3));
                cycles(replan, 1);
            }
        }
    }

    void run(const std::string &what, const std::string &start, bool jerk, size_t cases, unsigned long long seed) {
        std::vector<double> means;
        for (int round = -1; round < std::max(1, rounds); ++round) {  // round -1 warms up
            const bool last = round == std::max(1, rounds) - 1;
            const int asked = rounds;
            if (round < 0) rounds = 1;
            ns = 0, calls = refused = 0;
            if (what != "follow" && what != "replan") {
                if (round < 0) this->random.seed(seed);
                plan_or_sample(what != "plan" && what != "speed", what == "samples", what == "speed", start, jerk, last, cases);
            } else {
                this->random.seed(seed);
                loop(what == "replan", start == "moving", start == "short-moving" ? "moving" : "rest", jerk,
                     start.rfind("short", 0) == 0, last, cases);
            }
            rounds = asked;
            if (round >= 0 && rounds) means.push_back(ns / calls);
        }
        std::printf("{\"calls\": %zu, \"refused\": %zu, \"ns\": [", calls, refused);
        for (size_t i = 0; i < means.size(); ++i) std::printf("%s%.2f", i ? ", " : "", means[i]);
        std::printf("], \"answers\": [");
        for (size_t i = 0; i < digests.size(); ++i) std::printf("%s\"%016llx\"", i ? ", " : "", (unsigned long long)digests[i]);
        std::printf("]}\n");
    }
};
#else
static double sum = 0;  // keeps the answers from being removed

static void use(double p, double v, double a) { sum += p + v + a; }

// The calls of one side: per round the mean and the median call, and each call at its fastest round.
struct Side {
    std::vector<double> means, medians, best, round;
    double worst_seen = 0;
    void add(double ns) { round.push_back(std::max(0.0, ns - clock_ns)); }
    void end(bool warm_up, double mean) {
        if (!warm_up) {
            double total = 0;
            for (double x : round) total += x;
            means.push_back(mean > 0 ? mean : total / round.size());
            if (best.empty()) best = round;
            for (size_t i = 0; i < round.size(); ++i) best[i] = std::min(best[i], round[i]);
            std::sort(round.begin(), round.end());
            medians.push_back(round[round.size() / 2]);
            worst_seen = std::max(worst_seen, round.back());
        }
        round.clear();
    }
    void print(const char *name) {
        std::sort(best.begin(), best.end());
        std::printf(", \"%s\": {\"calls\": %zu, \"mean_ns\": [", name, best.size());
        for (size_t i = 0; i < means.size(); ++i) std::printf("%s%.2f", i ? ", " : "", means[i]);
        std::printf("], \"median_ns\": [");
        for (size_t i = 0; i < medians.size(); ++i) std::printf("%s%.0f", i ? ", " : "", medians[i]);
        std::printf("], \"p99_ns\": %.0f, \"slowest_ns\": %.0f, \"slowest_seen_ns\": %.0f}",
                    best[best.size() - 1 - best.size() / 100], best.back(), worst_seen);
    }
};

// The whole pass gives the mean, without the clock; a second pass gives each call.
template <class Call> static void pass(Side &side, size_t count, bool warm_up, Call call) {
    const double start = now();
    for (size_t i = 0; i < count; ++i) call(i);
    const double mean = (now() - start) / count;
    for (size_t i = 0; i < count; ++i) {
        const double t0 = now();
        call(i);
        side.add(now() - t0);
    }
    side.end(warm_up, mean);
}

struct Durations {
    size_t same = 0, longer = 0, shorter = 0;  // the library's, next to Ruckig's, to 1e-9 of it
    double largest = 0;
    bool add(double here, double ruckig) {
        const double off = (here - ruckig) / std::max(1e-3, ruckig);
        ++(std::fabs(off) <= 1e-9 ? same : off > 0 ? longer : shorter);
        largest = std::max(largest, std::fabs(off));
        return std::fabs(off) <= 1e-9;
    }
    void print(const char *name = "durations") const {
        std::printf(", \"%s\": {\"same\": %zu, \"longer\": %zu, \"shorter\": %zu, \"largest_relative\": %.3g}", name, same,
                    longer, shorter, largest);
    }
};

template <size_t N> struct Move {
    std::array<motion_joint, N> joints;
    ruckig::InputParameter<N> ruckig;
};

double greatest_position(ruckig::Trajectory<1> &trajectory);
double first_position(ruckig::Trajectory<1> &trajectory, double position);

template <size_t N> struct Compare : Moves<N> {
    using Moves<N>::random, Moves<N>::draw, Moves<N>::single;

    std::string what;
    bool returning() const { return what == "returning" || what == "returncycle"; }

    Move<N> move(const std::string &start, bool jerk) {
        Move<N> m;
        m.joints = this->joints(start, jerk, 0, what.find("simple") == 0);
        std::array<ruckig::Synchronization, N> modes{};
        std::array<double, N> low_v{}, low_a{};
        for (size_t i = 0; i < N; ++i) {
            motion_joint &q = m.joints[i];
            if (what == "sided" || returning()) {
                low_v[i] = q.limits.v_min = -q.limits.v_max * draw(1, 3);
                low_a[i] = q.limits.a_min = -q.limits.a_max * draw(1, 3);
            }
            if (what == "many" || start == "own") {
                const bool own = start == "own" || i % 4 == 3;
                modes[i] = own ? ruckig::Synchronization::None : ruckig::Synchronization::Time;
                if (own) q.mode = MOTION_INDEPENDENT;
            }
            if (what == "outside" || returning() || what == "back" || start == "outside") q.current.v = q.limits.v_max * draw(1.01, 1.5);
            m.ruckig.current_position[i] = q.current.p, m.ruckig.current_velocity[i] = q.current.v;
            m.ruckig.current_acceleration[i] = q.current.a, m.ruckig.target_position[i] = q.target.p;
            m.ruckig.target_velocity[i] = q.target.v, m.ruckig.target_acceleration[i] = 0;
            m.ruckig.max_velocity[i] = q.limits.v_max, m.ruckig.max_acceleration[i] = q.limits.a_max;
            if (jerk) m.ruckig.max_jerk[i] = q.limits.j_max;
        }
        if (what == "many" || start == "own") m.ruckig.per_dof_synchronization = modes;
        if (what == "sided" || returning()) {
            m.ruckig.min_velocity = low_v;
            m.ruckig.min_acceleration = low_a;
        }
        if (what == "stop") m.ruckig.control_interface = ruckig::ControlInterface::Velocity;
        return m;
    }

    void plan_or_sample(bool sample, const std::string &start, bool jerk, int rounds, size_t cases) {
        ruckig::Ruckig<N> otg;
        std::vector<Move<N>> moves;
        std::vector<std::array<motion_move, N>> plans;
        std::vector<ruckig::Trajectory<N>> trajectories;
        std::vector<double> times;
        std::vector<motion_input> inputs;
        std::vector<motion_trajectory> singles;
        size_t only_here = 0, only_ruckig = 0, neither = 0;
        Durations durations;
        double off = 0;
        const bool outside = what == "outside" || what == "returning";
        size_t narrow = 0;
        for (size_t i = 0; i < cases; ++i) {
            Move<N> m = move(start, jerk);
            std::array<motion_move, N> plan{};
            motion_trajectory one{};  // for one joint the call that is timed is motion_plan
            const motion_input in = single(m.joints[0]);
            ruckig::Trajectory<N> trajectory;
            const auto status = what == "stop" ? motion_stop(&in.current, &in.limits, &one) : N == 1 ? motion_plan(&in, &one)
                                       : motion_plan_joints(m.joints.data(), N, nullptr, plan.data(), N, nullptr, nullptr);
            const bool here = status == MOTION_OK;
            const bool there = int(otg.calculate(m.ruckig, trajectory)) >= 0;
            const bool sample_time = outside ? outside_sample_time(m.joints) : here && there;
            if (outside && !sample_time) ++narrow;
            const double fraction = sample_time ? draw(0, 1) : 0;
            if (!rounds) {
                std::printf("%u", unsigned(status));
                for (const auto &q : m.joints)
                    std::printf(" %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g",
                                q.current.p, q.current.v, q.current.a, q.target.p, q.limits.v_max, q.limits.a_max,
                                q.limits.j_max, q.limits.v_min, q.limits.a_min);
                std::puts("");
                continue;
            }
            if (!here || !there) { ++(here ? only_here : there ? only_ruckig : neither); continue; }
            motion_span span;
            if ((N == 1 ? motion_duration(&one, &span.last) : motion_moves_duration(plan.data(), N, &span)) != MOTION_OK)
                std::exit(1);
            durations.add(span.last, trajectory.get_duration());
            const double t = (what.find("first") != std::string::npos ? std::min(span.last, CYCLE) : span.last) * fraction;
            if (sample && std::fabs(span.last - trajectory.get_duration()) <= 1e-9) {
                std::array<double, N> p, v, a;
                trajectory.at_time(t, p, v, a);
                for (size_t k = 0; k < N; ++k) {
                    motion_state s;
                    if ((N == 1 ? motion_sample(&one, t, &s) : motion_move_sample(&plan[k], t, &s)) != MOTION_OK) std::exit(1);
                    off = std::max(off, std::fabs(s.p - p[k]));
                }
            }
            moves.push_back(m), times.push_back(t), inputs.push_back(in);
            if (sample) plans.push_back(plan), singles.push_back(one), trajectories.push_back(trajectory);
        }
        if (!rounds) return;
        if (outside) {
            if (moves.size() != cases) {
                std::fprintf(stderr, "Only %zu of %zu outside starts answered by both libraries\n", moves.size(), cases);
                std::exit(1);
            }
            std::printf(", \"narrow\": %zu", narrow);
        }
        if (moves.empty()) {
            std::fprintf(stderr, "No common answers: library alone %zu, Ruckig alone %zu, neither %zu\n",
                         only_here, only_ruckig, neither);
            std::exit(1);
        }
        std::vector<std::array<motion_axis, N>> axes(moves.size());
        for (size_t i = 0; i < moves.size(); ++i)
            for (size_t k = 0; k < N; ++k)
                axes[i][k] = motion_axis{moves[i].joints[k].current.p, moves[i].joints[k].target.p, moves[i].joints[k].limits};

        const bool include_plan = what == "planextrema" || what == "planposition" || what == "planspeed";
        const bool is_extrema = what == "extrema" || what == "planextrema";
        const bool is_position = what == "position" || what == "planposition";
        const bool is_speed = what == "speed" || what == "planspeed";
        const bool is_stop = what == "stop";
        const bool is_batch = what.find("batch") != std::string::npos;
        Side here, there, at_rest;
        const bool with_axes = what == "plan" && N > 1 && start == "rest" && jerk;
        size_t errors = 0;  // a call that fails leaves its answer unwritten, so only the others are used
        auto library = [&](size_t i) {
            motion_trajectory fresh;
            if (include_plan && motion_plan(&inputs[i], &fresh) != MOTION_OK) {
                ++errors;
                return;
            }
            if (is_stop) {
                motion_trajectory out;
                if (motion_stop(&inputs[i].current, &inputs[i].limits, &out) == MOTION_OK) sum += out.row;
                else ++errors;
            } else if (is_batch) {
                std::array<motion_state, N> states;
                if (motion_moves_sample(plans[i].data(), N, times[i], states.data(), N) != MOTION_OK) ++errors;
                else for (auto s : states) use(s.p, s.v, s.a);
            } else if (is_extrema) {
                motion_range range;
                if (motion_extrema(include_plan ? &fresh : &singles[i], &range) == MOTION_OK) sum += range.greatest;
                else ++errors;
            } else if (is_position || is_speed) {
                motion_instant hit;
                const auto status = is_position
                    ? motion_first_time_at(include_plan ? &fresh : &singles[i], (inputs[i].current.p + inputs[i].target.p) / 2, 0, &hit)
                    : motion_first_time_at_speed(include_plan ? &fresh : &singles[i], inputs[i].current.v / 2, 0, &hit);
                if (status == MOTION_OK) sum += hit.time;
                else ++errors;
            } else if (sample) {
                for (size_t k = 0; k < N; ++k) {
                    motion_state s;
                    const auto status = N == 1 ? motion_sample(&singles[i], times[i], &s)
                                               : motion_move_sample(&plans[i][k], times[i], &s);
                    if (status == MOTION_OK) use(s.p, s.v, s.a);
                    else ++errors;
                }
            } else if (N == 1) {
                motion_trajectory out;
                if (motion_plan(&inputs[i], &out) == MOTION_OK) sum += out.row;
                else ++errors;
            } else {
                std::array<motion_move, N> out;
                if (motion_plan_joints(moves[i].joints.data(), N, nullptr, out.data(), N, nullptr, nullptr) == MOTION_OK)
                    sum += out[N - 1].shared;
                else ++errors;
            }
        };
        auto axes_call = [&](size_t i) {
            std::array<motion_trajectory, N> out;
            if (motion_plan_axes(axes[i].data(), N, 0, out.data(), N) == MOTION_OK) sum += out[N - 1].row;
            else ++errors;
        };
        Durations axes_durations;
        ruckig::Trajectory<N> planned;
        for (size_t i = 0; with_axes && i < moves.size(); ++i) {
            std::array<motion_trajectory, N> out;
            double longest = 0, seconds;
            if (motion_plan_axes(axes[i].data(), N, 0, out.data(), N) != MOTION_OK) std::exit(1);
            for (const auto &q : out) {
                if (motion_duration(&q, &seconds) != MOTION_OK) std::exit(1);
                longest = std::max(longest, seconds);
            }
            if (int(otg.calculate(moves[i].ruckig, planned)) < 0) std::exit(1);
            axes_durations.add(longest, planned.get_duration());
        }
        auto other = [&](size_t i) {
            if constexpr (N == 1) {
                if (include_plan && int(otg.calculate(moves[i].ruckig, planned)) < 0) {
                    ++errors;
                    return;
                }
                if (is_extrema) { sum += greatest_position(include_plan ? planned : trajectories[i]); return; }
                if (is_position) {
                    sum += first_position(include_plan ? planned : trajectories[i], (inputs[i].current.p + inputs[i].target.p) / 2);
                    return;
                }
            }
            if (sample) {
                std::array<double, N> p, v, a;
                trajectories[i].at_time(times[i], p, v, a);
                for (size_t k = 0; k < N; ++k) use(p[k], v[k], a[k]);
            } else {
                if (int(otg.calculate(moves[i].ruckig, planned)) >= 0) sum += planned.get_duration();
                else ++errors;
            }
        };
        for (int round = -1; round < rounds; ++round)
            for (int turn = 0; turn < 2; ++turn) {
                if ((turn + round) & 1) pass(here, moves.size(), round < 0, library);
                else if (!is_speed) pass(there, moves.size(), round < 0, other);
                if (turn && with_axes) pass(at_rest, moves.size(), round < 0, axes_call);
            }
        std::printf(", \"cases\": %zu, \"only_library_answers\": %zu, \"only_ruckig_answers\": %zu, \"neither_answers\": %zu, "
                    "\"errors\": %zu", cases, only_here, only_ruckig, neither, errors);
        if (sample) std::printf(", \"largest_position_difference\": %.3g", off);
        durations.print();
        here.print("library");
        if (!is_speed) there.print("ruckig");
        if (with_axes) axes_durations.print("durations_plan_axes"), at_rest.print("library_plan_axes");
        if (errors) std::exit(1);
    }

    // One initial calculation and the next hundred calls, without a change of target.
    void initial(bool jerk, int rounds, size_t cases, unsigned long long seed) {
        Side follow[2], plan[2];
        for (int round = -1; round < rounds; ++round) {
            for (int turn = 0; turn < 2; ++turn) {
                random.seed(seed);
                const int side = (turn + round + 2) % 2;
                for (size_t i = 0; i < cases; ++i) {
                    Move<N> m = move(what == "back" || returning() ? "moving" : "rest", jerk);
                    Controlled<N> loop(m.joints, CYCLE);
                    ruckig::Ruckig<N> otg{CYCLE};
                    ruckig::OutputParameter<N> answer;
                    for (int step = 0; step <= 100; ++step) {
                        if (step == 1 && what == "changed") {
                            otg.delta_time = CYCLE / 2;
                            if ((N == 1 ? motion_controller_set_cycle(&loop.one, otg.delta_time)
                                 : motion_joints_controller_set_cycle(&loop.head, loop.places.data(), N, otg.delta_time)) != MOTION_OK)
                                std::exit(1);
                        }
                        bool planned = false;
                        const double begin = now();
                        if (side) {
                            if (int(otg.update(m.ruckig, answer)) < 0) std::exit(1);
                            planned = answer.new_calculation;
                            answer.pass_to_input(m.ruckig);
                        } else if (!loop.update(planned)) std::exit(1);
                        const double elapsed = now() - begin;
                        if (planned != (step == 0)) std::exit(1);
                        (step ? follow : plan)[side].add(elapsed);
                    }
                }
                follow[side].end(round < 0, 0);
                plan[side].end(round < 0, 0);
            }
        }
        std::printf(", \"cases\": %zu", cases);
        follow[0].print("library_follows"), follow[1].print("ruckig_follows");
        plan[0].print("library_plans"), plan[1].print("ruckig_plans");
    }

    // A control loop with a cycle of 5 ms: 20 cycles that follow, then a new target at rest in one cycle, five times.
    void loop(bool jerk, int rounds, size_t cases, unsigned long long seed) {
        Side follow, plan, follow_ruckig, plan_ruckig;
        Durations durations;
        size_t errors = 0, errors_ruckig = 0, unexpected = 0;
        std::string differing;  // the requests whose durations differ
        for (int round = -1; round < rounds; ++round)
            for (int turn = 0; turn < 2; ++turn) {
                random.seed(seed);
                const bool here = (turn + round) & 1;
                for (size_t i = 0; i < cases; ++i) {
                    Move<N> m = move("rest", jerk);
                    Controlled<N> loop(m.joints, CYCLE);
                    ruckig::Ruckig<N> otg{CYCLE};
                    ruckig::OutputParameter<N> answer;
                    // One cycle, with the commanded state passed back. True if it planned.
                    auto update = [&](double &ns) {
                        bool planned = false, ok = false;
                        const double t0 = now();
                        if (!here) {
                            ok = int(otg.update(m.ruckig, answer)) >= 0;
                            planned = answer.new_calculation;
                            if (ok) answer.pass_to_input(m.ruckig);
                        } else ok = loop.update(planned);
                        ns = now() - t0;
                        if (!ok) ++(here ? errors : errors_ruckig);
                        return planned;
                    };
                    double ns;
                    update(ns);
                    for (int part = 0; part < 5; ++part) {
                        for (int k = 0; k < 20; ++k) {
                            unexpected += update(ns);
                            (here ? follow : follow_ruckig).add(ns);
                        }
                        for (size_t k = 0; k < N; ++k) {
                            const double target = draw(-3, 3);
                            loop.aim(k, target), m.ruckig.target_position[k] = target;
                        }
                        ruckig::InputParameter<N> same = m.ruckig;  // the durations are compared from the library's state
                        for (size_t k = 0; k < N; ++k) {
                            const motion_state &s = loop.state(k);
                            same.current_position[k] = s.p, same.current_velocity[k] = s.v, same.current_acceleration[k] = s.a;
                        }
                        unexpected += !update(ns);
                        (here ? plan : plan_ruckig).add(ns);
                        if (round >= 0 || !here) continue;
                        ruckig::Trajectory<N> trajectory;
                        if (int(otg.calculate(same, trajectory)) < 0) { ++errors_ruckig; continue; }
                        std::array<motion_move, N> motions;
                        for (size_t k = 0; k < N; ++k) motions[k] = N == 1 ? loop.one.place[0].now.motion : loop.places[k].now.motion;
                        motion_span span;
                        if (motion_moves_duration(motions.data(), N, &span) != MOTION_OK) std::exit(1);
                        if (durations.add(span.last, trajectory.get_duration())) continue;
                        char row[400];
                        std::snprintf(row, sizeof row, "%s{\"library\": %.17g, \"ruckig\": %.17g, \"joints_p_v_a_target_v_a_j\": [",
                                      differing.empty() ? "" : ", ", span.last, trajectory.get_duration());
                        differing += row;
                        for (size_t k = 0; k < N; ++k) {
                            std::snprintf(row, sizeof row, "%s[%.17g, %.17g, %.17g, %.17g, %.17g, %.17g, %.17g]", k ? ", " : "",
                                          same.current_position[k], same.current_velocity[k], same.current_acceleration[k],
                                          same.target_position[k], same.max_velocity[k], same.max_acceleration[k], same.max_jerk[k]);
                            differing += row;
                        }
                        differing += "]}";
                    }
                }
                (here ? follow : follow_ruckig).end(round < 0, 0);
                (here ? plan : plan_ruckig).end(round < 0, 0);
            }
        std::printf(", \"cases\": %zu, \"errors\": %zu, \"errors_ruckig\": %zu, \"unexpected\": %zu", cases, errors, errors_ruckig,
                    unexpected);
        std::printf(", \"differing\": [%s]", differing.c_str());
        durations.print();
        follow.print("library_follows"), follow_ruckig.print("ruckig_follows");
        plan.print("library_plans"), plan_ruckig.print("ruckig_plans");
        if (errors || errors_ruckig || unexpected) std::exit(1);
    }
};

template <size_t N> static void compare(char **arg) {
    const std::string what = arg[2], start = arg[4];
    const unsigned long long seed = std::strtoull(arg[8], nullptr, 10);
    Compare<N> c;
    c.random.seed(seed);
    c.what = what;
    const bool jerk = std::string(arg[5]) == "jerk";
    const int rounds = std::atoi(arg[6]), cases = std::atoi(arg[7]);
    if constexpr (N > 16) {
        if (what != "many") std::exit(2);
        c.initial(jerk, rounds, cases, seed);
    } else if (what == "loop") c.loop(jerk, rounds, cases, seed);
    else if (what == "changed" || what == "back" || what == "returncycle" || what == "simpleloop") c.initial(jerk, rounds, cases, seed);
    else {
        const bool read = what.find("sample") != std::string::npos || what.find("batch") != std::string::npos;
        c.plan_or_sample(read || what == "extrema" || what == "position" || what == "speed", start, jerk, rounds, cases);
    }
}

#endif

static void time_the_clock() {
    std::vector<double> pairs(100001);
    for (double &x : pairs) { const double t = now(); x = now() - t; }
    std::sort(pairs.begin(), pairs.end());
    clock_ns = pairs[pairs.size() / 2];
}

#ifdef WITHOUT_RUCKIG
template <size_t N> static void versions(char **arg) {
    Versions<N> v;
    v.rounds = std::atoi(arg[5]);
    v.run(arg[1], arg[3], std::string(arg[4]) == "jerk", std::atoi(arg[6]), std::strtoull(arg[7], nullptr, 10));
}

template <size_t N> static void starts(char **arg) {
    Moves<N> source;
    source.random.seed(std::strtoull(arg[8], nullptr, 10));
    const bool sided = std::string(arg[2]) == "returning";
    for (int i = 0; i < std::atoi(arg[7]); ++i) {
        auto joints = source.joints(arg[4], std::string(arg[5]) == "jerk");
        for (auto &q : joints) {
            auto &l = q.limits;
            if (sided) {
                l.v_min = -l.v_max * source.draw(1, 3);
                l.a_min = -l.a_max * source.draw(1, 3);
            }
            q.current.v = l.v_max * source.draw(1.01, 1.5);
        }
        motion_trajectory one{};
        std::array<motion_move, N> plan{};
        const motion_input in = source.single(joints[0]);
        const auto status = N == 1 ? motion_plan(&in, &one)
                                   : motion_plan_joints(joints.data(), N, nullptr, plan.data(), N, nullptr, nullptr);
        std::printf("%u", unsigned(status));
        for (const auto &q : joints)
            std::printf(" %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g",
                        q.current.p, q.current.v, q.current.a, q.target.p, q.limits.v_max, q.limits.a_max,
                        q.limits.j_max, q.limits.v_min, q.limits.a_min);
        std::puts("");
        if (outside_sample_time(joints)) source.draw(0, 1);
    }
}

int main(int argc, char **argv) {
    if (argc == 9 && std::string(argv[1]) == "starts") {
        if (std::string(argv[3]) == "1") starts<1>(argv);
        else if (std::string(argv[3]) == "7") starts<7>(argv);
        else return 2;
        return 0;
    }
    if (argc != 8) return 2;
    time_the_clock();
    const int joints = std::atoi(argv[2]);
    if (joints == 1 && std::string(argv[1]) == "samples") return 2;  // one joint is a motion_trajectory here
    if (joints == 1) versions<1>(argv);
    else if (joints == 4) versions<4>(argv);
    else if (joints == 7) versions<7>(argv);
    else return 2;
}
#else
int main(int argc, char **argv) {
    if (argc == 9 && std::string(argv[1]) == "starts") {
        if (std::string(argv[6]) != "0" || std::string(argv[4]) != "moving" ||
            (std::string(argv[2]) != "outside" && std::string(argv[2]) != "returning")) return 2;
        if (std::string(argv[3]) == "1") compare<1>(argv);
        else if (std::string(argv[3]) == "7") compare<7>(argv);
        else return 2;
        return 0;
    }
    if (argc == 9 && std::string(argv[1]) == "compare") {
        time_the_clock();
        std::printf("{\"what\": \"%s\", \"joints\": %s, \"start\": \"%s\", \"limits\": \"%s\", \"rounds\": %s, \"seed\": %s, "
                    "\"clock_ns\": %.1f", argv[2], argv[3], argv[4], argv[5], argv[6], argv[8], clock_ns);
        const int joints = std::atoi(argv[3]);
        if (joints == 1) compare<1>(argv);
        else if (joints == 2) compare<2>(argv);
        else if (joints == 16) compare<16>(argv);
        else if (joints == 32) compare<32>(argv);
        else if (joints == 43) compare<43>(argv);
        else if (joints == 128) compare<128>(argv);
        else if (joints == 3) compare<3>(argv);
        else if (joints == 6) compare<6>(argv);
        else if (joints == 7) compare<7>(argv);
        else return 2;
        std::printf("}\n");
        std::fprintf(stderr, "checksum %g\n", sum);
        return 0;
    }
    if (argc != 3) return 2;
    const int runs = std::atoi(argv[1]), reps = std::atoi(argv[2]);
    std::map<std::string, std::vector<motion_input>> kinds;
    char kind[32];
    motion_input in;
    while (std::scanf("%31s %u %lf %lf %lf %lf %lf %lf %lf %lf %lf", kind, &in.control, &in.current.p, &in.current.v,
                      &in.current.a, &in.target.p, &in.target.v, &in.target.a, &in.limits.v_max, &in.limits.a_max,
                      &in.limits.j_max) == 11)
        kinds[kind].push_back(in);

    const int samples = 100;
    for (auto &[name, cases] : kinds) {
        std::vector<motion_trajectory> plans(cases.size());
        std::vector<double> durations(cases.size()), best(cases.size(), 1e300);
        for (int run = -1; run < runs; ++run) {  // run -1 warms up
            double plan_ns = 0;
            for (size_t i = 0; i < cases.size(); ++i) {
                double start = now();
                for (int r = 0; r < reps; ++r)
                    if (motion_plan(&cases[i], &plans[i]) != MOTION_OK) return 1;
                double each = (now() - start) / reps;
                plan_ns += each;
                if (run >= 0) best[i] = std::min(best[i], each);
                if (motion_duration(&plans[i], &durations[i]) != MOTION_OK) return 1;
            }
            double start = now();
            for (size_t i = 0; i < cases.size(); ++i)
                for (int k = 0; k < samples; ++k) {
                    motion_state s;
                    if (motion_sample(&plans[i], durations[i] * k / samples, &s) != MOTION_OK) return 1;
                    sum += s.p + s.v + s.a;
                }
            double sample_ns = (now() - start) / (samples * cases.size());
            if (run >= 0) std::printf("%s %zu %.17g %.17g\n", name.c_str(), cases.size(), plan_ns / cases.size(), sample_ns);
        }
        std::printf("%s slowest %.17g\n", name.c_str(), *std::max_element(best.begin(), best.end()));
    }
    std::fprintf(stderr, "checksum %g\n", sum);
}
#endif
