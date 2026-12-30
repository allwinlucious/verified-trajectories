// Trial, not proved: one program with and without a jerk limit. e = 1 / J is an ordinary number, and 0 if there is no such limit.
//
// To change the speed by x at an acceleration of at most A takes, from acceleration 0 to acceleration 0,
//     tau(x) = x / A + A e        if x >= k = A^2 e,        else 2 sqrt(x e),
// and on the way the mean speed is that of the two ends. For e = 0 this is x / A, and for e = 0 and A infinite it is 0: the speed jumps.
//
// A start with the acceleration a0 is one with acceleration 0 that began a0 e earlier: the ramp is drawn back to 0. The same at the end. So
// in each direction there is a request without accelerations, with other speeds, another way and another time. For e = 0 it is the same one.
//
// The furthest motion in the time t goes to the acceleration p, then to -z, then to 0, with the speed w in between. All ways between the furthest and the
// least far one are possible, as mixtures of both. With more time the furthest way grows by w + p z e / 2 a second. That rate first falls, then grows
// (Openings.lean), until the speed limit is reached, from where on it is V. So a direction that is shut opens
//     on the falling part     where Newton's rule from the left arrives, which never passes the opening, or not at all,
//     on the growing part     once, and there is a formula where the limits are reached.
// A miss of the target that is allowed, r for each second, is a way r t more. It changes the rate by r and no shape.
//
// A start outside of the limits, or any other wait, is a `lead`: the joint begins its request that much later, from the state it has then.
#pragma once
#include <cmath>
#include <cstddef>

#include "bang.hpp"

namespace one {

constexpr double U = bang::U;

// low, down: the limits V and A in the other direction. A limit that is not there is infinite. speed: control of the speed, the place is free.
struct Ask { double p0, v0, a0, pf, vf, af, V, A, e, low = V, down = A; bool speed = false; double lead = 0; };

struct Side { double v, f, d, s, V, A, B, e, r, c, a, b; };  // seen in one direction, t = T + s; A, B: how fast the speed may grow and fall; a, b: the accelerations at the ends

struct Shape { double p, z, w, t1, t, over; bool falls; };  // t1: the time up to the speed w; over: how much farther than the target; falls: whether the rate does

inline double tau(double x, double A, double e) { return x >= A * A * e ? x / A + A * e : 2 * std::sqrt(std::fmax(x, 0) * e); }

inline Side side(const Ask &q, double g, double r, double c, double k) {
    double a = g * q.a0, b = g * q.af, v = g * q.v0, f = g * q.vf, e = q.e;
    return {v - a * a * e / 2, f + k - b * b * e / 2, g * (q.pf - q.p0) + (v * a - (f + k) * b) * e + (b * b * b - a * a * a) * e * e / 3, (a - b) * e - q.lead, g > 0 ? q.V : q.low, g > 0 ? q.A : q.down, g > 0 ? q.down : q.A, e, r, c, a, b};
}

inline Shape furthest(const Side &q, double T) {
    double t = T + q.s, D = q.f - q.v, p = q.A, z = q.B, x, t1;
    if (q.e == 0 && !(q.A < INFINITY)) return {0, 0, q.V, 0, t, q.V * t - q.d, false};  // the speed jumps
    if (!(t > 0)) return {0, 0, q.v, 0, 0, -q.d, false};
    bool falls = false;
    double back = 0;
    x = ((t - (q.A + q.B) * q.e) * q.B + D) * q.A / (q.A + q.B);  // both accelerations are held
    if ((x >= q.A * q.A * q.e) & (x - D >= q.B * q.B * q.e)) t1 = x / q.A + q.A * q.e;
    else if (q.e == 0) x = std::fmax(D, 0), t1 = D > 0 ? t : 0;  // one ramp, up to a rounding
    else {
        double sum = t / (2 * q.e), less = 2 * D / t;
        p = (sum + less) / 2, z = (sum - less) / 2;
        if (p > q.A || z > q.B) {  // one of them is held
            const double first = std::sqrt(std::fmax(q.B * t + D, 0) / q.e) - q.B, last = std::sqrt(std::fmax(q.A * t - D, 0) / q.e) - q.A;
            if ((p > q.A) & (last <= q.B)) p = q.A, z = last, falls = 4 * z < -p;
            else if (first <= q.A) z = q.B, p = first, falls = 4 * p < -z;
            else p = q.A, z = q.B;
        } else falls = p * p + 4 * p * z + z * z < 0;
        const bool rigid = (z < -q.b) | (p < q.a);  // there is no time to miss the speed at the end by k: it is what the ramps give
        if (z < -q.b) z = -q.b, p = std::fmin(q.A, sum - z);
        if (p < q.a) p = q.a, z = std::fmin(q.B, sum - p);
        if ((p >= q.A) & (z >= q.B)) return {p, z, q.v + x, x / q.A + q.A * q.e, t, (2 * q.v + x) / 2 * (x / q.A + q.A * q.e) + (q.v + x + q.f) / 2 * (t - x / q.A - q.A * q.e) - q.d, false};
        t1 = p < q.A ? 2 * p * q.e : t - 2 * z * q.e;
        const double was = D;
        if (rigid) D = (p < q.A ? p * p * q.e : q.A * (t1 - q.A * q.e)) - (z < q.B ? z * z * q.e : q.B * (t - t1 - q.B * q.e));
        back = (D - was) * q.b * q.e;  // TERM: the end is drawn back from the speed that it has
        x = p < q.A ? p * p * q.e : D + z * z * q.e;
    }
    double w = q.v + x;
    if ((w > q.V) & (p > 0) & (z > 0)) {
        double up = q.V - q.v, down = q.V - q.f, t3;
        t1 = tau(up, q.A, q.e), t3 = tau(down, q.B, q.e);
        if (up < q.A * q.A * q.e) p = std::sqrt(std::fmax(up, 0) / q.e);
        if (down < q.B * q.B * q.e) z = std::sqrt(std::fmax(down, 0) / q.e);
        return {p, z, q.V, t1, t, q.V * t - (up * t1 + down * t3) / 2 - q.d, false};
    }
    return {p, z, w, t1, t, (q.v + w) / 2 * t1 + (w + q.v + D) / 2 * (t - t1) - (q.d - back), falls};
}

inline double rate(const Side &q, const Shape &m) { return m.w + (q.e > 0 ? m.p * m.z * q.e / 2 : 0) + q.r; }

// The least time in which the speed and the acceleration change, a problem one derivative lower.
inline double soonest(const Ask &q, double k = 0) {  // k: by which the speed at the end may miss
    double D = q.vf - q.v0, sum = q.a0 + q.af, direct = std::fabs(q.af - q.a0) * q.e;
    // Next to the change that the ramp from a0 to af makes by itself both directions count, and the one that needs no more than that ramp is the faster.
    double g = 2 * D - sum * direct >= (sum < 0 ? 2 * k : -2 * k) ? 1 : -1;
    if (q.e == 0 && !(q.A < INFINITY)) return 0;
    const double x = g * D + (q.a0 * q.a0 + q.af * q.af) / 2 * q.e - k;
    return std::fmax(tau(std::fmax(x, 0), g > 0 ? q.A : q.down, q.e) - g * sum * q.e, direct);
}

struct One { Side side[2]; double from[2], to[2], first, grain, lead, k; bool speed; };  // from, to: the times in which the speed cannot be gained

// `room`: the share of the speeds at the ends, with what their accelerations add, by which the end may miss the target for each second.
// With a jerk limit the speed at the end may miss by that share too, which is another speed there, and the place by c, as the places are given rounded.
inline One read(const Ask &q, double room, bool group = false) {
    // ROWS: three quarters of the rows of the specification: no more than the speed limit's share, and of a group twice as much for the way as for the speed.
    double s = std::fabs(q.v0) + std::fabs(q.vf) + (q.a0 * q.a0 + q.af * q.af) * q.e;
    if (q.e > 0) s = std::fmin(s, std::fmax(q.V, q.low));
    const double k = q.e > 0 ? (group ? room / 2 : room) * s : 0;
    const double c = 0;  // ROWS: the rounding of the positions is not promised
    One o{{side(q, 1, room * s, c, k), side(q, -1, room * s, c, k)}, {0, 0}, {0, 0}, q.lead + soonest(q, k) * (1 + 4 * U), 16 * U * s, q.lead, k, q.speed};
    if (q.a0 * q.af * q.e > 0) {  // a derivative lower: the acceleration limit is that of the speed, 1 / e that of the acceleration
        for (int i = 0; i < 2; i++) {
            bang::Joint j = bang::read({q.v0, q.a0, i ? q.vf - k : q.vf + k, q.af, i ? q.A : q.down, 1 / q.e});
            const double r = bang::AIM * std::fmax(std::fabs(j.hi), std::fabs(j.lo));
            i ? bang::block(j, -j.hi, -j.m, r, 1) : bang::block(j, j.lo, j.m, r, 0);
            o.from[i] = q.lead + j.from[i], o.to[i] = q.lead + j.to[i];
        }
    }
    return o;
}

inline double over(const One &o, const Side &q, const Shape &m, double T) { return m.over + q.r * (T - o.lead) + q.c; }  // with what may be missed
inline bool shut(const One &o, const Side &q, const Shape &m, double T) { return over(o, q, m, T) < -(o.grain + 16 * U * std::fabs(m.w)) * m.t; }

// The end of the blocked time around T. `formulas` = false: always by halving, as the plainest program does it.
template <bool formulas> inline double opening(const One &o, const Side &q, double T) {
    double low = T, high = 0;
    bool found = false;  // that high is past the opening
    Shape m = furthest(q, T);
    for (int i = 0; i < 50 && m.falls; i++) {  // on the falling part
        const double by = rate(q, m);
        if (!(by > 0)) break;  // the way shrinks from here to the growing part
        const double x = std::fmax(low - over(o, q, m, low) / by, low * (1 + 2 * U));
        m = furthest(q, x);
        if (shut(o, q, m, x)) low = x;
        else if (m.falls) return x;
        else {  // so the way is short up to the growing part, and the opening is on that, before x
            found = true, high = x;
            break;
        }
    }
    if (formulas && !found) {
        const double D = q.d - q.c + q.r * (q.s + o.lead), V = q.V + q.r, up = q.V - q.v, down = q.V - q.f;
        const double t1 = tau(up, q.A, q.e), t3 = tau(down, q.B, q.e), t = (D + (up * t1 + down * t3) / 2) / V;
        if (q.e == 0 && !(q.A < INFINITY)) return D / V - q.s;
        if (t >= t1 + t3) high = t - q.s;
        else {  // both accelerations are held: c w^2 + 2 h w = R
            double a = 1 / q.A, b = 1 / q.B, c = a + b, k = (q.A + q.B) * q.e, h = k / 2 + q.r * c;
            double R = 2 * D + q.v * q.v * a + q.f * q.f * b - (q.A * q.v + q.B * q.f) * q.e + 2 * q.r * (q.v * a + q.f * b - k);
            double g = h * h + c * R, w = (std::sqrt(std::fmax(g, 0)) - h) / c;
            if ((g >= 0) & (w - q.v >= q.A * q.A * q.e) & (w - q.f >= q.B * q.B * q.e)) high = (w - q.v) * a + (w - q.f) * b + k - q.s;
        }
        if (high > low) {  // the formula subtracts speeds, so for a short time it has few digits: one step of Newton's rule gives them back
            m = furthest(q, high);
            const double by = rate(q, m), x = by > 0 ? high - over(o, q, m, high) / by : high;
            return x > low ? x : high;
        }
    }
    // On the growing part a step of Newton's rule from the left passes the opening, and one from the right does not.
    double by = m.falls ? 0 : rate(q, m);
    if (!found) high = low + 0x1p-20 * (T - o.lead) + 0x1p-30;
    if (formulas && !found) {
        if (by > 0) high = std::fmin(low - over(o, q, m, low) / by, 2 * low - o.lead);  // the rate can be next to 0
        const double t = std::cbrt(32 * q.e * std::fmax(q.d, 0)) - q.s;  // without limits, from rest to rest
        if (t > low && (t < high || !(by > 0))) high = t;
    }
    for (; high < 1e5 && !found; high += 4 * (high - T)) {
        m = furthest(q, high);
        if (over(o, q, m, high) >= 0) break;
        low = high;
    }
    for (int i = 0; i < 60; i++) {
        double x = (low + high) / 2;
        if (formulas) {
            by = rate(q, m);
            const double next = high - over(o, q, m, high) / by;
            if (by > 0 && high - next <= 4 * U * high) return high;
            if (by > 0 && next > low) x = next;
        }
        if (!(x > low && x < high)) return high;
        Shape n = furthest(q, x);
        if (over(o, q, n, x) >= 0) high = x, m = n;
        else low = x;
    }
    return high;
}

// The least common time from `least` on, a whole number of `cycle` if that is not 0, or -1; and for each joint the share of the furthest motion in its mixture.
template <bool formulas> inline double plan(const Ask *q, size_t n, One *o, Shape (*shapes)[2], double *share, double least = 0, double cycle = 0, double room = 0) {
    double T = least;
    if (room == 0) room = n == 1 && q->e > 0 ? 0x1.8p-44 : q->e > 0 ? 0x1.8p-43 : 8 * U;
    for (size_t i = 0; i < n; i++) o[i] = read(q[i], room, n > 1), T = std::fmax(T, o[i].first);
    size_t fine = 0;  // joints in a row that can
    for (size_t i = 0, steps = 0; fine < n; i = i + 1 < n ? i + 1 : 0) {
        if (cycle > 0) {
            double k = std::ceil(T / cycle);
            k -= (k - 1) * cycle >= T, T = std::fmax(T, k * cycle);
        }
        if (++steps > 64 * n || !(T <= bang::LONGEST)) return -1;
        double was = T;
        auto leave = [&] {  // the times in which the speed cannot be gained
            for (int k = 0; k < 2; k++)
                if ((T > o[i].from[k]) & (T < o[i].to[k])) T = o[i].to[k];
        };
        leave();
        for (int k = 0; k < 2 && !o[i].speed; k++) {
            shapes[i][k] = furthest(o[i].side[k], T);
            if (shut(o[i], o[i].side[k], shapes[i][k], T)) T = std::fmax(opening<formulas>(o[i], o[i].side[k], T), std::nextafter(T, INFINITY)), leave();
        }
        fine = T == was ? fine + 1 : 0;
    }
    for (size_t i = 0; i < n; i++) {
        double a = std::fmax(shapes[i][0].over, 0), b = std::fmax(shapes[i][1].over, 0);
        share[i] = o[i].speed ? 0 : a + b > 0 ? b / (a + b) : 1;
    }
    return T;
}

// ---- What becomes another value in the same request. ----

struct Way { double t1, t2; };  // the acceleration changes at the full jerk for t1 and is held for t2

// From a start outside of the limits the shortest way back, and then a request from its end, later by that.
// In the direction g in which a limit is passed: G and up are the limits of the speed and the acceleration, down the one of the deceleration, H the speed limit the other way.
inline Way get_back(Ask &q) {
    const double settled = q.v0 + q.a0 * std::fabs(q.a0) * q.e / 2;
    auto fast = [&](double v) { return v > q.V * bang::HAIR || v < -q.low * bang::HAIR; };
    const bool steep = q.a0 > q.A * bang::HAIR || q.a0 < -q.down * bang::HAIR;
    if (!steep && (q.speed || (!fast(q.v0) && !fast(settled)))) return {0, 0};
    const double g = std::copysign(1, steep ? q.a0 : fast(settled) ? settled : q.v0);
    const double G = g > 0 ? q.V : q.low, H = g > 0 ? q.low : q.V, up = g > 0 ? q.A : q.down, down = g > 0 ? q.down : q.A;
    double a = g * q.a0, v = g * q.v0, t1, t2 = 0, b, w;
    if (q.speed) t1 = (a - up) * q.e, b = up, w = v + (a + b) / 2 * t1;
    else if (q.e == 0) t1 = 0, t2 = (v - G) / down, b = 0, w = G;
    else {
        const double J = 1 / q.e, most = std::fmin(up, 2 * std::sqrt(H * J)), brake = std::fmin(down, 2 * std::sqrt(G * J));
        const double above = 2 * J * (v - G) + a * a, below = 2 * J * (v + H) + a * a - most * most;
        if (a > most && above <= 0) {
            t1 = (a - most) * q.e, b = most, w = v + (a + b) / 2 * t1;
            if (below <= 0) t2 = -below / (2 * J * most), w = -H;
        } else if (above <= brake * brake) b = -std::sqrt(std::fmax(above, 0)), t1 = (a - b) * q.e, w = G;
        else b = -brake, t1 = (a - b) * q.e, t2 = (above - brake * brake) / (2 * J * brake), w = G;
    }
    const double v1 = v + (a + b) / 2 * t1;
    q.p0 += g * ((v + v1) / 2 * t1 + (a - b) * t1 * t1 / 12 + (v1 + w) / 2 * t2);
    q.v0 = g * w, q.a0 = q.e == 0 ? 0 : g * b, q.lead += t1 + t2;
    return {t1, t2};
}

// The same request under limits greater by a share, as the spec grants it to a start next to a jump of the least time.
inline Ask raised(Ask q, double share) {
    q.V *= 1 + share, q.low *= 1 + share, q.A *= 1 + share, q.down *= 1 + share, q.e *= 1 - share;
    return q;
}

// Joints on a line are one joint with the tightest limits, each divided by the ratio u to it. e = 1 / J makes the tightest jerk limit the greatest e.
inline Ask line(const Ask *q, const double *u, size_t n, size_t leads) {
    Ask r = q[leads];
    r.V = r.low = r.A = r.down = INFINITY, r.e = 0;
    for (size_t i = 0; i < n; i++) {
        if (u[i] == 0) continue;
        const double k = std::fabs(u[i]);
        const bool same = u[i] > 0;
        r.V = std::fmin(r.V, (same ? q[i].V : q[i].low) / k), r.low = std::fmin(r.low, (same ? q[i].low : q[i].V) / k);
        r.A = std::fmin(r.A, (same ? q[i].A : q[i].down) / k), r.down = std::fmin(r.down, (same ? q[i].down : q[i].A) / k);
        r.e = std::fmax(r.e, q[i].e * k);
    }
    return r;
}

}  // namespace one
