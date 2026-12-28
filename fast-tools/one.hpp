// One joint in position control with a jerk limit: an answer from doubles, and a check that it is right. Unproved prototype.
// Units: the jerk limit is 1, speeds are v*j, distances d*j*j, times t*j (all in units of the acceleration).
#pragma once
#include <xmmintrin.h>
#include "dd.hpp"
#include "motion.h"
enum { DONE = 0, WHY_INPUT, WHY_LIMIT, WHY_START, WHY_LENS, WHY_CREST, WHY_TIE, WHY_ROOT, WHY_LONG, WHY_CHECK, WHY_COVER, WHY_BLOCKED, REFUSED, WHYS };
static const char *why_name[] = {"done", "input", "limit", "start", "lens", "crest", "tie", "root", "long", "check", "cover", "blocked", "refused"};
struct Side { dd l, r, W2; double a0, af, e; dd ee; };  // read so that r >= l; W2 is twice W
struct Row { double p, z, h, k, c; };

// One direction of a joint, read so that r >= l. The furthest motion of a duration has the level y = z + k.
struct View {
    dd L, R, X2, E; double lo, hi, e, x2, b, f, A, AA, yT; bool back, free;  // free: without a hold for |y| <= yT
    void set(dd l, dd r, dd x, double a0, double af, double a) {
        E = r - l; back = E.h < 0; X2 = x; A = a; AA = a * a;
        if (back) L = r, R = l, E = -E, b = -af, f = -a0; else L = l, R = r, b = a0, f = af;
        lo = L.h, hi = R.h, e = E.h, x2 = X2.h; const double t = AA - e; free = t > 0; yT = free ? std::sqrt(t) : 0;
    }
    double peak(double y) const { return !free || std::fabs(y) > yT ? A : std::sqrt(e + y * y); }
    double way(double y) const {  // twice the way (W) of the level y <= A
        const double t = y * y, m = hi + t; double p = A, h = 0;
        if (!free || std::fabs(y) > yT) h = (e + t) / A - A; else p = std::sqrt(e + t);
        return (m + lo) * (2 * p + h) + (m + hi) * 2 * y;
    }
    double time(double y) const {
        double p = A, h = 0; if (!free || std::fabs(y) > yT) h = (e + y * y) / A - A; else p = std::sqrt(e + y * y);
        return 2 * (p + y) + h + f - b;
    }
    double waits(double q) const { return hi + q * q - .5 * peak(q) * q; }  // the waiting speed of the level -q
    // The crest of the way between the levels -f and -end, or -1.
    double crest(double end, double f) const {
        if (!(waits(f) > 0)) return -1;
        if (!free || (f > yT && !(waits(yT) > 0))) {
            const double t = .25 * AA - 4 * hi; if (!(t >= 0)) return -1;
            const double q = .5 * (.5 * A + std::sqrt(t)); return q < f && q > end ? q : -1;
        }
        const double c = 8 * hi - e, t = c * c - 48 * hi * hi; if (!(c < 0) || !(t >= 0)) return -1;
        const double Q = (std::sqrt(t) - c) * (1. / 6), q = std::sqrt(Q);
        return hi + Q > 0 && q < f && q < yT && q > end ? q : -1;
    }
};
// The root of a function that is negative at a and positive at b, by Newton's steps from x on.
template <class F> static inline bool newton(double a, double b, double &x, double &s, F f) {
    for (int n = 0; n < 60; ++n) {
        const double y = f(x, s);
        if (y < 0) a = x; else b = x;
        double next = x - y / s;
        if (!(next >= a && next <= b)) next = .5 * (a + b);
        const double step = next - x; x = next;
        if (std::fabs(step) <= 2e-9 * std::fabs(x)) return true;
    }
    return false;
}


#ifdef DEBUG
#include <cstdio>
static int where[1000];
#define ROOT_FAILS return where[__LINE__]++ < 3 && printf("root line %d: from %.17g to %.17g bracket %d lo %.6g hi %.6g e %.6g x2 %.17g A %.6g V %.6g b %.6g f %.6g way(from) %.17g\n", __LINE__, from, to, bracket, o.lo, o.hi, o.e, o.x2, o.A, j.vjj.h, o.b, o.f, o.way(from)), WHY_ROOT
#else
#define ROOT_FAILS return WHY_ROOT
#endif
static inline uint64_t bits(double x) { uint64_t w; std::memcpy(&w, &x, 8); return w; }
static inline bool range(double x) { return x >= 1e-6 && x < 1e9; }


struct Joint {
    double p0, v0, a0, pf, vf, af, V, A, J, mag, size, bias; bool moving;
    dd l, r, ul, ur, even, odd, vjj;
    void view(View &o, bool d) const { if (!d) o.set(l, r, even + odd, a0, af, A); else o.set(-ul, -ur, even - odd, -a0, -af, A); }
};
struct Found { Row q; dd time; double slack, room, first, back_b, back_f; bool down, back; };

static inline int prepare(uint32_t control, const motion_state &c, const motion_state &t, const motion_limits &lim, Joint &j, bool once = false) {
    const double A = lim.a_max, V = lim.v_max, J = lim.j_max;
    if (control != 0 || !range(A) || !range(V) || !range(J) || lim.v_min != 0 || lim.a_min != 0) return WHY_INPUT;
    const double p0 = c.p, pf = t.p, v0 = c.v, vf = t.v, a0 = c.a, af = t.a;
    if (!(std::fabs(p0) < 1e60) || !(std::fabs(pf) < 1e60) || !(std::fabs(v0) <= V) || !(std::fabs(vf) <= V) || !(std::fabs(a0) <= A) || !(std::fabs(af) <= A)) return WHY_START;
    const dd u = two_prod(v0, J), w = two_prod(vf, J), q0 = sqr(a0), q1 = sqr(af);
    const double vj = V * J, h0 = q0.h * .5, h1 = q1.h * .5;
    // The speeds without the accelerations stay below the limit.
    {
        double s0 = a0 > 0 ? u.h + h0 : a0 < 0 ? h0 - u.h : 0, s1 = af < 0 ? w.h + h1 : af > 0 ? h1 - w.h : 0;
        double top = vj * (1 - 0x1p-50);
        if (s0 > top || s1 > top) {
            dd v = two_prod(V, J);
            if (s0 > top && (v - (a0 > 0 ? u : -u) - half(q0)).h < 0) return WHY_START;
            if (s1 > top && (v - (af < 0 ? w : -w) - half(q1)).h < 0) return WHY_START;
        }
    }
    const dd vjj = two_prod(V, J), JJ = two_prod(J, J), d = once ? dd{pf - p0, 0} : two_sum(pf, -p0), D = d * JJ;
    // Upwards: l, r, 2W; the mirrored joint has all signs changed, so r and l change places.
    // W = D + l a0 - r af + (a0^3 - af^3)/6 = D + u a0 - w af + (af^3 - a0^3)/3
    j.l = u - half(q0), j.r = w - half(q1);
    j.ul = u + half(q0), j.ur = w + half(q1);
    const dd third = {0x1.5555555555555p-1, 0x1.5555555555555p-55};  // 2/3
    j.odd = twice(D) + (q1 * af - q0 * a0) * third; j.even = twice(u * a0 - w * af);
    j.mag = 2 * std::fabs(D.h) + 2 * (std::fabs(u.h * a0) + std::fabs(w.h * af)) + h0 * std::fabs(a0) + h1 * std::fabs(af);
    j.p0 = p0, j.v0 = v0, j.a0 = a0, j.pf = pf, j.vf = vf, j.af = af, j.V = V, j.A = A, j.J = J, j.vjj = vjj;
    j.moving = (v0 != 0 || a0 != 0) && (vf != 0 || af != 0);
    j.size = j.mag + (std::fabs(u.h) + std::fabs(w.h) + h0 + h1) * (std::fabs(a0) + std::fabs(af));
    j.bias = 0x1p-36 * (q0.h + q1.h + std::fabs(u.h - w.h));
    return DONE;
}

// The root between the levels from and to, or from `from` on.
template <bool guess = false> static inline int finish(const Joint &j, const View &o, double from, double to, bool bracket, Found &out) {
    const double lo = o.lo, hi = o.hi, e = o.e, AA = o.AA, x2 = o.x2, b = o.b, f = o.f, yT = o.yT; const dd &L = o.L, &R = o.R, &X2 = o.X2, &E = o.E;
    Row q; double slack; dd total;  // slack: the rounding error of the words as lengths
    const double bound = 0x1p-96, vj = j.vjj.h, mag = j.mag, A = j.A; const dd vjj = j.vjj;
    int kind = -1; double top = to, m0 = 0;
    if (!bracket) {
        const double g1 = vj - lo, g2 = vj - hi;
        double pv, hv, zv, kv;
        if (g1 <= AA) pv = std::sqrt(g1), hv = 0; else pv = A, hv = g1 / A - A;
        if (g2 <= AA) zv = std::sqrt(g2), kv = 0; else zv = A, kv = g2 / A - A;
        if (x2 >= (vj + lo) * (2 * pv + hv) + (vj + hi) * (2 * zv + kv)) kind = 0;
        else if (kv > 0 && (from > A || x2 >= o.way(A))) kind = 1;  // from > A: both were held already
        else top = zv;
        if (guess && kind == 0) { out.time = {2 * (pv + zv) + hv + kv + (x2 - (vj + lo) * (2 * pv + hv) - (vj + hi) * (2 * zv + kv)) / (2 * vj) + f - b, 0}; return DONE; }
        if (kind == 0) {  // a cruise
            const dd G1 = vjj - L, G2 = vjj - R;
            dd P, H, Z, K;
            if (g1 <= AA) P = root(G1), H = {0, 0}; else P = {A, 0}, H = div(G1, A) + (-A);
            if (g2 <= AA) Z = root(G2), K = {0, 0}; else Z = {A, 0}, K = div(G2, A) + (-A);
            const dd C = div(X2 - (vjj + L) * (twice(P) + H) - (vjj + R) * (twice(Z) + K), twice(vjj));
            if (C.h < 0) ROOT_FAILS;
            q = {P.h, Z.h, H.h, K.h, C.h};
            slack = 2 * (P.l + Z.l) + H.l + K.l + C.l; total = twice(P + Z) + H + K + C;
        }
    }
    if (kind == 1) {  // both held: m^2 + A^2 m + (A^2 (l+r) - (l^2+r^2) - A 2W)/2 = 0
        const double c0 = .5 * (AA * (lo + hi) - lo * lo - hi * hi - A * x2), disc = AA * AA - 4 * c0;
        if (!(disc > 0)) ROOT_FAILS;
        m0 = .5 * (std::sqrt(disc) - AA);
        if (guess) { out.time = {(2 * m0 - lo - hi) / A + 2 * A + f - b, 0}; return DONE; }
        const dd aa = sqr(A), C0 = half(aa * (L + R) - L * L - R * R - X2 * A), F = (aa + m0) * m0 + C0;
        const double s = 2 * m0 + AA, off = bound * (AA * std::fabs(m0) + m0 * m0 + AA * (std::fabs(lo) + std::fabs(hi)) + lo * lo + hi * hi + A * (mag + std::fabs(x2)));
        if (!(s > 0) || off > 0x1p-57 * s * (2 * m0 - lo - hi + A * (2 * A + f - b))) ROOT_FAILS;
        const dd M = two_sum(m0, -F.h / s), H = div(M - L, A) + (-A), K = div(M - R, A) + (-A);
        if (H.h < 0 || K.h < 0) ROOT_FAILS;
        q = {A, A, H.h, K.h, 0}; slack = H.l + K.l; total = H + K + 4 * A;
    }
    if (kind < 0) {
        // Which stretch of levels: held below -yT and above yT, free between.
        bool held = !o.free;
        if (!held && from < -yT) { if (top <= -yT) held = true; else if (o.way(-yT) >= x2) held = true, top = -yT; else from = -yT; }
        if (!held && top > yT) { if (from >= yT) held = true; else if (o.way(yT) < x2) held = true, from = yT; else top = yT; }
        if (held) {  // (l+r+y^2)(A^2+e+y^2) + 2A y(2r+y^2) - A 2W = 0
            const double c2 = lo + hi, c1 = AA + e, cc = A * x2; double y = bracket ? from : top, s = 0;
            if (!newton(from, top, y, s, [&](double y, double &s) { const double t = y * y; s = 2 * y * (c1 + c2 + 2 * t) + 2 * A * (2 * hi + 3 * t); return (c2 + t) * (c1 + t) + 2 * A * y * (2 * hi + t) - cc; })) ROOT_FAILS;
            if (guess) { out.time = {2 * y + (e + y * y) / A + A + f - b, 0}; return DONE; }
            const dd t = sqr(y), aa = sqr(A), A2 = aa + E, F = (L + R + t) * (A2 + t) + (twice(R) + t) * two_prod(2 * A, y) - X2 * A;
            const double off = bound * ((std::fabs(lo) + std::fabs(hi) + t.h) * (c1 + t.h) + 2 * A * std::fabs(y) * (2 * std::fabs(hi) + t.h) + A * (mag + std::fabs(x2)));
            if (!(off <= 0x1p-57 * s * (2 * (y + A) + (e + y * y) / A - A + f - b))) ROOT_FAILS;
            const dd Y = two_sum(y, -F.h / s), H = div(E + Y * Y, A) + (-A);
            if (H.h < 0 || Y.h > A || Y.h < -f) ROOT_FAILS;
            q = {A, Y.h, H.h, 0, 0}; slack = 2 * Y.l + H.l; total = twice(Y) + H + 2 * A;
        } else {  // x = p + z: x^4 + 4(l+r) x^2 - 2 (2W) x - e^2 = 0
            const double c2 = 4 * (lo + hi), c1 = 2 * x2, c0 = e * e, xa = o.peak(from) + from, xb = o.peak(top) + top; double x = bracket ? xa : xb, s = 0;
            if (!newton(xa, xb, x, s, [&](double x, double &s) { const double t = x * x; s = (4 * t + 2 * c2) * x - c1; return (t + c2) * t - c1 * x - c0; })) ROOT_FAILS;
            if (guess) { out.time = {2 * x + f - b, 0}; return DONE; }
            const dd t = sqr(x), S = L + R, c = {4 * S.h, 4 * S.l}, F = (t + c) * t - twice(X2) * x - E * E;
            const double off = bound * ((t.h + 4 * (std::fabs(lo) + std::fabs(hi))) * t.h + 2 * (mag + std::fabs(x2)) * x + c0);
            if (!(off <= 0x1p-57 * s * (2 * x + f - b))) ROOT_FAILS;
            const dd XX = two_sum(x, -F.h / s), Q = div(E, XX), P = half(XX + Q), Z = half(XX - Q);
            if (P.h > A || P.h < b || Z.h < -f) ROOT_FAILS;
            const double z = (XX + (-P.h)).h;  // so that the sum keeps its accuracy where the two nearly cancel
            q = {P.h, z, 0, 0, 0}; total = twice(XX); slack = 2 * (XX + (-P.h) + (-z)).h;
        }
    }
    out.q = q, out.slack = slack, out.time = total + f + (-b), out.back = o.back, out.back_b = b, out.back_f = f;
    return DONE;
}

// Compares the target with the way of a level, with a bound on the rounding: how many times the bound it is away.
struct Judge {
    double size, room = 1e300;  // the least distance, as a share of the size of what was added
    double tol = 0, last = 0;  // what the end of a motion may miss of twice the way
    double operator()(const View &o, double y) {
        const double t = y * y; double p = o.A, h = 0; if (!o.free || std::fabs(y) > o.yT) h = (o.e + t) / o.A - o.A; else p = std::sqrt(o.e + t);
        const double m = o.hi + t, a = (m + o.lo) * (2 * p + h), b = (m + o.hi) * 2 * y;
        const double x = o.x2 - (a + b), all = size + (std::fabs(o.lo) + std::fabs(o.hi) + 2 * t + o.e) * (2 * (p + std::fabs(y)) + h);
        room = std::fmin(room, all > 0 ? std::fabs(x) / all : 0.); last = std::fabs(x);
        tol = 0x1p-46 * (std::fabs(o.lo) + std::fabs(o.hi) + std::fabs(o.lo + p * (p + h))) * (2 * (p + y) + h + o.f - o.b);
        return x;
    }
};
static inline double gap_of(const View &o) { const double g2 = o.b > 0 ? (sqr(o.b) - o.E).h : 0; return g2 > 0 ? std::sqrt(g2) : 0; }

// The first time after the level `from`, whose way does not reach the target, in the direction of the view o or, after a gap, in either.
template <bool guess = false> static inline int onward(const Joint &j, View &o, bool &down, double from, Judge &beyond, Found &out) {
    double to = -1; bool bracket = false;  // the levels between which the root is; bracket false: no upper end
    if (from < 0) {
        const double gap = gap_of(o); const bool lens = gap > 0 && from < -gap * (1 + 1e-10);
        const double q = o.crest(lens ? gap : 0, -from);
        if (q > 0) { if (beyond(o, -q) < 0) bracket = true, to = -q; else from = -q; }
        if (!bracket && lens) {
            if (beyond(o, -gap) < 0) bracket = true, to = -gap;
            else {
                from = gap;
                if (beyond(o, gap) < 0) { const bool was = o.back; const double f = o.f; down = !down; j.view(o, down); if (o.back == was) from = f; }
            }
        }
    }
    if (!guess && beyond.room < 0x1p-44) return WHY_TIE;
    const int why = finish<guess>(j, o, from, to, bracket, out); if (why) return why;
    out.down = down, out.room = beyond.room;
    return DONE;
}

// The least time of the joint.
template <bool guess = false> static inline int first(const Joint &j, Found &out) {
    View o; bool down = false; Judge beyond{j.size};
    if (!guess) {  // one ramp from a0 to af: nothing is shorter, and it is the answer if it ends at the target
        const bool d = j.a0 < j.af; const double b = std::fabs(j.a0 - j.af), s = d ? -1 : 1, p = s * j.a0, z = -s * j.af;
        const double l = d ? -j.ul.h : j.l.h, r = d ? -j.ur.h : j.r.h, m = l + p * p, pace = std::fabs(l) + std::fabs(r) + std::fabs(m), n = r + z * z;
        if (std::fabs(m - n) <= 0x1p-47 * pace) {
            const double x2 = d ? (j.even - j.odd).h : (j.even + j.odd).h, way = (m + l) * 2 * p + (n + r) * 2 * z;
            if (std::fabs(way - x2) <= 0x1p-46 * pace * b) {
                j.view(o, d); out.q = o.back ? Row{z, p, 0, 0, 0} : Row{p, z, 0, 0, 0};
                out.time = d ? two_sum(j.af, -j.a0) : two_sum(j.a0, -j.af), out.slack = 0;
                out.back = o.back, out.back_b = o.b, out.back_f = o.f, out.down = d, out.room = 0, out.first = out.time.h;
                return DONE;
            }
        }
    }
    j.view(o, down);
    const double gap = gap_of(o); double bias = std::fabs(o.e) < j.bias;
    if (o.b > 0 && std::fabs((sqr(o.b) - o.E).h) < j.bias) bias = 1;
    if (gap > 0 && std::fabs(o.f - gap) < 1e-10 * gap) return WHY_LENS;
    const bool lens = gap > 0 && o.f > gap;
    double ys = gap > 0 && !lens ? std::fmax(gap, -o.f) : -o.f;
    if (beyond(o, ys) < 0) {
        down = true; j.view(o, down);
        const double g = gap_of(o);
        if (!lens && g > 0 && o.f > g) return WHY_LENS;
        ys = lens || !(g > 0) ? -o.f : std::fmax(g, -o.f);
    }
    const double Ts = o.time(ys);
    if (!guess && !lens && beyond.last <= beyond.tol && beyond.room < 0x1p-32) {  // the first motion of all already ends at the target
        const double g = gap_of(o); const bool at = g > 0 && ys == g; dd Y = at ? root(sqr(o.b) - o.E) : dd{-o.f, 0}, H = {0, 0}, P;
        if (at) P = {o.b, 0}; else if (o.free && std::fabs(ys) <= o.yT) P = root(o.E + sqr(o.f)); else P = {o.A, 0}, H = div(o.E + sqr(o.f), o.A) + (-o.A);
        if (P.h < o.b || H.h < 0) return WHY_TIE;
        out.q = {P.h, Y.h, H.h, 0, 0}; out.time = twice(P + Y) + H + o.f + (-o.b); out.slack = 2 * (P.l + Y.l) + H.l;
        out.back = o.back, out.back_b = o.b, out.back_f = o.f, out.down = down, out.room = beyond.room, out.first = Ts;
        return DONE;
    }
    const int why = onward<guess>(j, o, down, ys, beyond, out); if (why || guess) return why;
    out.first = Ts;
    // Where a raise of the limits by 2^-42 could save 2^-10 of the time.
    if (j.moving && beyond.room < (bias ? 0x1p-14 : 0x1p-32) && out.time.h - Ts > 0x1p-12 * out.time.h) return WHY_TIE;
    return DONE;
}

// The rounded lengths, no longer than allowed, and the end of the motion of these very words.
static inline bool right(const Joint &j, const Found &g) {
    const Row &q = g.q; const double sum = g.time.h, b = g.back_b, f = g.back_f;
    View o; j.view(o, g.down);
    if (!(std::fabs(g.slack) <= 0x1.fp-53 * sum)) return false;
    const double m1 = o.lo + q.p * (q.p + q.h), m2 = o.hi + q.z * (q.z + q.k), pace = std::fabs(o.lo) + std::fabs(o.hi) + std::fabs(m1);
    const double way = (m1 + o.lo) * (2 * q.p + q.h) + (m2 + o.hi) * (2 * q.z + q.k) + (m1 + m2) * q.c;
    return std::fabs(m1 - m2) <= 0x1p-46 * pace && std::fabs(way - o.x2) <= 0x1p-45 * pace * (sum + std::fabs(b) + std::fabs(f)) && q.p >= b && q.z >= -f;
}

static inline int plan_one(const motion_input *in, motion_trajectory *out, double *time = nullptr) {
    Joint j; Found g;
    int why = prepare(in->control, in->current, in->target, in->limits, j); if (why) return why;
    why = first(j, g); if (why) return why;
    if (!(g.time.h < 6999.99 * j.J)) return g.time.h > 7000.01 * j.J ? REFUSED : WHY_LONG;
    if (!right(j, g)) return WHY_CHECK;
    Row q = g.q; if (g.back) q = {q.z, q.p, q.k, q.h, q.c};
    out->row = 3; out->flip = g.down;
    const double w[13] = {j.p0, j.v0, j.a0, j.pf, j.vf, j.af, j.J, 0, q.p, q.z, q.h, q.k, q.c};
    std::memcpy(out->words, w, sizeof w);
    out->lead = out->down = 0; for (auto &x : out->way) x = 0;
    if (time) *time = g.time.h / j.J;
    return DONE;
}
