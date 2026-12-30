// Trial, not proved: joints with a speed limit V and an acceleration limit A, without a jerk limit, by formulas alone.
//
// One joint, from the speed v0 to the speed vf over the way d, with lo <= hi the two speeds and dv = hi - lo. Two numbers tell all:
//     m = A d - (hi + lo) dv / 2      what is left of the way after the one ramp from v0 to vf, times A
//     z = A T - dv                    what is left of the time T after that ramp, times A
//
// With all of z spent on going down and up again a joint gets least far, and the target is behind that by
//     z^2 - 4 lo z + 4 m >= 0,        and mirrored    z^2 + 4 hi z - 4 m >= 0        for the target not to be out of reach.
// So each direction blocks the times between the two roots of one parabola, and no others (past the speed limit the later root is that
// of a straight line). An error of k (dv + z) of the way changes only the numbers of the parabola. The least time of one joint or
// of many is the first one that is not shorter than a ramp and not blocked.
//
// In a time that is not blocked the speed between the two ramps is
//     m / z                                                  if it lies between lo and hi,
//     hi + x  with  x^2 - z x + (m - hi z) = 0               if m > hi z,
//     lo - x  with  x^2 - z x + (lo z - m) = 0               if m < lo z.
#pragma once
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstring>

namespace bang {

enum Code : uint32_t { OK = 0, INVALID = 1, TOO_LONG = 2 };

struct Request { double p0, v0, pf, vf, V, A; };

constexpr double U = 0x1p-53, LONGEST = 7000, HAIR = 1 + 1e-12;

// ---- One joint as the textbook writes it: nothing about ties, ranges or starts outside. ----

struct Ramps { double T, w, t1, t2, t3; };

inline double textbook(const Request &r, Ramps &o) {
    double d = r.pf - r.p0, sign = 2 * r.A * d >= (r.v0 + r.vf) * std::fabs(r.vf - r.v0) ? 1 : -1;
    double a = sign * r.A, w = std::sqrt((r.v0 * r.v0 + r.vf * r.vf) * 0.5 + a * d), t2 = 0;
    if (w > r.V) {
        t2 = (w * w - r.V * r.V) / (r.A * r.V);
        w = r.V;
    }
    w *= sign;
    double t1 = (w - r.v0) / a, t3 = (w - r.vf) / a;
    o = {t1 + t2 + t3, w, t1, t2, t3};
    return o.T;
}

// ---- One joint or many, with care for rounding. ----

// The answer for a joint. After `lead`, on which it brakes into the speed limit, its speed is w, kept within what the rate A allows after the
// start and before the end:  min(max(w, v0 - A t), v0 + A t), and that kept the same way around vf + A (T - t) and vf - A (T - t).
// So it keeps V and A for every word w with |w| <= V, and ends at the speed vf exactly: no test is needed for that.
struct Motion { double T, lead, w, A, vf; };

// The way may be missed by 32 units of 2^-53 of the greatest speed times the duration. The formulas aim at half of that, which is
// more than the 6 units within which a shorter motion counts, by more than what they lose themselves.
#ifndef BANG_AIM
#define BANG_AIM 16
#endif
constexpr double AIM = BANG_AIM * U;

// For a narrower row than 32 units, -DBANG_CAREFUL: each formula gets one step of Newton's rule, whose remainder is summed in pairs of floats. Without it
// the plain formulas.
#ifdef BANG_CAREFUL
constexpr bool CAREFUL = true;
#else
constexpr bool CAREFUL = false;
#endif

struct Pair { double h, l; };
inline Pair sum(double a, double b) { double h = a + b, t = h - a; return {h, (a - (h - t)) + (b - t)}; }
inline Pair product(double a, double b) { double h = a * b; return {h, std::fma(a, b, -h)}; }
inline Pair plus(Pair a, Pair b) { Pair s = sum(a.h, b.h); s.l += a.l + b.l; return {s.h + s.l, s.l - ((s.h + s.l) - s.h)}; }
inline Pair times(Pair a, double b) { Pair s = product(a.h, b); s.l += a.l * b; return s; }
inline Pair square(Pair a) { Pair s = product(a.h, a.h); s.l += 2 * a.h * a.l; return s; }
inline Pair minus(Pair a) { return {-a.h, -a.l}; }

inline bool in(double x, double low, double end) { return (x >= low) & (x < end); }  // false for a NaN

inline bool valid(const Request &r) {
    return in(r.V, 1e-6, 1e9) & in(r.A, 1e-6, 1e9) & (std::fabs(r.vf) <= r.V) & (std::fabs(r.v0) < 0x1p300) & (std::fabs(r.p0) < 0x1p300) &
           (std::fabs(r.pf) < 0x1p300);
}

struct Joint {
    double A, each, V, v0, vf, lead, hi, lo, dv, m, first;
    double hair;  // the time in which the speed changes by 8 units of the greater of its ends
    double from[2], to[2];  // the blocked times
    Pair way;  // the way, only if careful
};

// Where z^2 - 4 e z + 4 n is negative by more than what the aim forgives. e is the slower speed of the ends in this direction, n what is left of the way.
inline void block(Joint &j, double e, double n, double k, int i) {
    double b = e - k, c = n + k * j.dv, g = b * b - c;
    j.from[i] = j.to[i] = 0;
    if (!(g > 0) || (b <= 0 && c >= 0)) return;
    double r = std::sqrt(g), low, high;
    if (b > 0) low = 2 * c / (b + r), high = 2 * (b + r);  // low is below 0 if the ramp alone is too long
    else low = 2 * (b - r), high = -2 * c / (r - b);
    if (r > j.V) high = 2 * (e + j.V) + (g - j.V * j.V) / j.V;
    if (CAREFUL) {
        const double g1 = i ? -1 : 1;
        Pair b2 = sum(e, -k), dv = sum(j.hi, -j.lo);
        Pair c2 = plus(times(times(j.way, j.A), g1), times(plus(square({j.hi, 0}), minus(square({j.lo, 0}))), -0.5 * g1));
        c2 = plus(c2, product(k, j.dv));
        auto better = [&](double z) {
            Pair f = plus(square({z, 0}), plus(times(times(b2, z), -4), times(c2, 4)));
            return z - (f.h + f.l) / (2 * z - 4 * b);
        };
        auto time = [&](double z) {
            Pair a = plus(dv, {z, 0});
            const double q = a.h * j.each;
            return j.lead + (q + (std::fma(-q, j.A, a.h) + a.l) * j.each);
        };
        low = better(low);
        if (!(r > j.V)) high = better(high);
        else {
            Pair f = plus(square(b2), plus(minus(c2), times(square({j.V, 0}), -1)));
            Pair a = plus(times(sum(e, j.V), 2), {f.h / j.V, 0});
            const double rest = (std::fma(-(f.h / j.V), j.V, f.h) + f.l) / j.V;
            high = a.h + (a.l + rest);
        }
        j.from[i] = time(low), j.to[i] = time(high);
        return;
    }
    j.from[i] = j.lead + (j.dv + low) * j.each;
    j.to[i] = j.lead + (j.dv + high) * j.each;
}

inline Joint read(const Request &r) {
    Joint j;
    j.A = r.A, j.each = 1 / r.A, j.V = r.V, j.v0 = r.v0, j.vf = r.vf, j.lead = 0;
    double d = r.pf - r.p0, speed = std::fabs(r.v0);
    if (speed > r.V) {
        if (speed <= r.V * HAIR) j.V = speed;  // a small excess counts as within
        else {
            j.lead = (speed - r.V) * j.each;
            j.v0 = std::copysign(r.V, r.v0);
            d -= (r.v0 + j.v0) * 0.5 * j.lead;
        }
    }
    if (CAREFUL) {
        j.way = sum(r.pf, -r.p0);
        if (j.lead > 0) {
            const Pair n = plus(square({r.v0, 0}), minus(square({r.V, 0})));  // the way while it brakes: (v0^2 - V^2) / (2 A)
            const double q = n.h * 0.5 * j.each, rest = (std::fma(-2 * q, j.A, n.h) + n.l) * 0.5 * j.each;
            j.way = plus(j.way, {-std::copysign(q, r.v0), -std::copysign(1, r.v0) * rest});
        }
        d = j.way.h;
    }
    j.hi = std::fmax(j.v0, r.vf), j.lo = std::fmin(j.v0, r.vf), j.dv = j.hi - j.lo;
    j.m = std::fma(r.A, d, -(j.hi + j.lo) * 0.5 * j.dv);
    j.first = j.lead + j.dv * j.each * (1 + 4 * U);  // no less than the ramp
    double k = AIM * std::fmax(std::fabs(j.hi), std::fabs(j.lo));
    j.hair = 0.5 * k * j.each;
    block(j, j.lo, j.m, k, 0);
    block(j, -j.hi, -j.m, k, 1);
    return j;
}

// The first time from `T` on that is not blocked. Each step leaves an interval for good, so there are at most 2 n. `near`: the time was blocked only
// by a hair, where the interval begins: by less than what raised limits, where they
// save a 2^-10th of the time, or an end speed that is a few units off can move that beginning.
inline double first_free(const Joint *j, size_t n, double T, bool &near) {
    for (size_t i = 0; i < n; i++) T = std::fmax(T, j[i].first);
    for (bool again = true; again;) {
        again = false;
        for (size_t i = 0; i < n; i++)
            for (int k = 0; k < 2; k++)
                if ((T > j[i].from[k]) & (T < j[i].to[k])) near |= T - j[i].from[k] <= 0x1p-28 * T + j[i].hair, T = j[i].to[k], again = true;
    }
    return T;
}

inline double level(const Joint &j, double T) {
    double z = std::fmax(std::fma(j.A, T - j.lead, -j.dv), 0), up = j.m - j.hi * z, down = j.lo * z - j.m, w;
    if (up > 0 || down > 0) {
        double g = up > 0 ? up : down, h = z * z - 4 * g, x = h > 0 ? 2 * g / (z + std::sqrt(h)) : 0.5 * z;
        w = up > 0 ? j.hi + x : j.lo - x;
    } else w = z > 0 ? j.m / z : j.lo;
    if (CAREFUL) {  // A d = A T w - (w - v0) |w - v0| / 2 - (w - vf) |w - vf| / 2
        const double steep = std::fabs(w - j.v0) + std::fabs(w - j.vf) - z - j.dv;
        if (steep < -0x1p-20 * (z + j.dv)) {
            Pair t = sum(T, -j.lead), a = sum(w, -j.v0), b = sum(w, -j.vf);
            Pair f = plus(times(j.way, j.A), minus(times(times(t, j.A), w)));
            f = plus(f, plus(times(square(a), a.h < 0 ? -0.5 : 0.5), times(square(b), b.h < 0 ? -0.5 : 0.5)));
            w -= (f.h + f.l) / steep;
        }
    }
    return std::fmin(std::fmax(w, -j.V), j.V);
}

// The 1024th number after a limit, by which the specification lets limits be raised.
inline double raised(double x) {
    uint64_t bits;
    std::memcpy(&bits, &x, 8);
    bits += 1024;
    std::memcpy(&x, &bits, 8);
    return x;
}

// Where a hair decides on much time the same formulas are asked again, for a request a hair away. For one joint alone the end speed may be off by
// a few units: nearer to the start's, which can save a detour, or nearer to 0, which matters where the joint turns almost at rest. And joints that
// start and end in motion may have their limits raised, if that saves a 2^-10th of the time.
[[gnu::noinline, gnu::cold]] inline double saved(const Request *r, size_t n, Joint *j, double T, double least) {
    bool starts = false, ends = false, near;
    for (size_t i = 0; i < n; i++) starts |= r[i].v0 != 0, ends |= r[i].vf != 0;
    double best = T;
    for (int k = 0; k < 6; k++) {
        const int way = k % 3;  // the end speed: as it is, nearer to the start's, nearer to 0
        const bool more = k > 2;
        if (k == 0 || (way && n > 1) || (more && !(starts & ends))) continue;
        Joint room[16], *q = room;
        for (size_t i = 0; i < n; i++) {
            Request x = r[i];
            if (way) {
                double cut = 3 * U * std::fmax(std::fabs(x.v0), std::fabs(x.vf)), to = way == 1 ? x.v0 : 0;
                x.vf = std::fabs(x.vf - to) <= cut ? to : x.vf + (x.vf > to ? -cut : cut);
            }
            if (more && std::fabs(x.v0) <= raised(x.V)) x.V = raised(x.V), x.A = raised(x.A);
            q[i] = read(x);
        }
        double t = first_free(q, n, least, near);
        if (more ? t * (1 + 0x1p-10) <= best : t < best) {
            best = t;
            for (size_t i = 0; i < n; i++) j[i] = q[i];
        }
    }
    return best;
}

// n joints that arrive together, not before `least`. `j` is room for n.
inline Code plan(const Request *r, size_t n, Joint *j, Motion *o, double least = 0) {  // n <= 16
    bool good = true, near = false;
    for (size_t i = 0; i < n; i++) good &= valid(r[i]);
    if (!good) return INVALID;
    for (size_t i = 0; i < n; i++) j[i] = read(r[i]);
    double T = first_free(j, n, least, near);
    if (n == 1 && !near) {
        double e = std::fmax(std::fabs(j->v0), std::fabs(j->vf));
        near = (T > j->first) & (std::fabs(level(*j, T)) * j->A < 0x1p-10 * e * std::fabs(j->vf));  // 4 units of the speed are 2^-40 s
    }
    if (near) T = saved(r, n, j, T, least);
    if (!(T <= LONGEST)) return TOO_LONG;
    for (size_t i = 0; i < n; i++) o[i] = {T, j[i].lead, level(j[i], T), j[i].A, j[i].vf};
    return OK;
}

}  // namespace bang
