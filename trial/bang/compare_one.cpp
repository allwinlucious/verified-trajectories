// The one program of one.hpp next to the library and Ruckig.
//     compare_one LIB answers|least|cycles|time|count|show JOINTS KIND CASES SEED     least, cycles: with a least duration, or a whole number of cycles
// KIND: rest, moving, through, accel (all accelerations at the start and the end), tie, stiff and soft (the jerk limit over many powers of ten), same (accelerations
// of one sign, where the speed has a gap of its own), wide (all limits over ten powers of ten), onway (asked again from a state on the way), back (a start outside of
// the limits), noaccel, nospeed, jumps (a speed limit alone), mixed (any of these in one group, and joints that only change their speed); with a
//     compare_one LIB limit CASES SEED                      limit of the jerk, or with "free" in front none, and with "sided" other limits downwards
//     compare_one LIB speed CASES SEED                      control of the speed
// answers also follows each motion through its phases in 113 bits: how far it misses the target and passes the limits.
#include <dlfcn.h>
#include <quadmath.h>
#include <valgrind/callgrind.h>

#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <random>
#include <ruckig/ruckig.hpp>
#include <string>
#include <vector>

#include "motion.h"
#include "one.hpp"

typedef __float128 Q;
using one::Ask;

static decltype(&motion_plan) plan_one;
static decltype(&motion_duration) duration;
static decltype(&motion_plan_joints) plan_all;
static decltype(&motion_moves_duration) durations;
static decltype(&motion_sample) sample;

static double now() {
    timespec t;
    clock_gettime(CLOCK_MONOTONIC_RAW, &t);
    return 1e9 * t.tv_sec + t.tv_nsec;
}

struct Draw {
    std::mt19937_64 random;
    double in(double low, double high) { return low + (high - low) * ((random() >> 11) * 0x1p-53); }
    Ask joint(std::string kind) {
        bool free = kind.rfind("free", 0) == 0;
        if (free) kind = kind.substr(4);
        if (kind == "mixed") {
            const char *any[] = {"moving", "through", "accel", "back", "noaccel", "nospeed", "jumps", "freethrough", "freerest", "stiff", "speed", "freespeed", "sidedaccel", "same"};
            return joint(any[random() % 14]);
        }
        if (kind == "jumps") {
            Ask q = joint("freerest");
            q.A = q.down = INFINITY;
            return q;
        }
        if (kind == "speed" || kind == "noaccel" || kind == "nospeed") {
            Ask q = joint(free ? "freethrough" : random() & 1 ? "accel" : "through");
            if (kind == "speed") q.speed = true;
            if (kind == "noaccel") q.A = q.down = INFINITY;
            if (kind == "nospeed") q.V = q.low = INFINITY;
            return q;
        }
        if (kind == "back") {
            Ask q = joint(free ? "freethrough" : random() & 1 ? "accel" : "through");
            if (free || random() & 1) q.v0 = std::copysign(q.V * in(1.01, 3), q.v0);
            else q.a0 = std::copysign(q.A * in(1.01, 2), q.a0 + q.v0);
            return q;
        }
        bool sided = kind.rfind("sided", 0) == 0;  // other limits downwards
        if (sided) kind = kind.substr(5);
        for (;;) {
            Ask q{};
            q.V = in(.5, 3), q.A = in(1, 10), q.e = free ? 0 : 1 / in(5, 100), q.p0 = in(-3, 3), q.pf = in(-3, 3);
            q.low = q.V, q.down = q.A;
            if (sided) q.low *= in(.3, 2), q.down *= in(.3, 2);
            if (kind == "wide") {
                q.V = q.low = std::pow(10, in(-5, 5)), q.A = q.down = q.V * std::pow(10, in(-2, 3)), q.e = free ? 0 : q.A * q.A < 1e10 * q.V ? std::pow(10, in(-4, 2)) * q.V / (q.A * q.A) : 0;
                if (!free && !(q.e > 1e-9 && q.e < 1e6)) continue;
                if (!(q.A > 1e-6 && q.A < 1e9)) continue;
                q.pf = q.p0 + in(-1, 1) * std::pow(10, in(-6, 2)) * q.V * q.V / q.A;
                if (!free && random() & 1) q.a0 = in(-.9, .9) * std::fmin(q.A, std::sqrt(q.V / q.e)), q.af = in(-.9, .9) * std::fmin(q.A, std::sqrt(q.V / q.e));
            }
            if (kind != "rest") q.v0 = in(-.8, .8) * q.V;
            if (kind != "rest" && kind != "moving") q.vf = in(-.8, .8) * q.V;
            if (kind == "accel") q.a0 = in(-.8, .8) * q.A, q.af = in(-.8, .8) * q.A;
            if (kind == "stiff") q.e = std::pow(10, in(-8.9, -2)), q.a0 = in(-.8, .8) * q.A * (random() & 1), q.af = in(-.8, .8) * q.A * (random() & 1);
            if (kind == "soft") q.e = std::pow(10, in(-1, 2)), q.A = q.down = in(1, 1000), q.a0 = in(-1, 1) * std::sqrt(q.V / q.e), q.af = in(-1, 1) * std::sqrt(q.V / q.e);
            if (kind == "soft" && std::fmax(std::fabs(q.a0), std::fabs(q.af)) > q.A) continue;
            if (kind == "same") {  // equal signs of the accelerations, and a small change of the speed: the speed itself has a gap there
                q.a0 = in(.1, 1) * q.A * (random() & 1 ? 1 : -1), q.af = in(.1, 1) * std::copysign(q.A, q.a0);
                q.vf = q.v0 + (q.a0 + q.af) * std::fabs(q.af - q.a0) * q.e / 2 * in(.5, 1.5) + q.a0 * std::fabs(q.a0) * q.e * in(-1, 1), q.pf = q.p0 + in(-1, 1) * std::pow(10, in(-4, 0));
            }
            if (kind == "tie") {
                if (q.v0 * q.vf <= 0) continue;
                double T = one::soonest(q);
                q.pf = q.p0 + (q.v0 + q.vf) / 2 * T * (1 + (in(-1, 1) > 0 ? 1 : -1) * std::pow(10, in(-9, -3)));
            }
            double s = q.v0 + q.a0 * std::fabs(q.a0) * q.e / 2, r = q.vf - q.af * std::fabs(q.af) * q.e / 2;
            if (s < q.V && r < q.V && s > -q.low && r > -q.low && q.v0 < q.V && q.vf < q.V && q.v0 > -q.low && q.vf > -q.low && q.a0 >= -q.down && q.af >= -q.down) return q;
        }
    }
};

static motion_joint told(const Ask &q) {
    motion_joint j{};
    j.mode = MOTION_TIME, j.control = q.speed ? MOTION_VELOCITY : MOTION_POSITION, j.current = {q.p0, q.v0, q.a0}, j.target = {q.pf, q.vf, q.af};
    j.limits.v_max = q.V, j.limits.a_max = q.A, j.limits.j_max = q.e > 0 ? 1 / q.e : INFINITY;
    if (q.low != q.V || q.down != q.A) j.limits.v_min = -q.low, j.limits.a_min = -q.down;
    return j;
}

// The furthest motion through its phases, in 113 bits: end position, end speed, the greatest speed and acceleration, and the shortest phase.
struct End { Q p, v, fast, steep, least; };
static End follow(const Ask &q, const one::Shape &m, double g, double T, double k) {  // k: by which the speed at the end goes past the target's
    Q e = q.e, a0 = g * q.a0, af = g * q.af, A = g > 0 ? q.A : q.down, B = g > 0 ? q.down : q.A, up = m.p, down = m.z, t = 0, p = 0, v = (Q)g * q.v0;
    End r{0, 0, 0, 0, 1};
    // How long p and -z are held follows from the end speed and the time. If the speed limit is reached, a hold at that speed is between them.
    const Q V = g > 0 ? q.V : q.low;
    bool level = m.w >= V * (1 - (Q)1e-15) && m.p >= 0 && m.z >= 0;
    Q h1, h2, c = 0, ramps = ((up - a0) + (up + down) + (af + down)) * e, D = (Q)g * (q.vf - (Q)q.v0) + k - (up * up - down * down + (af * af - a0 * a0) / 2) * e;
    if (level) {
        h1 = up > 0 ? (V - v - (up * up - a0 * a0 / 2) * e) / up : 0;
        h2 = down > 0 ? (V - (Q)g * q.vf - k - (down * down - af * af / 2) * e) / down : 0;
        c = T - ramps - h1 - h2;
    } else {
        Q hold = T - ramps;
        if (up < A && down < B) h1 = h2 = 0;
        else if (up < A) h1 = 0, h2 = hold;
        else if (down < B) h2 = 0, h1 = hold;
        else h1 = (hold * B + D) / (A + B), h2 = hold - h1;
    }
    Q J = e > 0 ? 1 / e : 0, a = a0;
    auto go = [&](Q len, Q j) {
        r.least = fminq(r.least, len);
        p += v * len + a * len * len / 2 + j * len * len * len / 6;
        v += a * len + j * len * len / 2;
        a += j * len, t += len;
        r.fast = fmaxq(r.fast, fmaxq(v / V, -v / (g > 0 ? q.low : q.V))), r.steep = fmaxq(r.steep, fmaxq(a / A, -a / B));
    };
    go((up - a0) * e, J), a = up, go(h1, 0);
    if (level || (up > 0 && down > 0)) go(up * e, -J), a = 0, go(c, 0), go(down * e, -J);
    else go((up + down) * e, -J);  // one ramp that does not pass 0
    a = -down, go(h2, 0), go((af + down) * e, J);
    r.p = p * g, r.v = v * g;
    return r;
}

template <size_t N> static int run(const std::string &what, const std::string &kind, size_t n, uint64_t seed) {
    Draw draw{std::mt19937_64(seed)};
    std::vector<Ask> all, ready;  // ready: from the end of the way back
    std::vector<motion_joint> joints;
    std::vector<motion_input> inputs;
    std::vector<ruckig::InputParameter<N>> theirs;
    ruckig::Ruckig<N> otg;
    ruckig::Trajectory<N> out;
    for (size_t i = 0; i < n; ++i) {
        ruckig::InputParameter<N> x;
        for (size_t k = 0; k < N; ++k) {
            Ask q = draw.joint(kind == "onway" ? k % 3 ? "through" : "accel" : kind);
            if (kind == "onway") {  // from a rounded state on the way of the library's own motion
                motion_joint j = told(q);
                motion_input in{j.control, j.current, j.target, j.limits};
                motion_trajectory t;
                double T;
                motion_state now;
                if (!plan_one(&in, &t) && !duration(&t, &T) && !sample(&t, T * draw.in(0, 1), &now)) q.p0 = now.p, q.v0 = now.v, q.a0 = now.a;
            }
            all.push_back(q), joints.push_back(told(q));
            inputs.push_back({joints.back().control, joints.back().current, joints.back().target, joints.back().limits});
            x.current_position[k] = q.p0, x.current_velocity[k] = q.v0, x.current_acceleration[k] = q.a0;
            x.target_position[k] = q.pf, x.target_velocity[k] = q.vf, x.target_acceleration[k] = q.af;
            x.max_velocity[k] = q.V, x.max_acceleration[k] = q.A, x.max_jerk[k] = joints.back().limits.j_max;
            if (kind.find("sided") != kind.npos) {
                if (!k) x.min_velocity.emplace(), x.min_acceleration.emplace();
                (*x.min_velocity)[k] = -q.low, (*x.min_acceleration)[k] = -q.down;
            }
        }
        theirs.push_back(x);
    }
    ready = all;
    const double raise = std::getenv("RAISE") ? std::atof(std::getenv("RAISE")) * 0x1p-42 : 0;  // as a share of what the spec grants
    auto prepare = [&](size_t i) {
        for (size_t k = 0; k < N; ++k) {
            ready[N * i + k] = raise > 0 ? one::raised(all[N * i + k], raise) : all[N * i + k];
            one::get_back(ready[N * i + k]);
        }
        return &ready[N * i];
    };
    motion_joints_settings asked{0, 0};
    const bool timed = what == "least" || what == "cycles";
    static one::One room[16];
    static one::Shape shapes[16][2];
    static double share[16];
    static motion_move moves[16];
    static motion_trajectory trajectory;
    auto library = [&](size_t i, bool whole) {
        double T = 0;
        if (N == 1 && !timed) return plan_one(&inputs[i], &trajectory) ? -1 : whole ? (duration(&trajectory, &T), T) : 0;
        motion_span s;
        return plan_all(&joints[N * i], N, timed ? &asked : nullptr, moves, N, nullptr, nullptr) ? -1 : whole ? (durations(moves, N, &s), s.last) : 0;
    };
    auto ruckigs = [&](size_t i) { return otg.calculate(theirs[i], out) == ruckig::Result::Working ? out.get_duration() : -1; };
    if (what == "count") {  // for callgrind --collect-atstart=no: the one program alone
        for (size_t i = 0; i < n; ++i) {
            CALLGRIND_TOGGLE_COLLECT;
            one::plan<true>(prepare(i), N, room, shapes, share);
            CALLGRIND_TOGGLE_COLLECT;
        }
        return 0;
    }
    if (what == "time") {
        double best[4] = {1e300, 1e300, 1e300, 1e300};
        static volatile double sink;
        const int again = std::max<int>(1, 2000 / (int)n);
        for (int round = 0; round < 30; ++round)
            for (int k = 0; k < 4; ++k) {
                double sum = 0, start = now();
                for (int a = 0; a < again; ++a)
                    for (size_t i = 0; i < n; ++i)
                        sum += k == 0   ? library(i, false)
                               : k == 1 ? one::plan<true>(prepare(i), N, room, shapes, share)
                               : k == 2 ? one::plan<false>(prepare(i), N, room, shapes, share)
                                        : ruckigs(i);
                best[k] = std::min(best[k], (now() - start) / (n * again)), sink = sink + sum;
            }
        std::printf("%zu %-12s library %7.1f  one, formulas %7.1f  one, halving %8.1f  ruckig %7.1f ns\n", N, kind.c_str(), best[0], best[1], best[2], best[3]);
        return 0;
    }
    const double allowed = std::getenv("ROOM") ? std::atof(std::getenv("ROOM")) * 0x1p-53 : 0;
    auto tell = [](const Ask *q) {
        for (size_t k = 0; k < N; ++k) std::printf("   {%.17g, %.17g, %.17g, %.17g, %.17g, %.17g, %.17g, %.17g, %.17g, %.17g, %.17g}%s lead %.17g\n", q[k].p0, q[k].v0, q[k].a0, q[k].pf, q[k].vf, q[k].af, q[k].V, q[k].A, q[k].e, q[k].low, q[k].down, q[k].speed ? " speed" : "", q[k].lead);
    };
    size_t odd = 0, later = 0, sooner = 0, none[4] = {}, longer = 0, shorter = 0, apart = 0, theirs_longer = 0, bad = 0;
    double off = 0, miss = 0, fast = 0, steep = 0, back = 0;
    for (size_t i = 0; i < n; ++i) {
        const Ask *q = prepare(i);
        if (timed) {
            asked = {0, 0};
            const double T = one::plan<true>(q, N, room, shapes, share);
            if (T < 0) continue;
            asked = what == "least" ? motion_joints_settings{T * draw.in(.9, 2), 0} : motion_joints_settings{0, std::fmin(std::fmax(T * draw.in(.003, .4), 1e-6), 1000)};
        }
        double L = library(i, true), S = one::plan<false>(q, N, room, shapes, share, asked.min_duration, asked.cycle, allowed), F = one::plan<true>(q, N, room, shapes, share, asked.min_duration, asked.cycle, allowed), R = ruckigs(i);
        none[0] += L < 0, none[1] += F < 0, none[2] += S < 0, none[3] += R < 0;
        if (F >= 0 && S >= 0) apart += std::fabs(F - S) > 1e-9 * F + 1e-12;
        if (F >= 0)
            for (size_t k = 0; k < N; ++k) {
                const double t = F - q[k].lead;
                if (q[k].speed || !(t > 0) || (q[k].e == 0 && !(q[k].A < INFINITY))) continue;
                End a = follow(q[k], shapes[k][0], 1, t, room[k].k), b = follow(q[k], shapes[k][1], -1, t, room[k].k);
                Q x = share[k], p = x * a.p + (1 - x) * b.p, v = x * a.v + (1 - x) * b.v;
                const double ends = std::fabs(q[k].v0) + std::fabs(q[k].vf) + (q[k].a0 * q[k].a0 + q[k].af * q[k].af) * q[k].e, far = std::fmax(ends, 2 * std::fabs(q[k].pf - q[k].p0) / t);
                double m = (double)(fmaxq(fabsq(p - ((Q)q[k].pf - q[k].p0)) - room[k].side[0].c, 0) / (far * t)), w = (double)(fabsq(v - q[k].vf) / far);
                if (a.least < -1e-6 * t || b.least < -1e-6 * t) ++odd;
                miss = std::max({miss, m, w}), fast = std::max(fast, (double)(fmaxq(a.fast, b.fast) - 1)), steep = std::max(steep, (double)(fmaxq(a.steep, b.steep) - 1));
                if (what == "show" && (a.least < -1e-9 || b.least < -1e-9))
                    std::printf("phase %.3g %.3g share %.3g T %.17g L %.17g p %.6g z %.6g w %.6g | %.6g %.6g %.6g\n   {%.17g, %.17g, %.17g, %.17g, %.17g, %.17g, %.17g, %.17g, %.17g, %.17g, %.17g}\n", (double)a.least, (double)b.least, share[k], F, L, shapes[k][0].p, shapes[k][0].z, shapes[k][0].w,
                                shapes[k][1].p, shapes[k][1].z, shapes[k][1].w, q[k].p0, q[k].v0, q[k].a0, q[k].pf, q[k].vf, q[k].af, q[k].V, q[k].A, q[k].e, q[k].low, q[k].down);
                if (what == "show" && (m > 1e-11 || w > 1e-11)) {
                    std::printf("miss %.3g %.3g share %.3g T %.17g L %.17g least %.3g %.3g | p %.6g z %.6g w %.6g over %.3g | p %.6g z %.6g w %.6g over %.3g\n", m, w, share[k], F, L, (double)a.least, (double)b.least, shapes[k][0].p, shapes[k][0].z, shapes[k][0].w, shapes[k][0].over, shapes[k][1].p, shapes[k][1].z, shapes[k][1].w, shapes[k][1].over);
                    tell(q);
                }
                back = std::max(back, (double)-fminq(a.least, b.least)), bad += m > 1e-11 || w > 1e-11;
            }
        if (L < 0 || F < 0) {
            if (what == "show" && (L < 0) != (F < 0)) {
                std::printf("library %.17g one %.17g halving %.17g ruckig %.17g\n", L, F, S, R);
                tell(q);
            }
            continue;
        }
        if (R >= 0) theirs_longer += R > F * (1 + 1e-9);
        double by = (F - L) / std::max(L, 1e-9);
        ++(F > L ? later : sooner), later -= F > L && F - L <= 0x1p-37 * L + 0x1p-39, sooner -= F <= L && L - F <= 0x1p-37 * L + 0x1p-39;
        if (std::fabs(by) <= 1e-9) off = std::max(off, std::fabs(by));
        else {
            ++(by > 0 ? longer : shorter);
            if (what == "show") {
                std::printf("library %.17g one %.17g halving %.17g ruckig %.17g\n", L, F, S, R);
                tell(q);
            }
        }
    }
    std::printf("%zu %-12s %zu | refused: library %zu one %zu halving %zu ruckig %zu | one against library: longer %zu, shorter %zu, else within %.0e; formulas and halving apart %zu | "
                "by more than 2^-37: %zu, %zu | misses by %.1f units (%zu past 1e-11), past V by %.0e, past A by %.0e, a phase of %.0e s (%zu odd) | ruckig longer %zu\n",
                N, kind.c_str(), n, none[0], none[1], none[2], none[3], longer, shorter, off, apart, later, sooner, miss * 0x1p53, bad, fast, steep, -back, odd, theirs_longer);
    return 0;
}

// Control of the speed with a jerk limit by bang.hpp, the program for the position without one, a derivative lower: one joint and seven. The stop is the row
// with the target 0. And by the formula of `soonest` for one joint, also without a jerk limit.
static int speed(size_t n, uint64_t seed) {
    Draw draw{std::mt19937_64(seed)};
    for (std::string kind : {"accel", "same", "stop", "stiff", "freethrough"})
        for (size_t N : {1, 7}) {
            size_t refused[2] = {}, longer = 0, shorter = 0, formula = 0, seen = 0;
            double off = 0;
            for (size_t i = 0; i < n; ++i) {
                Ask q[7]{};
                bang::Request r[7];
                motion_joint j[7];
                for (size_t k = 0; k < N; ++k) {
                    q[k] = draw.joint(kind == "stop" ? "accel" : kind);
                    if (kind == "stop") q[k].vf = q[k].af = 0;
                    r[k] = {q[k].v0, q[k].a0, q[k].vf, q[k].af, q[k].A, 1 / q[k].e};
                    j[k] = told(q[k]), j[k].control = MOTION_VELOCITY;
                }
                bang::Joint room[7];
                bang::Motion o[7];
                double L = -1, T = -1, F = one::soonest(q[0]);
                motion_trajectory t;
                motion_move m[7];
                motion_span span;
                motion_input in{j[0].control, j[0].current, j[0].target, j[0].limits};
                if (N == 1 ? !plan_one(&in, &t) && !duration(&t, &L) : !plan_all(j, N, nullptr, m, N, nullptr, nullptr) && !durations(m, N, &span)) L = N == 1 ? L : span.last;
                if (kind == "freethrough") {
                    T = 0;
                    for (size_t k = 0; k < N; ++k) T = std::fmax(T, one::soonest(q[k]));
                } else if (bang::plan(r, N, room, o) == bang::OK) T = o[0].T;
                refused[0] += L < 0, refused[1] += T < 0;
                if (L < 0 || T < 0) continue;
                ++seen, formula += N == 1 && std::fabs(F - L) > 1e-9 * L;
                if (std::fabs(T - L) > 1e-9 * L) ++(T > L ? longer : shorter);
                else off = std::max(off, std::fabs(T - L) / std::max(L, 1e-9));
            }
            std::printf("speed, %-11s %zu joints %zu | refused: library %zu trial %zu | longer %zu, shorter %zu, else within %.0e", kind.c_str(), N, seen, refused[0], refused[1], longer, shorter, off);
            if (N == 1) std::printf(" | the formula alone apart %zu", formula);
            std::printf("\n");
        }
    return 0;
}

// Seven joints on a line, next to one joint with the tightest limits, and in a group with others that are on none.
static int lines(size_t n, uint64_t seed) {
    constexpr size_t N = 7;
    Draw draw{std::mt19937_64(seed)};
    for (std::string kind : {"rest", "moving", "through", "accel", "soft", "tie", "back", "sidedaccel", "freethrough", "freetie"})
        for (size_t on : {N, (size_t)3}) {
            size_t refused[2] = {}, longer = 0, shorter = 0;
            double off = 0;
            for (size_t i = 0; i < n; ++i) {
                Ask q[N]{}, asked[N]{};
                double u[N];
                const Ask first = draw.joint(kind);
                size_t leads = 0;
                for (size_t k = 0; k < N; ++k) {
                    q[k] = draw.joint(kind);
                    if (k >= on) continue;
                    u[k] = k ? draw.in(-1, 1) : 1;  // the first has the largest numbers, so it leads
                    if (k && kind != "back") q[k].V *= draw.in(.5, 3), q[k].low = q[k].V, q[k].A *= draw.in(.5, 3), q[k].down = q[k].A;
                    if (k && kind == "sidedaccel") q[k].low *= draw.in(.3, 2), q[k].down *= draw.in(.3, 2);
                    q[k].p0 = u[k] * first.p0, q[k].v0 = u[k] * first.v0, q[k].a0 = u[k] * first.a0, q[k].pf = u[k] * first.pf, q[k].vf = u[k] * first.vf, q[k].af = u[k] * first.af;
                    if (!k) q[k] = first;
                    // Wide enough for the states: only the line is asked here.
                    const double c = std::fabs(u[k]), fast = c * std::fmax(std::fabs(first.v0) + first.a0 * first.a0 * q[k].e / 2, std::fabs(first.vf) + first.af * first.af * q[k].e / 2);
                    if (k) q[k].V = std::fmax(q[k].V, 1.1 * fast + c * first.V), q[k].low = std::fmax(q[k].low, 1.1 * fast + c * first.low), q[k].A = std::fmax(q[k].A, c * std::fmax(first.A, 1.01 * std::fmax(std::fabs(first.a0), std::fabs(first.af)))), q[k].down = std::fmax(q[k].down, q[k].A), q[k].e *= std::fmin(1, first.e > 0 ? first.e / std::fmax(q[k].e * c, 1e-300) : 1) * draw.in(.8, 1);
                }
                motion_joint j[N];
                for (size_t k = 0; k < N; ++k) j[k] = told(q[k]), j[k].mode = k < on ? MOTION_LINE : MOTION_TIME;
                size_t m = 0;
                asked[m++] = one::line(q, u, on, leads);
                for (size_t k = on; k < N; ++k) asked[m++] = q[k];
                for (size_t k = 0; k < m; ++k) one::get_back(asked[k]);
                motion_move out[N];
                motion_span span;
                const double L = !plan_all(j, N, nullptr, out, N, nullptr, nullptr) && !durations(out, N, &span) ? span.last : -1;
                one::One room[N];
                one::Shape shapes[N][2];
                double share[N];
                const double T = one::plan<true>(asked, m, room, shapes, share);
                refused[0] += L < 0, refused[1] += T < 0;
                if (L < 0 || T < 0) continue;
                if (std::fabs(T - L) > 1e-9 * L) ++(T > L ? longer : shorter);
                else off = std::max(off, std::fabs(T - L) / std::max(L, 1e-9));
            }
            std::printf("line, %-11s %zu of %zu joints on it, %zu | refused: library %zu trial %zu | longer %zu, shorter %zu, else within %.0e\n", kind.c_str(), on, N, n, refused[0], refused[1], longer, shorter, off);
        }
    return 0;
}

// The least time while the jerk limit grows, with the library: does it fall, and does it go to that without the limit?
static int limit(size_t n, uint64_t seed) {
    Draw draw{std::mt19937_64(seed)};
    auto time = [&](Ask q) {
        motion_joint j = told(q);
        if (q.e == 0) j.target.a = j.current.a = 0;
        motion_input in{j.control, j.current, j.target, j.limits};
        motion_trajectory t;
        double T = -1;
        return plan_one(&in, &t) || duration(&t, &T) ? -1. : T;
    };
    for (std::string kind : {"rest", "moving", "through", "accel", "tie, exactly", "outside"}) {
        size_t rises = 0, seen = 0;
        double worst[6] = {}, most = 0;
        for (size_t i = 0; i < n; ++i) {
            Ask q = draw.joint(kind == "tie, exactly" ? "through" : kind == "outside" ? "moving" : kind);
            if (kind == "tie, exactly") q.v0 = std::fabs(q.v0), q.vf = q.v0 / 2, q.A = q.down = 2, q.p0 = 0, q.pf = (q.v0 * q.v0 - q.vf * q.vf) / 4;
            if (kind == "outside") q.v0 = q.V * draw.in(1.1, 3);
            Ask free = q;
            free.e = 0;
            double T0 = time(free), last = INFINITY;
            if (T0 < 0) continue;
            ++seen;
            for (int k = 0; k < 6; ++k) {
                q.e = std::pow(10, -1. - k);
                if (std::fabs(q.v0) + q.a0 * q.a0 * q.e / 2 > q.V && kind != "outside") continue;
                if (std::fabs(q.vf) + q.af * q.af * q.e / 2 > q.V) continue;
                double T = time(q);
                if (T < 0) continue;
                if (T > last * (1 + 1e-10) + 1e-11) ++rises, most = std::max(most, T / last - 1);
                last = T, worst[k] = std::max(worst[k], std::fabs(T - T0) / (q.A * q.e));
            }
        }
        std::printf("%-13s %zu | longer with a greater J: %zu (by up to %.1e) | greatest |T(J) - T| over A / J, for J = 10 .. 10^6:", kind.c_str(), seen, rises, most);
        for (double x : worst) std::printf(" %.3g", x);
        std::printf("\n");
    }
    return 0;
}

int main(int argc, char **a) {
    void *h = argc > 4 ? dlopen(a[1], RTLD_NOW) : nullptr;
    if (!h) return std::fprintf(stderr, "compare_one LIB answers|time|show JOINTS KIND CASES SEED, or LIB speed|line|limit CASES SEED\n"), 1;
    plan_one = (decltype(plan_one))dlsym(h, "motion_plan"), duration = (decltype(duration))dlsym(h, "motion_duration");
    plan_all = (decltype(plan_all))dlsym(h, "motion_plan_joints"), durations = (decltype(durations))dlsym(h, "motion_moves_duration"), sample = (decltype(sample))dlsym(h, "motion_sample");
    if (!std::strcmp(a[2], "speed")) return speed(std::atol(a[3]), std::atol(a[4]));
    if (!std::strcmp(a[2], "line")) return lines(std::atol(a[3]), std::atol(a[4]));
    if (!std::strcmp(a[2], "limit")) return limit(std::atol(a[3]), std::atol(a[4]));
    return (std::atoi(a[3]) == 1 ? run<1> : run<7>)(a[2], a[4], std::atol(a[5]), std::atol(a[6]));
}
