// Trial, not proved: one program with and without a jerk limit. e = 1 / J is an ordinary number, and 0 if there is no such limit.
//
// To change the speed by x at an acceleration of at most A takes, from acceleration 0 to acceleration 0,
//     tau(x) = x / A + A e        if x >= k = A^2 e,        else 2 sqrt(x e),
// and on the way the mean speed is that of the two ends. For e = 0 this is x / A.
//
// A start with the acceleration a0 is one with acceleration 0 that began a0 e earlier: the ramp is drawn back to 0. The same at the end. So
// in each direction there is a request without accelerations, with other speeds, another way and another time. For e = 0 it is the same one.
//
// The furthest motion in the time t goes to the acceleration p, then to -z, then to 0, with the speed w in between. One that takes the time t and
// ends at the right speed exists only if p >= a0 and -z <= af. All ways between the furthest and the least far one are possible, as mixtures of both.
#pragma once
#include <cmath>
#include <cstddef>

#include "bang.hpp"

namespace one {

struct Ask { double p0, v0, a0, pf, vf, af, V, A, e, low = V, down = A; };  // low, down: the limits V and A in the other direction

struct Side { double v, f, d, s, V, A, B, e, a0, af; };  // seen in one direction, t = T + s; A, B: how fast the speed may grow and fall

struct Shape { double p, z, w, t1, t, over; bool gained; };  // t1: the time up to the speed w; over: how much farther than the target; gained: whether the end speed is

inline double tau(double x, double A, double e) { return x >= A * A * e ? x / A + A * e : 2 * std::sqrt(std::fmax(x, 0) * e); }

inline Side side(const Ask &q, double g) {
    double a = g * q.a0, b = g * q.af, v = g * q.v0, f = g * q.vf, e = q.e;
    return {v - a * a * e / 2, f - b * b * e / 2, g * (q.pf - q.p0) + (v * a - f * b) * e + (b * b * b - a * a * a) * e * e / 3, (a - b) * e, g > 0 ? q.V : q.low, g > 0 ? q.A : q.down, g > 0 ? q.down : q.A, e, a, b};
}

inline Shape furthest(const Side &q, double T) {
    double t = T + q.s, D = q.f - q.v, p = q.A, z = q.B, x, t1;
    x = ((t - (q.A + q.B) * q.e) * q.B + D) * q.A / (q.A + q.B);  // both accelerations are held
    if ((x >= q.A * q.A * q.e) & (x - D >= q.B * q.B * q.e)) t1 = x / q.A + q.A * q.e;
    else if (q.e == 0 || t <= 0) return {0, 0, 0, 0, t, 0, false};
    else {
        double sum = t / (2 * q.e), less = 2 * D / t;
        p = (sum + less) / 2, z = (sum - less) / 2;
        if (p > q.A || z > q.B) {  // one of them is held
            const double first = std::sqrt(std::fmax(q.B * t + D, 0) / q.e) - q.B, last = std::sqrt(std::fmax(q.A * t - D, 0) / q.e) - q.A;
            if ((p > q.A) & (last <= q.B)) p = q.A, z = last;
            else if (first <= q.A) z = q.B, p = first;
            else p = q.A, z = q.B;
        }
        if (p < q.A) x = p * p * q.e, t1 = 2 * p * q.e;
        else x = D + z * z * q.e, t1 = t - 2 * z * q.e;
        const double hair = 0x1p-40 * q.A + 0x1p-50 * (T + (std::fabs(q.v) + std::fabs(q.f)) / q.A) / q.e;  // a peak is a time over e, and carries its rounding
        if (!((p >= q.a0 - hair) & (z >= -q.af - hair))) return {p, z, 0, 0, t, 0, false};
    }
    double w = q.v + x;
    if ((w > q.V) & (p > 0) & (z > 0)) {
        double up = q.V - q.v, down = q.V - q.f, t3;
        t1 = tau(up, q.A, q.e), t3 = tau(down, q.B, q.e);
        if (up < q.A * q.A * q.e) p = std::sqrt(std::fmax(up, 0) / q.e);
        if (down < q.B * q.B * q.e) z = std::sqrt(std::fmax(down, 0) / q.e);
        return {p, z, q.V, t1, t, q.V * t - (up * t1 + down * t3) / 2 - q.d, true};
    }
    return {p, z, w, t1, t, (q.v + w) / 2 * t1 + (w + q.f) / 2 * (t - t1) - q.d, true};
}

// The least time in which the speed and the acceleration change, a problem one derivative lower.
inline double soonest(const Ask &q) {
    double D = q.vf - q.v0, sum = q.a0 + q.af, g = 2 * D >= sum * std::fabs(q.af - q.a0) * q.e ? 1 : -1;
    return tau(g * D + (q.a0 * q.a0 + q.af * q.af) / 2 * q.e, g > 0 ? q.A : q.down, q.e) - g * sum * q.e;
}

struct One { Side side[2]; double from[2], to[2], first, room; };  // from, to: the times in which the speed cannot be gained

inline One read(const Ask &q) {
    One o{{side(q, 1), side(q, -1)}, {0, 0}, {0, 0}, soonest(q) * (1 + 4 * bang::U), q.e > 0 ? 0x1p-46 : bang::AIM};
    if (q.a0 * q.af * q.e > 0) {  // a derivative lower: the acceleration limit is that of the speed, 1 / e that of the acceleration
        bang::Joint j = bang::read({q.v0, q.a0, q.vf, q.af, q.A, 1 / q.e});
        const double k = bang::AIM * std::fmax(std::fabs(j.hi), std::fabs(j.lo));
        j.V = q.down, bang::block(j, j.lo, j.m, k, 0);
        j.V = q.A, bang::block(j, -j.hi, -j.m, k, 1);
        for (int i = 0; i < 2; i++) o.from[i] = j.from[i], o.to[i] = j.to[i];
    }
    return o;
}

inline bool shut(const One &o, const Side &q, const Shape &m) {
    return !m.gained || m.over < -o.room * std::fmax(std::fmax(std::fabs(q.v), std::fabs(q.f)), std::fabs(m.w)) * m.t;
}

// The times in which the speed cannot be gained part the others into two stretches. On the second one the furthest way first falls and then grows, at
// most, so a direction that is shut there opens once. On the first one it can open and shut again: the search follows the tangent.
//
// The end of the blocked time around T, by formulas where the acceleration limit or the speed limit is reached, else by Newton's rule: the furthest way
// grows by w + p z e / 2 a second. `formulas` = false: always by halving, as the plainest program does it.
template <bool formulas> inline double opening(const One &o, const Side &q, double T) {
    double low = T, high = 0, end = INFINITY;
    for (double x : o.from)
        if (x > T) end = std::fmin(end, x);
    if (end < INFINITY) {
        double x = T;
        for (int i = 0; i < 40 && high == 0; i++) {
            Shape m = furthest(q, x);
            const double slope = m.w + m.p * m.z * q.e / 2;
            if (!shut(o, q, m)) high = x;
            else if (!m.gained || !(slope > 0)) break;
            else {
                low = x, x = std::fmax(x - m.over / slope, x * (1 + 0x1p-51));
                if (x >= end) break;
            }
        }
        if (high == 0) {
            high = end * (1 - 0x1p-44);
            if (shut(o, q, furthest(q, high))) return end * (1 + 0x1p-50);
        }
    }
    if (formulas && high == 0) {
        double up = q.V - q.v, down = q.V - q.f, t1 = tau(up, q.A, q.e), t3 = tau(down, q.B, q.e), t = (q.d + (up * t1 + down * t3) / 2) / q.V;
        if (t >= t1 + t3) high = t - q.s;
        else {  // both accelerations are held: c w^2 + 2 h w = 2 R
            double a = 1 / q.A, b = 1 / q.B, c = a + b, h = (q.A + q.B) * q.e / 2;
            double R = 2 * q.d + q.v * q.v * a + q.f * q.f * b - (q.A * q.v + q.B * q.f) * q.e, g = h * h + c * R, w = (std::sqrt(std::fmax(g, 0)) - h) / c;
            if ((g >= 0) & (w - q.v >= q.A * q.A * q.e) & (w - q.f >= q.B * q.B * q.e)) high = (w - q.v) * a + (w - q.f) * b + 2 * h - q.s;
        }
        if (high > T) return high;
    }
    double step = 1e-6 * T + 1e-9;
    for (high = high > 0 ? high : T + step; end == INFINITY && high < 1e5; step *= 2, low = high, high += step)
        if (!shut(o, q, furthest(q, high))) break;
    double x = high;
    for (int i = 0; i < (formulas ? 30 : 60); i++) {
        Shape m = furthest(q, x);
        (m.gained && m.over >= 0 ? high : low) = x;
        double next = x - m.over / (m.w + m.p * m.z * q.e / 2);
        if (formulas && m.gained && std::fabs(next - x) <= 0x1p-50 * x) return std::fmax(next, x);
        x = formulas && m.gained && next > low && next < high ? next : (low + high) / 2;
    }
    return high;
}

// The least common time from `least` on, or -1; and for each joint the share of the furthest motion in its mixture.
template <bool formulas> inline double plan(const Ask *q, size_t n, One *o, Shape (*shapes)[2], double *share, double least = 0) {
    double T = least;
    for (size_t i = 0; i < n; i++) o[i] = read(q[i]), T = std::fmax(T, o[i].first);
    size_t fine = 0;  // joints in a row that can
    for (size_t i = 0, steps = 0; fine < n; i = i + 1 < n ? i + 1 : 0) {
        if (++steps > 64 * n || !(T <= bang::LONGEST)) return -1;
        double was = T;
        for (int k = 0; k < 2; k++)
            if ((T > o[i].from[k]) & (T < o[i].to[k])) T = o[i].to[k];
        for (int k = 0; k < 2; k++) {
            shapes[i][k] = furthest(o[i].side[k], T);
            if (shut(o[i], o[i].side[k], shapes[i][k])) T = std::fmax(opening<formulas>(o[i], o[i].side[k], T), std::nextafter(T, INFINITY));
        }
        fine = T == was ? fine + 1 : 0;
    }
    for (size_t i = 0; i < n; i++) {
        double a = std::fmax(shapes[i][0].over, 0), b = std::fmax(shapes[i][1].over, 0);
        share[i] = a + b > 0 ? b / (a + b) : 1;
    }
    return T;
}

}  // namespace one
