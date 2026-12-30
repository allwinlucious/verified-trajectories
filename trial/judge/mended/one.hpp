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
#include <initializer_list>

#include "bang.hpp"

namespace one {

constexpr double U = bang::U;

// low, down: the limits V and A in the other direction. A limit that is not there is infinite. speed: control of the speed, the place is free.
struct Ask { double p0, v0, a0, pf, vf, af, V, A, e, low = V, down = A; bool speed = false; double lead = 0; };

struct Side { double v, f, d, s, V, A, B, e, r; };  // seen in one direction, t = T + s; A, B: how fast the speed may grow and fall

struct Shape { double p, z, w, t1, t, over; bool falls; };  // t1: the time up to the speed w; over: how much farther than the target; falls: whether the rate does

inline double tau(double x, double A, double e) { return x >= A * A * e ? x / A + A * e : 2 * std::sqrt(std::fmax(x, 0) * e); }

inline Side side(const Ask &q, double g, double r) {
    double a = g * q.a0, b = g * q.af, v = g * q.v0, f = g * q.vf, e = q.e;
    return {v - a * a * e / 2, f - b * b * e / 2, g * (q.pf - q.p0) + (v * a - f * b) * e + (b * b * b - a * a * a) * e * e / 3, (a - b) * e - q.lead, g > 0 ? q.V : q.low, g > 0 ? q.A : q.down, g > 0 ? q.down : q.A, e, r};
}

inline Shape furthest(const Side &q, double T) {
    double t = T + q.s, D = q.f - q.v, p = q.A, z = q.B, x, t1;
    if (q.e == 0 && !(q.A < INFINITY)) return {0, 0, q.V, 0, t, q.V * t - q.d, false};  // the speed jumps
    if (!(t > 0)) return {0, 0, q.v, 0, 0, -q.d, false};
    bool falls = false;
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
        if (p < q.A) x = p * p * q.e, t1 = 2 * p * q.e;
        else x = D + z * z * q.e, t1 = t - 2 * z * q.e;
    }
    double w = q.v + x;
    if ((w > q.V) & (p > 0) & (z > 0)) {
        double up = q.V - q.v, down = q.V - q.f, t3;
        t1 = tau(up, q.A, q.e), t3 = tau(down, q.B, q.e);
        if (up < q.A * q.A * q.e) p = std::sqrt(std::fmax(up, 0) / q.e);
        if (down < q.B * q.B * q.e) z = std::sqrt(std::fmax(down, 0) / q.e);
        return {p, z, q.V, t1, t, q.V * t - (up * t1 + down * t3) / 2 - q.d, false};
    }
    return {p, z, w, t1, t, (q.v + w) / 2 * t1 + (w + q.f) / 2 * (t - t1) - q.d, falls};
}

inline double rate(const Side &q, const Shape &m) { return m.w + (q.e > 0 ? m.p * m.z * q.e / 2 : 0) + q.r; }

// The least time in which the speed and the acceleration change, a problem one derivative lower.
inline double soonest(const Ask &q) {
    double D = q.vf - q.v0, sum = q.a0 + q.af, g = 2 * D >= sum * std::fabs(q.af - q.a0) * q.e ? 1 : -1;
    if (q.e == 0 && !(q.A < INFINITY)) return 0;
    return tau(g * D + (q.a0 * q.a0 + q.af * q.af) / 2 * q.e, g > 0 ? q.A : q.down, q.e) - g * sum * q.e;
}

struct One { Side side[2]; double from[2], to[2], first, grain, lead; bool speed; };  // from, to: the times in which the speed cannot be gained

// `room`: the share of the speeds at the ends, with what their accelerations add, by which the end may miss the target for each second.
inline One read(const Ask &q, double room) {
    const double s = std::fmin(std::fabs(q.v0) + std::fabs(q.vf) + (q.a0 * q.a0 + q.af * q.af) * q.e, std::fmax(q.V, q.low));  // MENDED: no more than the speed limit
    One o{{side(q, 1, room * s), side(q, -1, room * s)}, {0, 0}, {0, 0}, q.lead + soonest(q) * (1 + 4 * U), 16 * U * s, q.lead, q.speed};
    if (q.a0 * q.af * q.e > 0) {  // a derivative lower: the acceleration limit is that of the speed, 1 / e that of the acceleration
        bang::Joint j = bang::read({q.v0, q.a0, q.vf, q.af, q.A, 1 / q.e});
        const double k = bang::AIM * std::fmax(std::fabs(j.hi), std::fabs(j.lo));
        j.V = q.down, bang::block(j, j.lo, j.m, k, 0);
        j.V = q.A, bang::block(j, -j.hi, -j.m, k, 1);
        for (int i = 0; i < 2; i++) o.from[i] = q.lead + j.from[i], o.to[i] = q.lead + j.to[i];
    }
    return o;
}

inline double over(const One &o, const Side &q, const Shape &m, double T) { return m.over + q.r * (T - o.lead); }  // with what may be missed
inline bool shut(const One &o, const Side &q, const Shape &m, double T) { return over(o, q, m, T) < -(o.grain + 16 * U * std::fabs(m.w)) * m.t; }

// The end of the blocked time around T. `formulas` = false: always by halving, as the plainest program does it.
template <bool formulas> inline double opening(const One &o, const Side &q, double T) {
    double low = T, high = 0;
    Shape m = furthest(q, T);
    for (int i = 0; i < 50 && m.falls; i++) {  // on the falling part
        const double by = rate(q, m);
        if (!(by > 0)) break;  // the way shrinks from here to the growing part
        const double next = std::fmax(low - over(o, q, m, low) / by, low * (1 + 2 * U));
        const Shape there = furthest(q, next);
        if (!there.falls && !shut(o, q, there, next)) break;  // MENDED: past the falling part a time that is open says nothing of those before it
        low = next, m = there;
        if (!shut(o, q, m, low)) return low;
    }
    if (formulas) {
        const double D = q.d - q.r * (q.s + o.lead), V = q.V + q.r, up = q.V - q.v, down = q.V - q.f;
        const double t1 = tau(up, q.A, q.e), t3 = tau(down, q.B, q.e), t = (D + (up * t1 + down * t3) / 2) / V;
        if (q.e == 0 && !(q.A < INFINITY)) return D / V - q.s;
        if (t >= t1 + t3) high = t - q.s;
        else {  // both accelerations are held: c w^2 + 2 h w = R
            double a = 1 / q.A, b = 1 / q.B, c = a + b, k = (q.A + q.B) * q.e, h = k / 2 + q.r * c;
            double R = 2 * D + q.v * q.v * a + q.f * q.f * b - (q.A * q.v + q.B * q.f) * q.e + 2 * q.r * (q.v * a + q.f * b - k);
            double g = h * h + c * R, w = (std::sqrt(std::fmax(g, 0)) - h) / c;
            if ((g >= 0) & (w - q.v >= q.A * q.A * q.e) & (w - q.f >= q.B * q.B * q.e)) high = (w - q.v) * a + (w - q.f) * b + k - q.s;
        }
        if (high > low) return high;
    }
    // On the growing part a step of Newton's rule from the left passes the opening, and one from the right does not.
    double by = m.falls ? 0 : rate(q, m), step = 0x1p-20 * (T - o.lead) + 0x1p-40 * T + 0x1p-40;  // MENDED: at T = 0 the step was 0, and the search never ended
    high = formulas && by > 0 ? std::fmin(low - over(o, q, m, low) / by, 8000) : low + step;  // MENDED: where the way hardly grows yet, this went to 1e12 s
    for (; high < 1e5; step *= 4, high = high + step) {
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
    if (room == 0) room = n == 1 && q->e > 0 ? 0x1.8p-44 : q->e > 0 ? 0x1p-47 : 8 * U;
    for (size_t i = 0; i < n; i++) o[i] = read(q[i], room), T = std::fmax(T, o[i].first);
    size_t fine = 0;  // joints in a row that can
    for (size_t i = 0, steps = 0; fine < n; i = i + 1 < n ? i + 1 : 0) {
        if (cycle > 0) {
            double k = std::ceil(T / cycle);
            k -= (k - 1) * cycle >= T, T = std::fmax(T, k * cycle);
        }
        if (++steps > 64 * n || !(T <= bang::LONGEST)) return -1;
        double was = T;
        for (int k = 0; k < 2; k++)
            if ((T > o[i].from[k]) & (T < o[i].to[k])) T = o[i].to[k];
        for (int k = 0; k < 2 && !o[i].speed; k++) {
            shapes[i][k] = furthest(o[i].side[k], T);
            if (shut(o[i], o[i].side[k], shapes[i][k], T)) T = std::fmax(opening<formulas>(o[i], o[i].side[k], T), std::nextafter(T, INFINITY));
        }
        fine = T == was ? fine + 1 : 0;
    }
    for (size_t i = 0; i < n; i++) {
        double a = std::fmax(shapes[i][0].over, 0), b = std::fmax(shapes[i][1].over, 0);
        share[i] = o[i].speed ? 0 : a + b > 0 ? b / (a + b) : 1;
    }
    return T;
}

// MENDED: the end speed may be off too, by a part of its row, as `saved` does it without a jerk limit. For one joint that did not get its first time.
template <bool formulas> inline double plan_near(Ask *q, One *o, Shape (*shapes)[2], double *share) {
    double best = plan<formulas>(q, 1, o, shapes, share);
    if (q->speed || q->e == 0 || (best >= 0 && best <= o->first * (1 + 0x1p-30))) return best;
    const double s = std::fmin(std::fabs(q->v0) + std::fabs(q->vf) + (q->a0 * q->a0 + q->af * q->af) * q->e, std::fmax(q->V, q->low));
    bool near = false;  // whether what the end speed may be off is worth the way that is missing, just after a time in which the speed is reached
    for (double T : {o->first, o->to[0], o->to[1], o->from[0], o->from[1]})
        if (T >= o->first && T < best) {
            double short_by = 0;
            for (int k = 0; k < 2; k++) short_by = std::fmax(short_by, -furthest(o->side[k], T).over);
            near |= short_by <= 8 * s * (std::sqrt(0x1p-43 * s * q->e) + 0x1p-43 * T);
        }
    if (best >= 0 && !near) return best;
    const Ask given = *q;
    Ask kept = given;
    const double ramp = given.v0 + (given.a0 + given.af) * std::fabs(given.af - given.a0) * given.e / 2;  // the end speed of one ramp
    for (double by : {-0x1.8p-44, 0x1.8p-44, 0.}) {
        Ask x = given;
        if (by == 0 && std::fabs(ramp - x.vf) > 0x1.8p-44 * s) continue;
        x.vf = std::fmin(std::fmax(by == 0 ? ramp : x.vf + by * s, -x.low), x.V);
        const double T = plan<formulas>(&x, 1, o, shapes, share);
        if (T >= 0 && (best < 0 || T < best * (1 - 0x1p-38) - 0x1p-40)) best = T, kept = x;
    }
    *q = kept;
    return plan<formulas>(q, 1, o, shapes, share);
}

// ---- What becomes another value in the same request. ----

struct Way { double t1, t2; };  // the acceleration changes at the full jerk for t1 and is held for t2

// From a start outside of the limits the shortest way back, and then a request from its end, later by that. For equal limits.
inline Way get_back(Ask &q) {
    const double J = 1 / q.e, settled = q.v0 + q.a0 * std::fabs(q.a0) * q.e / 2, V = q.V * bang::HAIR, A = q.A * bang::HAIR;
    if (std::fabs(q.a0) <= A && (q.speed || (std::fabs(q.v0) <= V && std::fabs(settled) <= V))) return {0, 0};
    const double g = std::fabs(q.a0) > A ? std::copysign(1, q.a0) : std::fabs(settled) > V ? std::copysign(1, settled) : std::copysign(1, q.v0);
    double a = g * q.a0, v = g * q.v0, limit = std::fmin(q.A, 2 * std::sqrt(q.V / q.e)), t1, t2 = 0, b, w;
    if (q.speed) t1 = (a - q.A) * q.e, b = q.A, w = v + (a + b) / 2 * t1;
    else if (q.e == 0) t1 = 0, t2 = (v - q.V) / q.A, b = 0, w = q.V;
    else {
        const double fast = 2 * J * (v - q.V) + a * a, slow = 2 * J * (v + q.V) + a * a - limit * limit;
        if (a > limit && fast <= 0) {
            t1 = (a - limit) * q.e, b = limit, w = v + (a + b) / 2 * t1;
            if (slow <= 0) t2 = -slow / (2 * J * limit), w = -q.V;
        } else if (fast <= limit * limit) b = -std::sqrt(fast), t1 = (a - b) * q.e, w = q.V;
        else b = -limit, t1 = (a - b) * q.e, t2 = (fast - limit * limit) / (2 * J * limit), w = q.V;
    }
    const double v1 = v + (a + b) / 2 * t1;
    q.p0 += g * ((v + v1) / 2 * t1 + (a - b) * t1 * t1 / 12 + (v1 + w) / 2 * t2);
    q.v0 = g * w, q.a0 = q.e == 0 ? 0 : g * b, q.lead += t1 + t2;
    return {t1, t2};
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
