// Trial, not proved: the general program with a jerk limit, in a form that keeps its digits in short motions. e = 1 / J.
//
// To change the speed by x at an acceleration of at most A takes, from acceleration 0 to acceleration 0, tau(x) = x / A + A e if x >= A^2 e, else 2 sqrt(x e).
// A start with the acceleration b is one with acceleration 0 that began b e earlier, the same at the end. That is one formula for the furthest motion of a
// time (`furthest`). In a motion shorter than (|b| + |f|) e the added time is longer than the motion, and digits are lost.
//
// THE FRAME. Seen by someone who moves at the constant acceleration c, the same motion has all accelerations less by c, the speeds by c t and the way by
// c t^2 / 2; the limits of the acceleration are A - c and B + c, and the jerk is as it was. With c = (b + f) / 2 the ends have the accelerations -q and q,
// q = (f - b) / 2, and what is added is no longer than the motion. Only the speed limit would move with c, and a motion so short never reaches it: a cruise needs
// the time (|b| + |f|) e for the ramps at its ends alone. So it is the same formula with other numbers: c for a short time, 0 for any other.
//
// The motion is written by its first and last ramp, x = p - b and y = z + f, and not by its peaks, from which a short ramp cannot be read.
#pragma once
#include <cmath>
#include <cstddef>

namespace gate {

constexpr double U = 0x1p-53, LONGEST = 7000, HAIR = 1 + 0x1p-40;
#ifndef AIM
#define AIM 0.9  // the share of the row that the search counts
#endif

struct Ask { double p0, v0, a0, pf, vf, af, V, A, e, low = V, down = A, lead = 0, J = 1 / e; };

// One direction. v0, vf: vf with what it may be missed by. v, w, d, s: the ends and the target with their ramps drawn back to 0, the time that this adds.
struct Side { double v0, vf, way, b, f, V, A, B, e, c, q, brief, v, w, d, s; };

enum { FREE, UP = 1, DOWN = 2, CRUISE = 4 };  // which accelerations are held, and whether the speed limit is
struct Shape { double x, h, k, y; int kind; double over, p, z, speed; bool falls; };  // p, z, speed: the peaks and the speed between them, for the rate

inline double tau(double x, double A, double e) { return x >= A * A * e ? x / A + A * e : 2 * std::sqrt(std::fmax(x, 0) * e); }

inline Side side(const Ask &q, double g, double k) {
    Side s;
    const double b = g * q.a0, f = g * q.af, e = q.e;
    s.v0 = g * q.v0, s.vf = g * q.vf + k, s.way = g * (q.pf - q.p0), s.b = b, s.f = f, s.e = e;
    s.V = g > 0 ? q.V : q.low, s.A = g > 0 ? q.A : q.down, s.B = g > 0 ? q.down : q.A;
    s.c = (b + f) / 2, s.q = (f - b) / 2, s.brief = (std::fabs(b) + std::fabs(f)) * e;
    s.v = s.v0 - b * b * e / 2, s.w = s.vf - f * f * e / 2, s.s = (b - f) * e, s.d = s.way + (s.v0 * b - s.vf * f) * e + (f * f * f - b * b * b) * e * e / 3;
    return s;
}

// The furthest motion in the time T with accelerations up to A and down to -B, which lie past those at the ends.
inline Shape furthest(const Side &o, double T, double A, double B) {
    const double e = o.e, most_x = A - o.b, most_y = B + o.f;
    double a = o.b, f = o.f, v = o.v, w = o.w, d = o.d, t = T + o.s, c = 0;
    if (T < o.brief) {  // the frame
        const double q = o.q, end = o.vf - o.c * T, less = q * q * e / 2;
        c = o.c, a = -q, f = q, A = most_x - q, B = most_y - q, t = T - 2 * q * e;
        v = o.v0 - less, w = end - less, d = o.way - c * T * T / 2 - (o.v0 + end) * q * e + 2 * q * q * q * e * e / 3;
    }
    if (!(t > 0)) t = 0;
    double D = w - v, p = A, z = B, h = 0, k = 0, x, y;
    int kind = FREE;
    bool rigid = false, falls = false;
    const double both = ((t - (A + B) * e) * B + D) * A / (A + B);  // the change of the speed if both accelerations are held
    if (A + B > 0 && both >= A * A * e && both - D >= B * B * e) kind = UP | DOWN, h = both / A - A * e, k = (both - D) / B - B * e, x = most_x, y = most_y;
    else {
        const double sum = t / (2 * e), less = t > 0 ? 2 * D / t : 0;
        p = (sum + less) / 2, z = (sum - less) / 2;
        if (p > A || z > B) {  // one of them is held
            const double first = std::sqrt(std::fmax(B * t + D, 0) / e) - B, last = std::sqrt(std::fmax(A * t - D, 0) / e) - A;
            if ((first >= A) & (last >= B)) p = A, z = B, kind = both / A - A * e > (both - D) / B - B * e ? UP : DOWN;  // both, but for a rounding: the longer hold is the one
            else if ((p > A) & (last <= B)) p = A, z = last, kind = UP;
            else z = B, p = std::fmin(first, A), kind = DOWN;
        }
        x = kind & UP ? most_x : p - a, y = kind & DOWN ? most_y : z + f;
        if (t == 0) x = -1;  // one ramp is all
        if ((x < 0) | (y < 0)) {  // the ramps leave no time to miss the speed at the end by all that is allowed: it is what they give
            rigid = true, kind = FREE;
            const double all = sum - a + f;
            if (x < 0) x = 0, y = all; else y = 0, x = all;
            if (y >= most_y) y = most_y, kind |= DOWN;
            if (x >= most_x) x = most_x, kind |= UP;
            p = x + a, z = y - f;
            const double hold = std::fmax(t - 2 * (p + z) * e, 0);
            if (kind == (UP | DOWN)) h = std::fmin(std::fmax(both / A - A * e, 0), hold), k = hold - h;
        }
        if (kind == UP) h = std::fmax(t - 2 * (p + z) * e, 0);
        if (kind == DOWN) k = std::fmax(t - 2 * (p + z) * e, 0);
    }
    const double P = p + c, Z = z - c, gain = p * (p * e + h), t1 = 2 * p * e + h;
    double over;
    if (rigid) {
        const double was = D;
        D = gain - z * (z * e + k), d -= (D - was) * f * e;
    }
    const double speed = v + gain;
    if (T >= o.brief && speed > (rigid ? o.V * HAIR : o.V) && p > 0 && z > 0) {
        const double up = o.V - v, down = o.V - w, first = tau(up, A, e), last = tau(down, B, e);
        kind = CRUISE;
        if (up < A * A * e) p = std::sqrt(std::fmax(up, 0) / e), x = p - a, h = 0; else p = A, x = most_x, h = up / A - A * e, kind |= UP;
        if (down < B * B * e) z = std::sqrt(std::fmax(down, 0) / e), y = z + f, k = 0; else z = B, y = most_y, k = down / B - B * e, kind |= DOWN;
        if ((x < 0) | (y < 0)) {  // a ramp from the speed limit, up to a rounding: the speeds are what the ramps give
            x = std::fmax(x, 0), y = std::fmax(y, 0), p = x + a, z = y - f;
            const double t2 = 2 * p * e + h, t4 = 2 * z * e + k, top = v + p * (p * e + h), end = top - z * (z * e + k);
            return {x, h, k, y, kind, (v + top) / 2 * t2 + top * (t - t2 - t4) + (top + end) / 2 * t4 - d + (end - w) * f * e, p, z, o.V, false};
        }
        return {x, h, k, y, kind, o.V * t - (up * first + down * last) / 2 - d, p, z, o.V, false};
    }
    over = (v + speed) / 2 * t1 + (speed + v + D) / 2 * (t - t1) - d;
    falls = kind == FREE ? P * P + 4 * P * Z + Z * Z < 0 : kind == UP ? 4 * Z < -P : kind == DOWN && 4 * P < -Z;
    return {x, h, k, y, kind, over, P, Z, o.v + P * (P * e + h), falls};
}
inline Shape furthest(const Side &o, double T) { return furthest(o, T, o.A, o.B); }

// The time of a motion that goes r past both accelerations at the ends, or to the limit and stays there for what is left of G.
inline double past(const Side &s, double r, double G) {
    const double M = std::fmax(s.b, s.f), m = std::fmin(s.b, s.f), far = s.A - M;
    return r <= far ? (2 * r + (M - m)) * s.e : (2 * far + (M - m)) * s.e + (G - far * (2 * M + far)) * s.e / s.A;
}

// From when on the speed at the end can be vf itself, or 0.
inline double full(const Side &s) {
    const double M = std::fmax(s.b, s.f), m = std::fmin(s.b, s.f), G = ((s.vf - s.v0) - (M - m) * (M + m) / 2 * s.e) / s.e, root = M * M + G;
    return root > 0 && (G > 0 || M < 0) ? past(s, M >= 0 ? G / (M + std::sqrt(root)) : std::sqrt(root) - M, G) : 0;
}

struct One {
    Side side[2];
    double first, from, to, lead, own, V, A, rest, twice, change, sum, share;  // from, to: the times in which the speed cannot be gained
    bool group, mirror;  // mirror: at rest at both ends under equal limits, so the furthest motions of both directions are one
    // What the end may miss of the way.
    double may(double T) const {
        if (!group) return share * std::fmin(own, V) * T + rest;
        const double pushed = std::fmax(std::fmax(steep * T, 2 * change), 4 * std::fabs(twice - sum * T) / T);
        return share * std::fmin(own + std::fmin(pushed, A * T), V) * T + rest;
    }
    double steep, slow;  // slow: 1 / V, as far as it says which joint takes long
};

inline One read(const Ask &q, bool group, bool positions) {
    One o;
    const double b = q.a0, f = q.af, e = q.e;
    o.own = std::fabs(q.v0) + std::fabs(q.vf) + (b * b + f * f) * e, o.V = std::fmax(q.V, q.low), o.A = std::fmax(q.A, q.down), o.group = group, o.lead = q.lead;
    o.share = AIM * (group ? 0x1p-42 : 0x1p-43), o.steep = std::fmax(std::fabs(b), std::fabs(f)), o.change = std::fabs(q.vf - q.v0), o.twice = 2 * (q.pf - q.p0), o.sum = q.v0 + q.vf;
    o.rest = positions && o.own > 0 ? AIM * std::fmin(0x1p-49 * (std::fabs(q.p0) + std::fabs(q.pf)), 0x1p-10 * std::fabs(q.pf - q.p0)) : 0;
    o.slow = 1 / o.V, o.mirror = o.own == 0 && q.V == q.low && q.A == q.down;
    const double k = AIM * 0x1p-43 * std::fmin(o.own, o.V);
    o.first = std::fabs(f - b) * e, o.from = o.to = 0;
    for (int i = 0; i < 2; i++) {
        const double g = i ? -1 : 1;
        Side &s = o.side[i] = side(q, g, k);
        if (o.own == 0) continue;
        // The speed at the end may be less by k, and s.vf is more by k. The least and the greatest speed of a time are reached by going r past both accelerations at the ends: r^2 + 2 M r = G, no further than the limit.
        const double M = std::fmax(s.b, s.f), m = std::fmin(s.b, s.f), G = (s.vf - s.v0 - 2 * k) * q.J - (M - m) * (M + m) / 2, root = M * M + G;
        const auto time = [&](double r) { return past(s, r, G); };
        if (G > 0) o.first = std::fmax(o.first, time(M >= 0 ? G / (M + std::sqrt(root)) : std::sqrt(root) - M));
        else if (M < 0 && root > 0) o.from = time(-G / (std::sqrt(root) - M)), o.to = time(std::sqrt(root) - M);
    }
    return o;
}

inline double rate(const Side &q, const Shape &m) { return m.kind & CRUISE ? q.V : m.speed + m.p * m.z * q.e / 2; }
inline double over(const One &o, const Shape &m, double T) { return m.over + o.may(T); }  // with what may be missed
inline bool shut(const One &o, const Shape &m, double T) { return m.over < 0 && over(o, m, T) < -16 * U * (std::fabs(m.speed) + o.own) * T; }

// The opening between a time that is shut and one that is open, where the way is nearly a line.
inline double between(const One &o, const Side &q, double low, double below, double high, double above) {
    for (int i = 0; i < 60; i++) {
        const double part = below / (below - above);
        double x = low + (high - low) * part;
        if (i % 3 == 2 || !(x > low && x < high)) x = (low + high) / 2;
        if (!(x > low && x < high)) break;
        const double now = over(o, furthest(q, x), x);
        if (now >= 0) high = x, above = now; else low = x, below = now;
    }
    return high;
}

// The end of the shut time around T; m is the furthest motion of T. Only a guess: the search asks again there.
inline double opening(const One &o, const Side &q, double T, Shape m) {
    double low = T, high = 0;
    bool found = false;
    if (const double full = (m.x <= 0x1p-20 * m.y) | (m.y <= 0x1p-20 * m.x) ? gate::full(q) : 0; T < full && full - T <= 0x1p-20 * T) {  // the speed at the end still grows with the time, up to `full`, so the rate says nothing
        const Shape n = furthest(q, full);
        if (over(o, n, full) >= 0) {
            return between(o, q, low, over(o, m, low), full, over(o, n, full));
        }
        low = T = full, m = n;
    }
    for (int i = 0; i < 50 && m.falls; i++) {  // while the rate falls, Newton's rule from the left does not pass the opening
        const double by = rate(q, m);
        if (!(by > 0)) break;  // the way shrinks from here to where the rate grows
        const double x = std::fmax(low - over(o, m, low) / by, low * (1 + 2 * U));
        m = furthest(q, x);
        if (shut(o, m, x)) low = x;
        else if (m.falls) return x;
        else { found = true, high = x; break; }
    }
    if (!found) {
        const double r = o.share * std::fmin(o.own, o.V), d = q.d - o.rest, V = q.V + r, up = q.V - q.v, down = q.V - q.w, e = q.e;
        const double t1 = tau(up, q.A, e), t3 = tau(down, q.B, e), t = (d + r * q.s + (up * t1 + down * t3) / 2) / V;
        if (t >= t1 + t3) high = t - q.s;
        else {  // both accelerations are held: c w^2 + 2 h w = R
            const double a = 1 / q.A, b = 1 / q.B, c = a + b, k = (q.A + q.B) * e, h = k / 2, R = 2 * d + q.v * q.v * a + q.w * q.w * b - (q.A * q.v + q.B * q.w) * e;
            const double g = h * h + c * R, w = (std::sqrt(std::fmax(g, 0)) - h) / c;
            if ((g >= 0) & (w - q.v >= q.A * q.A * e) & (w - q.w >= q.B * q.B * e)) high = (w - q.v) * a + (w - q.w) * b + k - q.s;
        }
        if (high > low && high >= q.brief) {  // the formula subtracts, a step of Newton's rule gives its digits back
            m = furthest(q, high);
            const double by = rate(q, m), x = by > 0 ? high - over(o, m, high) / by : high;
            return x > low ? x : high;
        }
    }
    // While the rate grows, a step of Newton's rule from the left passes the opening, and one from the right does not.
    if (!found) {
        const double by = m.falls ? 0 : rate(q, m), t = std::cbrt(32 * q.e * std::fmax(q.d, 0)) - q.s;
        high = by > 0 ? std::fmin(low - over(o, m, low) / by, 2 * low) : low * 1.25;
        if (t > low && (t < high || !(by > 0))) high = t;
        if (!(high > low)) high = low * (1 + 0x1p-20) + 0x1p-60;
        for (; high < 1e5; high += 4 * (high - T)) {
            m = furthest(q, high);
            if (over(o, m, high) >= 0) break;
            low = high;
        }
    }
    double hair = 4 * U;
    for (int i = 0; i < 60; i++) {
        double x = (low + high) / 2;
        const double by = rate(q, m), next = high - over(o, m, high) / by;
        if (by > 0 && high - next <= 4 * U * high) return high;
        if (by > 0 && next > low) x = next;
        else if (by > 0 && low - next < hair * high && low + hair * high < high) x = low + hair * high, hair *= 8;  // the step ended a hair short
        if (!(x > low && x < high)) return high;
        const Shape n = furthest(q, x);
        if (over(o, n, x) >= 0) high = x, m = n; else low = x;
    }
    return high;
}

// The furthest motion of a joint at rest in the other direction.
inline Shape mirrored(const One &o, const Shape &m, int k) {
    Shape n = m;
    n.over += o.side[k].way - o.side[k ^ 1].way;
    return n;
}

struct Motion { Shape m[2]; double A[2], B[2], share; };

// Whether a joint whose way is small in a long time has a motion under lower limits. Then both of its furthest motions are of its own size, and with
// more acceleration it has one all the more.
inline bool gently(const One &o, double T, Motion &r) {
    if (std::fmin(o.A * T, o.V) <= 64 * o.own) return false;
    const double by = 1 / T, pushed = std::fmax(std::fmax(o.steep, 2 * o.change * by), 4 * std::fabs(o.twice - o.sum * T) * by * by);
    if (std::fmin(o.A * T, o.V) <= 64 * (pushed * T + o.own)) return false;
    for (double top = 2 * pushed; top > 0 && top < o.A; top *= 8) {
        for (int i = 0; i < 2; i++) {
            const Side &s = o.side[i];
            r.A[i] = std::fmin(top, s.A), r.B[i] = std::fmin(top, s.B), r.m[i] = i && o.mirror ? mirrored(o, r.m[0], 0) : furthest(s, T, r.A[i], r.B[i]);
        }
        if (r.m[0].over >= 0 && r.m[1].over >= 0) return true;
        if (top * T > o.V) break;
    }
    return false;
}

// The least common time, or -1, and for each joint its two furthest motions and the share of the first in their mixture.
inline double plan(const Ask *q, size_t n, One *o, Motion *out, bool positions, double least = 0, double cycle = 0) {
    double T = least;
    for (size_t i = 0; i < n; i++) o[i] = read(q[i], n > 1, positions), T = std::fmax(T, o[i].lead + o[i].first);
    size_t fine = 0, start = 0;  // the joint that probably takes longest is asked first
    double longest = -1;
    for (size_t i = 0; n > 1 && i < n; i++) {
        const double about = std::fabs(o[i].twice) * o[i].slow;
        if (about > longest) longest = about, start = i;
    }
    for (size_t i = start, steps = 0; fine < n; i = i + 1 < n ? i + 1 : 0) {
        if (cycle > 0) {
            double k = std::ceil(T / cycle);
            k -= (k - 1) * cycle >= T, T = std::fmax(T, k * cycle);
        }
        if (++steps > 64 * n || !(T <= LONGEST)) return -1;
        const double was = T, lead = o[i].lead;
        const auto leave = [&] { if ((T - lead > o[i].from) & (T - lead < o[i].to)) T = lead + o[i].to; };
        leave();
        if (n > 1 && T > lead + o[i].first && gently(o[i], T - lead, out[i])) {
            fine = T == was ? fine + 1 : 0;
            continue;
        }
        for (int k = 0; k < 2; k++) out[i].A[k] = o[i].side[k].A, out[i].B[k] = o[i].side[k].B;
        for (int j = 0; j < 2; j++) {
            const int k = j ^ (o[i].twice < o[i].sum * (T - lead));  // the way that is longer than that of the mean speed is the one that may be shut
            Shape &m = out[i].m[k] = j && o[i].mirror ? mirrored(o[i], out[i].m[k ^ 1], k ^ 1) : furthest(o[i].side[k], T - lead);
            if (!shut(o[i], m, T - lead)) continue;
            const double now = T - lead, from = o[i].from;
            double next = opening(o[i], o[i].side[k], now, m);
            // The times from `from` to `to` have no motion: the last one before them and the first one after them are asked. Just before them the speed at the end changes with the time, and the rate does not say how.
            if (now < from && next > from * (1 - 0x1p-20)) {
                const Shape last = furthest(o[i].side[k], from);
                next = shut(o[i], last, from) ? next > from ? o[i].to : next : over(o[i], last, from) >= 0 ? between(o[i], o[i].side[k], now, over(o[i], m, now), from, over(o[i], last, from)) : from;
            }
            T = std::fmax(lead + next, std::nextafter(T, INFINITY)), leave();
            break;
        }
        fine = T == was ? fine + 1 : 0;
    }
    for (size_t i = 0; i < n; i++) {
        Motion &r = out[i];
        const double a = std::fmax(r.m[0].over, 0), b = std::fmax(r.m[1].over, 0);
        r.share = a + b > 0 ? b / (a + b) : r.m[0].over >= r.m[1].over ? 1 : 0;
    }
    return T;
}

struct Way { double t1, t2; };
// From a start outside of the limits the shortest way back, and then a request from its end, later by that.
// In the direction g in which a limit is passed: G and up are the limits of the speed and the acceleration, down the one of the deceleration, H the speed limit the other way.
inline Way get_back(Ask &q) {
    const double settled = q.v0 + q.a0 * std::fabs(q.a0) * q.e / 2;
    auto fast = [&](double v) { return v > q.V * HAIR || v < -q.low * HAIR; };
    bool steep = q.a0 > q.A * HAIR || q.a0 < -q.down * HAIR;
    if (!steep && !fast(q.v0) && !fast(settled)) return {0, 0};
    // The way back has a lower limit for the acceleration if the speed limit is low for the given one (spec/motion.md, chapter 4).
    steep = steep || q.a0 * q.a0 * q.e > 4 * (q.a0 > 0 ? q.low : q.V) * HAIR;
    const double g = std::copysign(1, steep ? q.a0 : fast(settled) ? settled : q.v0);
    const double G = g > 0 ? q.V : q.low, H = g > 0 ? q.low : q.V, up = g > 0 ? q.A : q.down, down = g > 0 ? q.down : q.A;
    double a = g * q.a0, v = g * q.v0, t1, t2 = 0, b, w;

    if (q.e == 0) t1 = 0, t2 = (v - G) / down, b = 0, w = G;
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

}  // namespace gate
