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
constexpr double AIM = 16 * U;

inline bool in(double x, double low, double end) { return (x >= low) & (x < end); }  // false for a NaN

inline bool valid(const Request &r) {
    return in(r.V, 1e-6, 1e9) & in(r.A, 1e-6, 1e9) & (std::fabs(r.vf) <= r.V) & (std::fabs(r.v0) < 0x1p300) & (std::fabs(r.p0) < 0x1p300) &
           (std::fabs(r.pf) < 0x1p300);
}

struct Joint {
    double A, each, V, v0, vf, lead, hi, lo, dv, m, first;
    double from[2], to[2];  // the blocked times
};

// Where z^2 - 4 e z + 4 n is negative by more than what the aim forgives. e is the slower speed of the ends in this direction, n what is left of the way.
inline void block(Joint &j, double e, double n, double k, int i) {
    double b = e - k, c = n + k * j.dv, g = b * b - c;
    j.from[i] = j.to[i] = 0;
    if (!(g > 0) || (b <= 0 && c >= 0)) return;
    double r = std::sqrt(g), low = -INFINITY, high;
    if (b > 0) {
        if (c >= 0) low = 2 * c / (b + r);
        high = 2 * (b + r);
    } else high = -2 * c / (r - b);
    if (r > j.V) high = 2 * (e + j.V) + (g - j.V * j.V) / j.V;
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
    j.hi = std::fmax(j.v0, r.vf), j.lo = std::fmin(j.v0, r.vf), j.dv = j.hi - j.lo;
    j.m = std::fma(r.A, d, -(j.hi + j.lo) * 0.5 * j.dv);
    j.first = j.lead + j.dv * j.each * (1 + 4 * U);  // no less than the ramp
    double k = AIM * std::fmax(std::fabs(j.hi), std::fabs(j.lo));
    block(j, j.lo, j.m, k, 0);
    block(j, -j.hi, -j.m, k, 1);
    return j;
}

// The first time from `T` on that is not blocked. Each step leaves an interval for good, so there are at most 2 n.
inline double first_free(const Joint *j, size_t n, double T) {
    for (size_t i = 0; i < n; i++) T = std::fmax(T, j[i].first);
    for (bool again = true; again;) {
        again = false;
        for (size_t i = 0; i < n; i++)
            for (int k = 0; k < 2; k++)
                if ((T > j[i].from[k]) & (T < j[i].to[k])) T = j[i].to[k], again = true;
    }
    return T;
}

inline double level(const Joint &j, double T) {
    double z = std::fmax(std::fma(j.A, T - j.lead, -j.dv), 0), up = j.m - j.hi * z, down = j.lo * z - j.m, w;
    if (up > 0 || down > 0) {
        double g = up > 0 ? up : down, h = z * z - 4 * g, x = h > 0 ? 2 * g / (z + std::sqrt(h)) : 0.5 * z;
        w = up > 0 ? j.hi + x : j.lo - x;
    } else w = z > 0 ? j.m / z : j.lo;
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

// Next to a jump of the least time a hair decides on a detour. The specification saves it for one joint by an end speed that is a few units
// off, and for joints that start and end in motion by raised limits. So the same formulas are asked again, for a request a hair away.
inline double saved(const Request *r, size_t n, Joint *j, double T, double least) {
    bool starts = false, ends = false;
    for (size_t i = 0; i < n; i++) starts |= r[i].v0 != 0, ends |= r[i].vf != 0;
    if (!(starts & ends)) return T;
    for (int more = n == 1 ? 0 : 1; more < 2; more++) {
        for (size_t i = 0; i < n; i++) {
            Request q = r[i];
            if (n == 1) {
                double cut = std::fmin(3 * U * std::fmax(std::fabs(q.v0), std::fabs(q.vf)), std::fabs(q.vf - q.v0));
                q.vf += q.vf > q.v0 ? -cut : cut;
            }
            if (more && std::fabs(q.v0) <= raised(q.V)) q.V = raised(q.V), q.A = raised(q.A);
            j[i] = read(q);
        }
        double t = first_free(j, n, least);
        if (t * (1 + 0x1p-10) <= T) return t;
    }
    for (size_t i = 0; i < n; i++) j[i] = read(r[i]);
    return T;
}

// n joints that arrive together, not before `least`. `j` is room for n.
inline Code plan(const Request *r, size_t n, Joint *j, Motion *o, double least = 0) {
    bool good = true, jumps = false;
    for (size_t i = 0; i < n; i++) good &= valid(r[i]);
    if (!good) return INVALID;
    for (size_t i = 0; i < n; i++) {
        j[i] = read(r[i]);
        jumps |= (j[i].lo > 0) & (j[i].from[0] < j[i].to[0]);
        jumps |= (j[i].hi < 0) & (j[i].from[1] < j[i].to[1]);
    }
    double T = first_free(j, n, least);
    if (jumps) T = saved(r, n, j, T, least);
    if (!(T <= LONGEST)) return TOO_LONG;
    for (size_t i = 0; i < n; i++) o[i] = {T, j[i].lead, level(j[i], T), j[i].A, j[i].vf};
    return OK;
}

}  // namespace bang
