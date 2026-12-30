// The trial of bang.hpp next to the library, through its C interface, and next to Ruckig, through its public C++ interface: the same seeded requests.
//     compare LIB answers JOINTS KIND CASES SEED    how far the durations differ, and what a judge in 113 bits says of both
//     compare LIB time    JOINTS KIND CASES SEED    ns a call, the smallest of 30 rounds that alternate
//     compare LIB count WHO JOINTS KIND CASES SEED  one round of trial, front, library, textbook, ruckig or none, for callgrind --collect-atstart=no
//     compare LIB records JOINTS KIND CASES SEED    how far states on the records of front.hpp and of the library, both sampled by the library, differ
//     compare LIB show    JOINTS KIND CASES SEED    prints the requests with the largest difference
// KIND: rest, moving (to rest), through (to a moving target), sampled and onward (on such a motion already), tie (one joint next to a jump), ties (all),
// speed (one joint outside), all (all outside), halved (moving, then all limits halved), and the hard ones: wide (limits, speeds and ways over many
// powers of ten), stop (a target a hair from where braking ends), limit (a peak a hair from the speed limit), short (ways and changes near nothing),
// far (outside by up to 10^9 times the limit).
#include <dlfcn.h>
#include <quadmath.h>
#include <valgrind/callgrind.h>

#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <random>
#include <string>
#include <vector>

#include "bang.hpp"
#include "front.hpp"
#ifdef RUCKIG
#include <ruckig/ruckig.hpp>
#endif

typedef __float128 Q;
using bang::Request;

static double now() {
    timespec t;
    clock_gettime(CLOCK_MONOTONIC_RAW, &t);
    return 1e9 * t.tv_sec + t.tv_nsec;
}

struct Library {
    decltype(&motion_plan) plan;
    decltype(&motion_duration) duration;
    decltype(&motion_plan_joints) joints;
    decltype(&motion_moves_duration) all;
    decltype(&motion_moves_sample) sample;
    decltype(&motion_sample) one;
    explicit Library(const char *path) {
        void *h = dlopen(path, RTLD_NOW);
        if (!h) std::fprintf(stderr, "%s\n", dlerror()), std::exit(1);
        plan = (decltype(plan))dlsym(h, "motion_plan"), duration = (decltype(duration))dlsym(h, "motion_duration");
        joints = (decltype(joints))dlsym(h, "motion_plan_joints"), all = (decltype(all))dlsym(h, "motion_moves_duration");
        sample = (decltype(sample))dlsym(h, "motion_moves_sample"), one = (decltype(one))dlsym(h, "motion_sample");
    }
};

// ---- The judge: the definition of the problem in 113 bits.

struct Exact { Q lead, d, v0, vf, V, A, room; };  // room: how much of the greatest speed times the time the way may be missed by

static Exact exact(const Request &r, Q room) {
    Exact e{0, (Q)r.pf - r.p0, r.v0, r.vf, r.V, r.A, room};
    if (fabsq(e.v0) > e.V * (1 + (Q)1e-12)) {
        Q to = r.v0 > 0 ? e.V : -e.V;
        e.lead = (fabsq(e.v0) - e.V) / e.A, e.d -= (e.v0 + to) / 2 * e.lead, e.v0 = to;
    } else if (fabsq(e.v0) > e.V) e.V = fabsq(e.v0);
    return e;
}

// How far it gets at most in the time T, and the greatest speed on that way.
static Q furthest(const Exact &e, Q T, bool down, Q &s) {
    Q a = down ? -e.v0 : e.v0, b = down ? -e.vf : e.vf, w = (a + b + e.A * T) / 2;
    s = fmaxq(fabsq(a), fabsq(b));
    if (w > e.V) return s = e.V, e.V * T - ((e.V - a) * (e.V - a) + (e.V - b) * (e.V - b)) / (2 * e.A);
    s = fmaxq(s, w);
    return (2 * w * w - a * a - b * b) / (2 * e.A);
}

static bool possible(const Exact &e, Q T) {
    T -= e.lead;
    if (T * e.A < fabsq(e.vf - e.v0)) return false;
    Q s, up = furthest(e, T, false, s);
    if (e.d > up + e.room * s * T) return false;
    Q low = -furthest(e, T, true, s);
    return e.d >= low - e.room * s * T;
}

// The first time that is possible for all: it is a ramp or the end of a blocked time. The ends are found by halving, the starts of the
// search by the turning points of the furthest way, so nothing is taken from the formulas of the trial.
static Q least(const std::vector<Exact> &all) {
    Q T = 0;
    for (auto &e : all) T = fmaxq(T, e.lead + fabsq(e.vf - e.v0) / e.A);
    for (int round = 0; round < 4 * (int)all.size() + 4; ++round) {
        bool moved = false;
        for (auto &e : all) {
            T += T * (Q)1e-30;
            if (possible(e, T)) continue;
            moved = true;
            // Where both ends move the same way the target comes back into reach only after the joint could have stood still.
            Q turn = e.lead + (fabsq(e.v0) + fabsq(e.vf)) / e.A, low = T, high;
            if (turn > T && !possible(e, turn)) low = turn;
            high = low + (Q)1e-9;
            while (!possible(e, high) && high < 1e5) high += (high - T);
            for (int i = 0; i < 110; ++i) {
                Q mid = (low + high) / 2;
                (possible(e, mid) ? high : low) = mid;
            }
            T = high;
        }
        if (!moved) break;
    }
    return T;
}

// What the motion of the trial misses its target by, in units of 2^-53 of its greatest speed times its duration, and whether it keeps the limits.
static double missed(const Request &r, const bang::Motion &o, bool &kept) {
    Q A = o.A, w = o.w, lead = o.lead, v = r.v0, T = (Q)o.T - lead, p = 0;
    if (lead > 0) {
        Q a = v > 0 ? -A : A;
        p += v * lead + a * lead * lead / 2, v += a * lead;
        v = r.v0 > 0 ? (Q)r.V : -(Q)r.V;
    }
    Q vf = o.vf, t1 = fabsq(w - v) / A, t3 = fabsq(vf - w) / A, s = fmaxq(fmaxq(fabsq(v), fabsq(vf)), fabsq(w));
    kept = fabsq(w) <= r.V * (1 + (Q)2e-12) && A <= r.A * (1 + (Q)2e-12) && T * A >= fabsq(vf - v) && fabsq(vf - r.vf) <= (Q)0x1p-51 * s;
    if (t1 + t3 <= T) p += (v + w) / 2 * t1 + (w + vf) / 2 * t3 + w * (T - t1 - t3);
    else if ((w - v) * (vf - w) >= 0) p += (v + vf) / 2 * T;  // one ramp, up to a rounding
    else {  // the two ramps meet before w
        Q up = w > v ? 1 : -1, top = (up * (v + vf) + A * T) / 2;
        p += up * (2 * top * top - v * v - vf * vf) / (2 * A);
    }
    if (s == 0 || T <= 0) return p == (Q)r.pf - r.p0 ? 0 : 1e300;
    Q miss = p - ((Q)r.pf - r.p0);
    miss = fmaxq(fabsq(miss) - (lead > 0 ? (Q)0x1p-52 * (fabsq((Q)r.p0) + fabsq((Q)r.pf) + fabsq((Q)r.v0) * lead) : 0), 0);
    return (double)(miss / (s * T) * (Q)0x1p53);
}

// ---- Requests, drawn as the measurements in ~/pc-sessions/speed draw them.

struct Draw {
    std::mt19937_64 random;
    double in(double low, double high) { return low + (high - low) * ((random() >> 11) * 0x1p-53); }
    double sign() { return random() & 1 ? 1 : -1; }
    Request joint(bool moving, bool through) {
        Request r{};
        r.V = in(.5, 3), r.A = in(1, 10), r.p0 = in(-3, 3), r.pf = in(-3, 3);
        if (moving) r.v0 = in(-.8, .8) * r.V;
        if (through) r.vf = in(-.8, .8) * r.V;
        return r;
    }
    Request tie() {
        for (;;) {
            Request r = joint(true, true);
            if (r.v0 * r.vf <= 0 || std::fmin(std::fabs(r.v0), std::fabs(r.vf)) < .02 * r.V) continue;
            r.pf = r.p0 + (r.v0 + r.vf) * std::fabs(r.vf - r.v0) / (2 * r.A) + (random() % 4 ? sign() * std::pow(10, in(-16, -9)) : 0);
            return r;
        }
    }
    double power(double low, double high) { return std::pow(10, in(low, high)); }
    Request hard(const std::string &kind) {
        Request r = joint(random() & 1, random() & 1);
        double hair = random() % 8 ? sign() * power(-17, -8) : 0;
        if (kind == "wide") {
            r.V = power(-5.9, 8.9), r.A = power(-5.9, 8.9), r.v0 = random() % 3 ? sign() * r.V * power(-9, 0) : 0, r.vf = random() % 3 ? sign() * r.V * power(-9, 0) : 0;
            if (random() % 4 == 0) r.vf = std::fmax(-r.V, std::fmin(r.V, r.v0 * (1 + sign() * power(-16, 0))));
            r.p0 = random() & 1 ? sign() * power(-9, 9) : 0;
            double one = (r.v0 + r.vf) * std::fabs(r.vf - r.v0) / (2 * r.A);
            r.pf = r.p0 + (random() & 1 ? sign() * power(-12, 9) : one * (1 + sign() * power(-17, 0)));
        }
        if (kind == "stop") {
            if (r.v0 == 0 && r.vf == 0) r.v0 = r.V * in(-1, 1);
            r.pf = r.p0 + (r.v0 * std::fabs(r.v0) + (r.vf * r.v0 >= 0 ? 1 : -1) * r.vf * std::fabs(r.vf)) / (2 * r.A) * (1 + hair);
        }
        if (kind == "limit") {
            double s = sign();
            r.pf = r.p0 + s * (r.V * r.V - (r.v0 * r.v0 + r.vf * r.vf) / 2) / r.A * (1 + hair);
            if (random() % 4 == 0) r.v0 = s * r.V * (1 - power(-16, -8));
        }
        if (kind == "short") {
            double size = power(-15, -3);
            r.vf = std::fmax(-r.V, std::fmin(r.V, r.v0 + sign() * size * r.A * in(0, 2) * (random() & 1)));
            r.pf = r.p0 + r.v0 * size * in(0, 2) + sign() * r.A * size * size * (random() & 1);
        }
        if (kind == "far") r.v0 = sign() * r.V * power(0, 3 + 6 * (double)(random() & 1));
        return r;
    }
    void out(Request &r) { r.v0 = sign() * r.V * (1 + std::pow(10, in(-6, 0))); }
};

static motion_joint told(const Request &r) {
    motion_joint q{};
    q.mode = MOTION_TIME, q.control = MOTION_POSITION;
    q.current = {r.p0, r.v0, 0}, q.target = {r.pf, r.vf, 0}, q.limits.v_max = r.V, q.limits.a_max = r.A, q.limits.j_max = INFINITY;
    return q;
}

template <size_t N> struct Cases {
    std::vector<Request> asked;  // N each
    std::vector<motion_joint> joints;
    std::vector<motion_input> inputs;
    size_t count;

    Cases(const Library &lib, const std::string &kind, size_t n, uint64_t seed) : count(n) {
        Draw draw{std::mt19937_64(seed)};
        while (asked.size() < N * n) {
            Request r[N];
            bool way = kind == "sampled" || kind == "onward";
            for (auto &x : r) x = kind == "ties" ? draw.tie() : draw.joint(kind != "rest", kind == "through" || kind == "onward" || kind == "tie");
            if (kind == "tie") r[draw.random() % N] = draw.tie();
            if (kind == "wide" || kind == "stop" || kind == "limit" || kind == "short" || kind == "far") for (auto &x : r) x = draw.hard(kind);
            if (kind == "speed") draw.out(r[draw.random() % N]);
            if (kind == "all") for (auto &x : r) draw.out(x);
            if (kind == "halved") for (auto &x : r) x.V /= 2, x.A /= 2;
            if (way && !along(lib, r, draw.in(0, 1))) continue;
            asked.insert(asked.end(), r, r + N);
        }
        for (auto &r : asked) {
            joints.push_back(told(r));
            inputs.push_back({joints.back().control, joints.back().current, joints.back().target, joints.back().limits});
        }
    }
    static bool along(const Library &lib, Request *r, double share) {
        motion_joint q[N];
        motion_state s[N];
        for (size_t i = 0; i < N; ++i) q[i] = told(r[i]);
        if (N == 1) {
            motion_input in{q[0].control, q[0].current, q[0].target, q[0].limits};
            motion_trajectory t;
            double T;
            if (lib.plan(&in, &t) || lib.duration(&t, &T) || lib.one(&t, T * share, s)) return false;
        } else {
            motion_move m[N];
            motion_span span;
            if (lib.joints(q, N, nullptr, m, N, nullptr, nullptr) || lib.all(m, N, &span) || lib.sample(m, N, span.last * share, s, N)) return false;
        }
        for (size_t i = 0; i < N; ++i) r[i].p0 = s[i].p, r[i].v0 = s[i].v;
        return true;
    }
};

// ---- What is asked and timed. Each gives the duration, or -1.

static motion_move moves[16];
static motion_trajectory trajectory;
static bang::Joint rooms[16];
static bang::Motion motions[16];
static volatile double sink;

template <size_t N> static double by_library(const Library &lib, const Cases<N> &c, size_t i, bool whole) {
    double T;
    if (N == 1) {
        if (lib.plan(&c.inputs[i], &trajectory)) return -1;
        return whole ? (lib.duration(&trajectory, &T), T) : 0;
    }
    if (lib.joints(&c.joints[N * i], N, nullptr, moves, N, nullptr, nullptr)) return -1;
    motion_span s;
    return whole ? (lib.all(moves, N, &s), s.last) : 0;
}

template <size_t N> __attribute__((noinline)) static double by_trial(const Cases<N> &c, size_t i) {
    return bang::plan(&c.asked[N * i], N, rooms, motions) == bang::OK ? motions[0].T : -1;
}

static motion_move fronts[16];
static motion_trajectory fronted;
template <size_t N> __attribute__((noinline)) static uint32_t by_front(const Cases<N> &c, size_t i) {
    if (N == 1) return bang::front(&c.inputs[i], &fronted);
    return bang::front(&c.joints[N * i], N, fronts, nullptr, nullptr);
}

static bang::Ramps ramps;
__attribute__((noinline)) static double by_book(const Request &r) { return bang::textbook(r, ramps); }

#ifdef RUCKIG
template <size_t N> struct Theirs {
    ruckig::Ruckig<N> otg;
    std::vector<ruckig::InputParameter<N>> in;
    ruckig::Trajectory<N> out;
    explicit Theirs(const Cases<N> &c) {
        for (size_t i = 0; i < c.count; ++i) {
            ruckig::InputParameter<N> x;
            for (size_t k = 0; k < N; ++k) {
                const Request &r = c.asked[N * i + k];
                x.current_position[k] = r.p0, x.current_velocity[k] = r.v0, x.current_acceleration[k] = 0;
                x.target_position[k] = r.pf, x.target_velocity[k] = r.vf, x.target_acceleration[k] = 0;
                x.max_velocity[k] = r.V, x.max_acceleration[k] = r.A, x.max_jerk[k] = std::numeric_limits<double>::infinity();
            }
            in.push_back(x);
        }
    }
    double ask(size_t i) { return otg.calculate(in[i], out) == ruckig::Result::Working ? out.get_duration() : -1; }
};
#endif

template <size_t N> static int run(const Library &lib, const std::string &what, const std::string &who, const std::string &kind, size_t n, uint64_t seed) {
    Cases<N> c(lib, kind, n, seed);
#ifdef RUCKIG
    Theirs<N> theirs(c);
#endif
    if (what == "count") {
        for (size_t i = 0; i < n; ++i) {
            if (who == "library") by_library(lib, c, i, false);
            if (who == "trial") by_trial(c, i);
            if (who == "front") by_front(c, i);
#ifdef RUCKIG
            if (who == "ruckig") theirs.ask(i);
#endif
        }
        const int k = who == "library" ? 0 : who == "trial" ? 1 : who == "textbook" ? 2 : who == "ruckig" ? 3 : who == "front" ? 5 : 4;
        double sum = 0;
        for (size_t i = 0; i < n; ++i) {
            CALLGRIND_TOGGLE_COLLECT;
            if (k == 0) by_library(lib, c, i, false);
            else if (k == 1) by_trial(c, i);
            else if (k == 2) sum += by_book(c.asked[N * i]);
            else if (k == 5) by_front(c, i);
#ifdef RUCKIG
            else if (k == 3) theirs.ask(i);
#endif
            CALLGRIND_TOGGLE_COLLECT;
        }
        sink = sum;
        return 0;
    }
    if (what == "time") {
        double best[5] = {1e300, 1e300, 1e300, 1e300, 1e300};
        const int again = std::max<int>(1, 4000 / (int)n);
        for (int round = 0; round < 30; ++round)
            for (int k = 0; k < 5; ++k) {
                double sum = 0, start = now();
                for (int a = 0; a < again; ++a)
                    for (size_t i = 0; i < n; ++i) {
                        if (k == 0) sum += by_library(lib, c, i, false);
                        if (k == 1) sum += by_trial(c, i);
#ifdef RUCKIG
                        if (k == 2) sum += theirs.ask(i);
#endif
                        if (k == 4) sum += by_front(c, i);
                        if (k == 3 && N == 1) sum += by_book(c.asked[i]);
                    }
                best[k] = std::min(best[k], (now() - start) / (n * again));
                sink = sum;
            }
        std::printf("%zu %-8s library %7.1f  trial %6.1f  front %6.1f  ruckig %6.1f", N, kind.c_str(), best[0], best[1], best[4], best[2]);
        if (N == 1) std::printf("  textbook %5.1f", best[3]);
        std::printf(" ns\n");
        return 0;
    }
    if (what == "records") {
        size_t seen = 0, refused = 0, apart = 0;
        double p = 0, v = 0;
        for (size_t i = 0; i < n; ++i) {
            double L = by_library(lib, c, i, true), F = -1;
            if (by_front(c, i)) continue;
            motion_span span;
            if (N == 1 ? lib.duration(&fronted, &F) : lib.all(fronts, N, &span)) { ++refused; continue; }
            if (N > 1) F = span.last;
            if (L < 0 || std::fabs(F - L) > 1e-12 * L) { ++apart; continue; }
            ++seen;
            for (int k = 0; k <= 16; ++k) {
                motion_state a[N], b[N];
                double t = std::min(F, L) * k / 16;
                if (N == 1 ? lib.one(&trajectory, t, a) || lib.one(&fronted, t, b) : lib.sample(moves, N, t, a, N) || lib.sample(fronts, N, t, b, N)) { ++refused; break; }
                for (size_t x = 0; x < N; ++x) p = std::max(p, std::fabs(a[x].p - b[x].p)), v = std::max(v, std::fabs(a[x].v - b[x].v));
            }
        }
        std::printf("%zu %-8s %zu | records compared %zu, refused by the library's functions %zu, duration differs %zu | positions differ by up to %.0e, speeds by up to %.0e\n",
                    N, kind.c_str(), n, seen, refused, apart, p, v);
        return 0;
    }
    // Later than the judge allows: more than 2^-38 of the time and 2^-40 s after a common time at which each misses by 6 units at most.
    size_t refused[3] = {}, only[2] = {}, both = 0, same = 0, near = 0, longer = 0, shorter = 0, late[2] = {}, broken = 0, other = 0;
    double most = 0, wide = 0;
    std::vector<std::pair<double, size_t>> odd;
    for (size_t i = 0; i < n; ++i) {
        const Request *r = &c.asked[N * i];
        double L = by_library(lib, c, i, true), T = by_trial(c, i);
        refused[0] += L < 0, refused[1] += T < 0, only[0] += L < 0 && T >= 0, only[1] += T < 0 && L >= 0;
        if (what == "show" && (L < 0) != (T < 0)) odd.push_back({1e9, i});
#ifdef RUCKIG
        double R = theirs.ask(i);
        refused[2] += R < 0;
        if (R >= 0 && T >= 0) other += R > T * (1 + 1e-9) + 1e-9;
#endif
        if (T >= 0)
            for (size_t k = 0; k < N; ++k) {
                bool kept;
                double m = missed(r[k], motions[k], kept);
                most = std::max(most, m), broken += !kept || m > 32;
            }
        std::vector<Exact> all;
        for (size_t k = 0; k < N; ++k) all.push_back(exact(r[k], (Q)6 * (Q)0x1p-53));
        double first = (double)least(all);
        for (int k = 0; k < 2; ++k) {
            double t = k ? T : L;
            late[k] += t >= 0 && t > first * (1 + 0x1p-38) + 0x1p-40;
        }
        if (L < 0 || T < 0) continue;
        ++both;
        double by = (T - L) / std::max(L, 1e-9);
        if (T == L) ++same;
        else if (std::fabs(T - L) <= 0x1p-38 * L + 0x1p-40) ++near, wide = std::max(wide, std::fabs(by));
        else ++(by > 0 ? longer : shorter), odd.push_back({std::fabs(by), i});
    }
    std::printf("%zu %-8s %zu | refused: library %zu (alone %zu) trial %zu (alone %zu) ruckig %zu | same bits %zu, near %zu (by up to %.0e), trial longer %zu, shorter %zu | later than allowed: library %zu trial %zu | "
                "trial misses by up to %.1f units, breaks %zu | ruckig longer %zu\n",
                N, kind.c_str(), n, refused[0], only[0], refused[1], only[1], refused[2], same, near, wide, longer, shorter, late[0], late[1], most, broken, other);
    if (what == "show") {
        std::sort(odd.rbegin(), odd.rend());
        for (size_t q = 0; q < odd.size() && q < 40; ++q) {
            size_t i = odd[q].second;
            double L = by_library(lib, c, i, true), T = by_trial(c, i);
            std::printf("library %.17g trial %.17g\n", L, T);
            for (size_t k = 0; k < N; ++k) {
                const Request &r = c.asked[N * i + k];
                std::vector<Exact> own{exact(r, 0)};
                std::printf("   p0 %.17g v0 %.17g pf %.17g vf %.17g V %.17g A %.17g  alone exactly %.17g\n", r.p0, r.v0, r.pf, r.vf, r.V, r.A, (double)least(own));
            }
        }
    }
    return 0;
}

int main(int argc, char **a) {
    if (argc < 7) return std::fprintf(stderr, "compare LIB answers|time|records|show|count [WHO] JOINTS KIND CASES SEED\n"), 1;
    Library lib(a[1]);
    std::string what = a[2], who = what == "count" ? a[3] : "";
    char **b = a + (what == "count" ? 4 : 3);
    auto go = std::atoi(b[0]) == 1 ? run<1> : std::atoi(b[0]) == 2 ? run<2> : std::atoi(b[0]) == 3 ? run<3> : run<7>;
    return go(lib, what, who, b[1], std::atol(b[2]), std::atol(b[3]));
}
