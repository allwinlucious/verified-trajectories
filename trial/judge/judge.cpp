// judge LIB TRIAL JOINTS KIND COUNT SEED [CASES]: the trial next to the library. Each answer of the trial is followed through its phases in 113 bits and
// measured by the rows of the specification. A longer answer is a breach if a motion of the library's time ends within three quarters of the row.
// CASES: a file for the worst cases.
#include <quadmath.h>
#include <csetjmp>
#include <csignal>
#include <ctime>
#include <sys/time.h>
#include <map>
#include "judge.h"
#include "kinds.h"
#include "traps.h"
typedef __float128 Q;
static Q sq(Q x) { return x * x; }
static double (*trial)(const Given *, size_t, double, double, Answer *);

// A call that takes 0.2 s of processor time does not end.
static sigjmp_buf out_of;
static void rings(int) { siglongjmp(out_of, 1); }
static double tried(const Given *g, size_t n, Answer *m) {
    const itimerval on{{0, 0}, {0, 200000}}, off{};
    if (sigsetjmp(out_of, 1)) return -9;
    setitimer(ITIMER_VIRTUAL, &on, 0); const double T = trial(g, n, 0, 0, m); setitimer(ITIMER_VIRTUAL, &off, 0); return T;
}

// ---- The judge
struct Ends { Q way, speed, fast, steep, least, extra, size, lasts; };  // extra: what the phases leave of the time; size: of the peaks, as the row of one joint counts them

// The motion in the direction g from the state (v0, a0) in the time T, from its two peaks. The holds follow from the time and the end speed.
static Ends follow(const Given &q, Q v0, Q a0, const Answer &m, int side, Q T) {
    const Q g = side ? -1 : 1, J = q.J < INFINITY ? (Q)q.J : 0, e = J ? 1 / J : 0, A = side ? q.down : q.A, B = side ? q.A : q.down, V = side ? q.low : q.V, b = g * a0, f = g * (Q)q.af, u = g * v0, w = g * (Q)q.vf;
    Q up = m.p[side], down = m.z[side], h1, h2, c = 0;
    if (up < b && b - up < A * 0x1p-30) up = b;
    if (down < -f && -f - down < B * 0x1p-30) down = -f;
    const Q ramps = J ? ((up - b) + (up + down) + (f + down)) * e : 0, D = w - u - (up * up - down * down + (f * f - b * b) / 2) * e, hold = T - ramps;
    Ends r{0, 0, fabsq(v0), 0, 1e30Q, 0, 0, 0};
    if (m.form) {  // the ramps are written: the shorter one tells the other if nothing is held, and the time tells one hold
        const int kind = m.kind[side]; Q x = kind & 1 ? (Q)m.A[side] - b : (Q)m.x[side], y = kind & 2 ? (Q)m.B[side] + f : (Q)m.y[side];
        if (!kind) { const Q all = (T * J + f - b) / 2; if (x <= y) y = all - x; else x = all - y; }
        const Q left = T - (2 * x + 2 * y + b - f) * e; up = b + x, down = y - f, h1 = kind & 1 ? (Q)m.h[side] : 0, h2 = kind & 2 ? (Q)m.k[side] : 0;
        if (kind & 4) c = left - h1 - h2; else if (kind == 1) h1 = left; else if (kind == 2) h2 = left; else if (kind == 3) { if (h1 <= h2) h2 = left - h1; else h1 = left - h2; }
        if (x < 0) r.least = x * e; if (y < 0) r.least = fminq(r.least, y * e);
    } else if (m.w[side] >= V * (1 - 1e-15Q) && up >= 0 && down >= 0) {  // a cruise at the speed limit; a peak below its limit is not held
        h1 = up < A ? 0 : (V - u - (up * up - b * b / 2) * e) / up, h2 = down < B ? 0 : (V - w - (down * down - f * f / 2) * e) / down, c = hold - h1 - h2;
    } else if (J && up < A && down < B) h1 = h2 = 0, r.extra = hold;
    else if (up < A) h1 = 0, h2 = hold; else if (down < B) h2 = 0, h1 = hold; else h1 = (hold * B + D) / (A + B), h2 = hold - h1;
    Q p = 0, v = u, a = b;
    auto look = [&] { r.fast = fmaxq(r.fast, fmaxq(v / V, -v / (side ? (Q)q.V : (Q)q.low))), r.steep = fmaxq(r.steep, fmaxq(a / A, -a / B)); };
    r.fast = 0;
    auto go = [&](Q t, Q j) { r.least = fminq(r.least, t), p += t * (v + t * (a / 2 + t * j / 6)), v += t * (a + t * j / 2), a += j * t; r.lasts += t; look(); };
    look();
    go((up - b) * e, J), a = up, go(h1, 0);
    if (m.form ? c != 0 : up >= 0 && down >= 0) go(up * e, -J), a = 0, go(c, 0), go(down * e, -J); else go((up + down) * e, -J);
    a = -down, go(h2, 0), go((f + down) * e, J);
    r.way = g * p, r.speed = g * v, r.size = J ? up * (up + h1 * J) + down * (down + h2 * J) : 0;
    return r;
}

struct Room { Q speed, way; };
static Room room(const Given &q, bool group, Q T, Q peaks, bool promised = false) {  // the rows of the specification with a jerk limit
    const Q u = fabsq(q.v0), w = fabsq(q.vf), V = std::max(q.V, q.low), A = std::max(q.A, q.down), d = (Q)q.pf - q.p0, own = u + w + (sq(q.a0) + sq(q.af)) / q.J;
    static const bool more = getenv("ROW") && std::string(getenv("ROW")) == "positions";  // the row with the rounding of the positions added
    const Q rounding = more && u + w + fabsq(q.a0) + fabsq(q.af) > 0 ? fminq((fabsq(q.p0) + fabsq(q.pf)) * 0x1p-49, fabsq(d) * 0x1p-10) : 0;
    if (group) {
        const Q most = T > 0 ? fminq(A, fmaxq(fmaxq(fabsq(q.a0), fabsq(q.af)), fmaxq(2 * fabsq((Q)q.vf - q.v0) / T, 4 * fabsq(2 * d - ((Q)q.v0 + q.vf) * T) / (T * T)))) : 0;
        const Q s = fminq(most * T + own, V);
        return {s * 0x1p-43, s * T * 0x1p-42 + rounding};
    }
    const Q s = fminq(V, own + peaks / q.J), far = !promised && u + w + fabsq(q.a0) + fabsq(q.af) > 0 ? fminq((fabsq(q.p0) + fabsq(q.pf)) * 0x1p-49, fabsq(d) * 0x1p-10) : 0;
    return {s * 0x1p-43, fminq(s * T * 0x1p-43 + far, V * T * 0x1p-43) + rounding};
}

static Q V_(const Given &q) { return std::max(q.V, q.low); }

// Whether a motion of exactly the time T from the start to a place within 3/4 of the row exists, that ends at the speed vf, by the furthest motion in 113 bits.
static bool reaches(const Given &q, bool group, Q T, Q vf, bool rounded) {
    for (int side = 0; side < 2; ++side) {
        const Q g = side ? -1 : 1, e = 1 / (Q)q.J, A = side ? q.down : q.A, B = side ? q.A : q.down, V = side ? q.low : q.V, b = g * q.a0, f = g * q.af, u = g * q.v0 - b * b * e / 2, w = g * vf - f * f * e / 2, t = T + (b - f) * e, D = w - u;
        if (t < 0) return false;
        Q p = A, z = B, x = ((t - (A + B) * e) * B + D) * A / (A + B);
        if (!(x >= A * A * e && x - D >= B * B * e)) {
            if (t == 0) { p = 0, z = 0; } else p = (t / e / 2 + 2 * D / t) / 2, z = (t / e / 2 - 2 * D / t) / 2;
            if (p > A || z > B) {
                const Q first = sqrtq(fmaxq(B * t + D, 0) / e) - B, last = sqrtq(fmaxq(A * t - D, 0) / e) - A;
                if (p > A && last <= B) p = A, z = last; else if (first <= A) z = B, p = first; else p = A, z = B;
            }
            if (p < b - 0x1p-44 * A || z < -f - 0x1p-44 * B) return false;
        }
        Answer m{}; m.p[side] = (double)p, m.z[side] = (double)z;
        // The same follower, with peaks in 113 bits: so the way is computed here.
        const Q top = p < A ? p * fabsq(p) * e : z < B ? D + z * z * e : x; Q way, s = u + top;
        if (s > V && p > 0 && z > 0) {
            auto tau = [&](Q y, Q a) { return y >= a * a * e ? y / a + a * e : 2 * sqrtq(fmaxq(y, 0) * e); };
            const Q t1 = tau(V - u, A), t3 = tau(V - w, B); way = V * t - ((V - u) * t1 + (V - w) * t3) / 2;
        } else { const Q t1 = p < A ? 2 * p * e : z < B ? t - 2 * z * e : x / A + A * e; if (p < A) s = u + p * p * e; way = (u + s) / 2 * t1 + (s + w) / 2 * (t - t1); }
        const Q goal = g * ((Q)q.pf - q.p0) + (g * q.v0 * b - g * vf * f) * e + (f * f * f - b * b * b) * e * e / 3;
        if (way - goal < -0.75Q * room(q, group, T, 0, !rounded).way) return false;
    }
    return true;
}

// The same with an end speed that uses up to 3/4 of its row.
static bool reaches(const Given &q, bool group, Q T, bool rounded) {
    const Q r = 0.75Q * room(q, group, T, 0).speed, one = q.v0 + ((Q)q.a0 + q.af) * fabsq((Q)q.af - q.a0) / (2 * (Q)q.J);
    if (fabsq(one - q.vf) <= r && reaches(q, group, T, one, rounded)) return true;  // the speed of one ramp
    for (int k = 0; k <= 16; ++k) if (reaches(q, group, T, q.vf + (k & 1 ? 1 : -1) * r * ((k + 1) / 2) / 8, rounded)) return true;
    return false;
}

template <size_t N> static int run(char **a, const char *cases) {
    void *h = dlopen(a[1], RTLD_NOW | RTLD_LOCAL); if (!h) return puts(dlerror()), 1;
    std::vector<Lib> libs{{(decltype(&motion_plan))dlsym(h, "motion_plan"), (decltype(&motion_duration))dlsym(h, "motion_duration"), (decltype(&motion_sample))dlsym(h, "motion_sample"), (decltype(&motion_plan_joints))dlsym(h, "motion_plan_joints"), (decltype(&motion_move_duration))dlsym(h, "motion_move_duration"), (decltype(&motion_move_sample))dlsym(h, "motion_move_sample")}};
    Traps<N> kinds(libs, atoi(a[6])); const std::string kind = a[4]; const int count = atoi(a[5]);
    std::map<std::string, long> n; std::map<std::string, std::pair<double, std::string>> worst;
    double units = 0, metres = 0, speeds = 0;
    for (int i = 0; i < count; ++i) {
        auto j = kinds.ask(kind, true); Given q[N]; Answer m[N]{}; motion_move out[N]; motion_trajectory one; double L = 0;
        for (size_t k = 0; k < N; ++k) { auto &x = j[k]; q[k] = {x.current.p, x.current.v, x.current.a, x.target.p, x.target.v, x.target.a, x.limits.v_max, x.limits.a_max, x.limits.j_max, x.limits.v_min ? -x.limits.v_min : x.limits.v_max, x.limits.a_min ? -x.limits.a_min : x.limits.a_max}; }
        uint32_t code; if (N == 1) { motion_input in{j[0].control, j[0].current, j[0].target, j[0].limits}; code = libs[0].plan(&in, &one); if (!code) libs[0].duration(&one, &L); }
        else { code = libs[0].joints(j.data(), N, 0, out, N, 0, 0); if (!code) for (auto &x : out) { double d; libs[0].move_duration(&x, &d); L = std::max(L, d); } }
        bool usable = true; for (auto &x : q) usable &= x.J < INFINITY;
        if (!usable) { --i; continue; }
        const double T = n["NEVER ENDS"] < 20 ? tried(q, N, m) : trial(q, N, 0, 0, m);
        std::string said; double by = 0;
        auto note = [&](const std::string &what, double size) {
            ++n[what]; auto &w = worst[what]; if (n[what] > 1 && !(size > w.first)) return;
            char s[600]; w.first = size, w.second.clear(); snprintf(s, sizeof s, "library %.17g trial %.17g", L, T), w.second = s;
            for (auto &x : q) snprintf(s, sizeof s, "\n    %a %a %a %a %a %a %a %a %a %a %a", x.p0, x.v0, x.a0, x.pf, x.vf, x.af, x.V, x.A, x.J, x.low, x.down), w.second += s;
        };
        auto each = [&](const char *what, double size) {  // every one of a kind, for the exact question afterwards
            if (!cases || !getenv("EACH")) return;
            if (FILE *f = fopen((std::string(cases) + ".each").c_str(), "a")) { fprintf(f, "%d %s | %s | %.3g | library %.17g trial %.17g\n", (int)N, kind.c_str(), what, size, L, T); for (auto &x : q) fprintf(f, "    %a %a %a %a %a %a %a %a %a %a %a\n", x.p0, x.v0, x.a0, x.pf, x.vf, x.af, x.V, x.A, x.J, x.low, x.down); fclose(f); }
        };
        ++n["asked"];
        if (code == 1) { ++n["no request"]; continue; }
        if (code) { ++n["library: code " + std::to_string(code)]; if (T < 0 && T != -9) continue; }
        if (T == -9) { note("NEVER ENDS", 0); if (n["NEVER ENDS"] >= 20) break; continue; }
        if (!(T >= 0)) { note("REFUSED", 0); continue; }
        bool within = true; double most = 0; const char *fault = 0; Q top = 0;
        for (size_t k = 0; k < N; ++k) {
            const Given &x = q[k]; const Answer &y = m[k]; Q p = 0, v = x.v0, b = x.a0, lead = (Q)y.t1 + y.t2;
            if (lead > 0) {  // back into the limits, by the state that it really reaches; what rounding makes of it counts as a miss
                within = false; const Q s = (y.a < x.a0 || (y.a == x.a0 && y.v < x.v0)) ? -1 : 1, J = x.J, t = fabsq((Q)y.a - x.a0) / J; p += v * t + b * t * t / 2 + s * J * t * t * t / 6, v += b * t + s * J * t * t / 2, b = y.a, p += v * y.t2 + b * (Q)y.t2 * y.t2 / 2, v += b * y.t2;
            }
            const Q left = T - lead; Ends f = follow(x, v, b, y, 0, left), c = follow(x, v, b, y, 1, left); const Q s = y.share, way = p + s * f.way + (1 - s) * c.way, speed = s * f.speed + (1 - s) * c.speed, peaks = s == 1 ? f.size : s == 0 ? c.size : fmaxq(f.size, c.size);
            const Room r = room(x, N > 1, T, peaks); const Q miss = fabsq(way - ((Q)x.pf - x.p0)), slow = fabsq(speed - x.vf);
            // Which row it would keep: the miss in units of 2^-53 of the ways that the program computes with, and in m; and that of the speed.
            units = std::max(units, (double)(miss / (0x1p-53Q * (V_(x) * (T + (fabsq(x.a0) + fabsq(x.af)) / x.J) + fabsq(x.p0) + fabsq(x.pf))))), metres = std::max(metres, (double)miss), speeds = std::max(speeds, (double)(slow / (0x1p-53Q * V_(x))));
            auto is = [&](const char *what, Q size) { if (size > 1 && (double)size > most) most = (double)size, fault = what; };
            for (const Ends *z : {&f, &c}) if (z == &f ? s > 0 : s < 1) {
                is("PHASE missing", -z->least / (0x1p-40Q * T)), is("TIME off", fabsq(z->extra) / (0x1p-40Q * T)); if (!(lead > 0)) is("LIMIT of the speed", (z->fast - 1) / 0x1p-42Q), is("LIMIT of the acceleration", (z->steep - 1) / 0x1p-50Q);
            }
            is("END speed", slow / (r.speed + 1e-300Q)), is("END place", miss / (r.way + 1e-300Q)); top = fmaxq(top, fmaxq(miss / (r.way + 1e-300Q), slow / (r.speed + 1e-300Q)));
        }
        n["miss%"] = std::max(n["miss%"], (long)(100 * std::min((double)top, 1e12)));
        if (fault) note(fault, most);
        if (code) { note("ANSWERS what the library refuses", T); continue; }
        const double more = T - L, may = L * 0x1p-38 + 0x1p-40;
        if (more > may) { bool all = within, some = N == 1; if (within) for (auto &x : q) all = all && reaches(x, N > 1, L, false), some = some && reaches(x, false, L, true); note(within ? all ? "LONGER, a breach" : some ? "longer, by the rounding of the positions" : "longer, at the edge" : "longer, from outside", more / std::max(L, 1e-9)); }
        if (more > may && within && N == 1) each("longer", more / L);
        if (more > .01 * L && more > 1e-6) note(within ? "detour" : "detour, from outside", more);
        if (more > may) ; else if (more < -may) note("shorter", -more / L); else if (!fault) ++n["right"];
    }
    printf("%d %-16s", (int)N, kind.c_str()); for (auto &[k, v] : n) if (v) printf(" | %s %ld%s", k.c_str(), v, worst.count(k) && worst[k].first ? (" (" + [&] { char s[40]; snprintf(s, 40, "%.2g", worst[k].first); return std::string(s); }() + ")").c_str() : ""); printf(" | misses at most %.3g units, %.2g m, speed %.3g units\n", units, metres, speeds);
    if (getenv("TIMES")) {  // the smallest of 15 rounds, in us for a call
        std::vector<std::array<Given, N>> asked; std::vector<typename Traps<N>::Joints> theirs;
        while (asked.size() < 500) { auto j = kinds.ask(kind, true); std::array<Given, N> q; bool ok = true; for (size_t k = 0; k < N; ++k) { auto &x = j[k]; ok &= x.limits.j_max < INFINITY; q[k] = {x.current.p, x.current.v, x.current.a, x.target.p, x.target.v, x.target.a, x.limits.v_max, x.limits.a_max, x.limits.j_max, x.limits.v_min ? -x.limits.v_min : x.limits.v_max, x.limits.a_min ? -x.limits.a_min : x.limits.a_max}; } if (ok) asked.push_back(q), theirs.push_back(j); }
        double best[2] = {1e9, 1e9}; Answer m[N]{}; motion_move o[N]; motion_trajectory t; volatile double sink = 0;
        for (int round = 0; round < 15; ++round) for (int w = 0; w < 2; ++w) { timespec b, e; clock_gettime(CLOCK_MONOTONIC, &b); for (size_t i = 0; i < asked.size(); ++i) if (w) sink = sink + trial(asked[i].data(), N, 0, 0, m); else if (N == 1) { auto &x = theirs[i][0]; motion_input in{x.control, x.current, x.target, x.limits}; sink = sink + libs[0].plan(&in, &t); } else sink = sink + libs[0].joints(theirs[i].data(), N, 0, o, N, 0, 0); clock_gettime(CLOCK_MONOTONIC, &e); best[w] = std::min(best[w], ((e.tv_sec - b.tv_sec) * 1e6 + (e.tv_nsec - b.tv_nsec) * 1e-3) / asked.size()); }
        printf("%d %-16s library %.3f trial %.3f us\n", (int)N, kind.c_str(), best[0], best[1]);
    }
    if (cases) if (FILE *f = fopen(cases, "a")) { for (auto &[k, v] : worst) fprintf(f, "%d %s | %s | %.3g | %s\n", (int)N, kind.c_str(), k.c_str(), v.first, v.second.c_str()); fclose(f); }
    return 0;
}
int main(int n, char **a) {
    void *t = dlopen(a[2], RTLD_NOW | RTLD_LOCAL); if (!t) return puts(dlerror()), 1;
    trial = (decltype(trial))dlsym(t, "trial_plan"); signal(SIGVTALRM, rings); const char *cases = n > 7 ? a[7] : 0; const int joints = atoi(a[3]);
    return joints == 1 ? run<1>(a, cases) : joints == 2 ? run<2>(a, cases) : run<7>(a, cases);
}
