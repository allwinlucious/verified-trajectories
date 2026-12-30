// Trial, not proved: joints with a speed limit V and an acceleration limit A, without a jerk limit, by formulas alone.
//
// One joint, from the speed v0 to the speed vf over the way d. With lo <= hi the two speeds and dv = hi - lo:
//     m = A d - (hi + lo) dv / 2      what is left of the way, times A, after the one ramp from v0 to vf
// m >= 0: speed up past hi. m < 0: the same after turning all signs around. The top w has  w^2 = hi^2 + m,  or it is V.
//
// In a given time T, with z = A T - dv, the time (times A) that the one ramp leaves:
//     lo z <= m <= hi z     one ramp, broken by a cruise at m / z
//     m > hi z              a top at hi + x,     x^2 - z x + (m - hi z) = 0
//     m < lo z              a bottom at lo - x,  x^2 - z x + (lo z - m) = 0
// T is possible if x is real and the cruise is within V. With 0 < lo and 0 <= m < lo^2 the times with
//     (z - 2 lo)^2 < 4 (lo^2 - m)
// are blocked, and no others from the least time on: the joint is too fast to stop before the target.
#pragma once
#include <cmath>
#include <cstddef>
#include <cstdint>

namespace bang {

enum Code : uint32_t { OK = 0, INVALID = 1, TOO_LONG = 2 };

struct Request { double p0, v0, pf, vf, V, A; };

// Up to four phases: the way back into V, ramp, cruise, ramp.
struct Motion { double T, lead, t1, tc, t3, a0, a1, a3; };

constexpr double U = 0x1p-53, LONGEST = 7000, HAIR = 1 + 1e-12;

// ---- As the textbook writes it: nothing about ties, ranges or starts outside. ----

inline double textbook(const Request &r, Motion &o) {
    double d = r.pf - r.p0, sign = 2 * r.A * d >= (r.v0 + r.vf) * std::fabs(r.vf - r.v0) ? 1 : -1;
    double a = sign * r.A, w = std::sqrt((r.v0 * r.v0 + r.vf * r.vf) * 0.5 + a * d), tc = 0;
    if (w > r.V) {
        tc = (w * w - r.V * r.V) / (r.A * r.V);
        w = r.V;
    }
    w *= sign;
    o = {0, 0, (w - r.v0) / a, tc, (w - r.vf) / a, 0, a, -a};
    return o.T = o.t1 + tc + o.t3;
}

// ---- With care for rounding. ----

inline bool from_to(double x, double low, double end) { return x >= low && x < end; }  // false for a NaN

inline bool valid(const Request &r) {
    return from_to(r.V, 1e-6, 1e9) & from_to(r.A, 1e-6, 1e9) & (std::fabs(r.vf) <= r.V) & (std::fabs(r.v0) < 0x1p1000) &
           (std::fabs(r.p0) < 0x1p1000) & (std::fabs(r.pf) < 0x1p1000);
}

// What the least time, the blocked times and the motion in a given time have in common.
struct Reduced { double d, v0, V, A, lead, hi, lo, dv, m; };

inline Reduced reduce(const Request &r) {
    Reduced s;
    s.A = r.A, s.V = r.V, s.d = r.pf - r.p0, s.v0 = r.v0, s.lead = 0;
    double speed = std::fabs(r.v0);
    if (speed > r.V) {
        if (speed <= r.V * HAIR) s.V = speed;  // a small excess counts as within
        else {
            s.lead = (speed - r.V) / r.A;
            s.v0 = std::copysign(r.V, r.v0);
            s.d -= (r.v0 + s.v0) * 0.5 * s.lead;
        }
    }
    s.hi = s.v0 > r.vf ? s.v0 : r.vf, s.lo = s.v0 > r.vf ? r.vf : s.v0;
    s.dv = s.hi - s.lo;
    s.m = r.A * s.d - (s.hi + s.lo) * 0.5 * s.dv;
    return s;
}

// The shortfall (times A) that the errors at the end allow for the one ramp: 14 u of the greater speed over its time.
inline double slack(const Reduced &s) { return 14 * U * std::fmax(std::fabs(s.hi), std::fabs(s.lo)) * s.dv; }

// The least time. `sign`, `extra` and `cruise` are the motion: extra is the time of the shorter of its two ramps.
struct Least { double T, sign, extra, cruise, ramp; };

inline Least least(const Reduced &s, double vf) {
    double up = s.m >= 0, hi = up ? s.hi : -s.lo, m = std::fabs(s.m);
    double ramp = s.dv / s.A;
    Least o{0, up ? 1.0 : -1.0, 0, 0, ramp};
    if (hi < 0) {  // the least time jumps here: a hair of a shortfall is not worth turning round for
        double top = std::fmax(std::fabs(s.hi), std::fabs(s.lo));
        double cut = std::fmin(std::fmin(3.5 * U * top, s.dv), m / std::fabs(vf));  // ending at a speed a hair off
        if (m - cut * std::fabs(vf) <= 14 * U * top * (s.dv - cut)) {
            o.ramp = (s.dv - cut) / s.A;
            o.T = s.lead + o.ramp;
            return o;
        }
    }
    double room = (s.V - hi) * (s.V + hi);
    if (m <= room) {
        double w = std::sqrt(hi * hi + m);
        o.extra = hi > 0 ? m / (s.A * (w + hi)) : (w - hi) / s.A;
    } else {
        o.extra = (s.V - hi) / s.A;
        o.cruise = (m - room) / (s.A * s.V);
    }
    o.T = s.lead + ramp + 2 * o.extra + o.cruise;
    return o;
}

inline Code plan(const Request &r, Motion &o) {
    if (!valid(r)) return INVALID;
    Reduced s = reduce(r);
    Least l = least(s, r.vf);
    if (!(l.T <= LONGEST)) return TOO_LONG;
    double a = l.sign * s.A, back = std::copysign(s.A, -r.v0);
    // The longer ramp is the first one if the motion turns from the far speed.
    bool first = (l.sign > 0) == (s.v0 < r.vf);
    o = {l.T, s.lead, first ? l.extra + l.ramp : l.extra, l.cruise, first ? l.extra : l.extra + l.ramp, back, a, -a};
    return OK;
}

// The blocked times of a joint, from `from` to `to`; none if from >= to.
struct Gap { double from, to; };

inline Gap gap(const Reduced &s) {
    double lo = s.lo > 0 ? s.lo : s.hi < 0 ? -s.hi : 0, m = s.lo > 0 ? s.m : -s.m;
    double r2 = lo * lo - m - slack(s);
    if (!(lo > 0 && r2 > 0)) return {0, 0};
    double r = std::sqrt(r2), t = s.lead + (s.dv + 2 * lo) / s.A, half = 2 * r / s.A;
    return {t - half, t + half};
}

// The motion that takes the time T, which is possible.
inline void in_time(const Reduced &s, const Request &r, double T, Motion &o) {
    double z = s.A * (T - s.lead) - s.dv, top = s.m - s.hi * z, bottom = s.lo * z - s.m, w;
    if (z < 0) z = 0;
    if (top > 0 || bottom > 0) {
        double g = top > 0 ? top : bottom, x = 2 * g / (z + std::sqrt(std::fmax(z * z - 4 * g, 0)));
        w = top > 0 ? s.hi + x : s.lo - x;
        w = std::fmin(std::fmax(w, -s.V), s.V);
    } else w = z > 0 ? s.m / z : s.lo;
    double t1 = std::fabs(w - s.v0) / s.A, t3 = std::fabs(r.vf - w) / s.A;
    o = {T, s.lead, t1, T - s.lead - t1 - t3, t3, std::copysign(s.A, -r.v0), std::copysign(s.A, w - s.v0), std::copysign(s.A, r.vf - w)};
}

// n joints that arrive together: the largest least time, and past every blocked time that it falls into.
// Each move to the end of a gap is for good, so there are at most n of them.
inline Code together(const Request *r, size_t n, Reduced *s, Gap *g, Motion *o) {
    double T = 0;
    bool any = false;
    for (size_t i = 0; i < n; i++) {
        if (!valid(r[i])) return INVALID;
        s[i] = reduce(r[i]);
        g[i] = gap(s[i]);
        any |= g[i].from < g[i].to;
        T = std::fmax(T, least(s[i], r[i].vf).T);
    }
    for (size_t i = 0, calm = 0; any && calm < n; i = i + 1 == n ? 0 : i + 1, calm++)
        if (T > g[i].from && T < g[i].to) T = g[i].to, calm = 0;
    if (!(T <= LONGEST)) return TOO_LONG;
    for (size_t i = 0; i < n; i++) in_time(s[i], r[i], T, o[i]);
    return OK;
}

}  // namespace bang
