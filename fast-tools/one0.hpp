// One joint in position control with a jerk limit: an answer from doubles, and a check that it is right. Unproved prototype.
// Units: the jerk limit is 1, speeds are v*j, distances d*j*j, times t*j (all in units of the acceleration).
#pragma once
#include <xmmintrin.h>
#include "dd.hpp"
#include "motion.h"
enum { DONE = 0, WHY_INPUT, WHY_LIMIT, WHY_START, WHY_LENS, WHY_CREST, WHY_TIE, WHY_ROOT, WHY_LONG, WHY_CHECK, WHYS };
static const char *why_name[] = {"done", "input", "limit", "start", "lens", "crest", "tie", "root", "long", "check"};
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
    double crest(double end) const {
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


static inline uint64_t bits(double x) { uint64_t w; std::memcpy(&w, &x, 8); return w; }
static inline bool range(double x) { return x >= 1e-6 && x < 1e9; }

static inline int plan_one(const motion_input *in, motion_trajectory *out, double *time = nullptr) {
    const double A = in->limits.a_max, V = in->limits.v_max, J = in->limits.j_max;
    if (in->control != 0 || !range(A) || !range(V) || !range(J) || in->limits.v_min != 0 || in->limits.a_min != 0) return WHY_INPUT;
    const double p0 = in->current.p, pf = in->target.p, v0 = in->current.v, vf = in->target.v, a0 = in->current.a, af = in->target.a;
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
    const dd vjj = two_prod(V, J), JJ = two_prod(J, J), d = two_sum(pf, -p0), D = d * JJ;
    // Upwards: l, r, 2W; the mirrored joint has all signs changed, so r and l change places.
    // W = D + l a0 - r af + (a0^3 - af^3)/6 = D + u a0 - w af + (af^3 - a0^3)/3
    const dd l = u - half(q0), r = w - half(q1);
    const dd ul = u + half(q0), ur = w + half(q1);
    const dd third = {0x1.5555555555555p-1, 0x1.5555555555555p-55};  // 2/3
    const dd odd = twice(D) + (q1 * af - q0 * a0) * third, even = twice(u * a0 - w * af);
    const double mag = 2 * std::fabs(D.h) + 2 * (std::fabs(u.h * a0) + std::fabs(w.h * af)) + h0 * std::fabs(a0) + h1 * std::fabs(af);
    // The first motion of all, and whether the target is beyond it.
    View o; bool down = false;
    auto view = [&](bool d) { down = d; if (!d) o.set(l, r, even + odd, a0, af, A); else o.set(-ul, -ur, even - odd, -a0, -af, A); };
    double gap = 0, ys = 0, Ts = 0, room = 1e300, bias = 0;  // bias: how much a level at the start moves with a rounding of the states
    double size = mag + (std::fabs(u.h) + std::fabs(w.h) + h0 + h1) * (std::fabs(a0) + std::fabs(af));
    // The sign of what the target lies beyond, with room for the rounding.
    auto beyond = [&](double way) { const double x = o.x2 - way, t = std::fabs(x); if (t < room) room = t; return x; };
    view(false);
    {
        const double g2 = o.b > 0 ? (sqr(o.b) - o.E).h : 0;
        const double near = 0x1p-36 * (q0.h + q1.h + std::fabs(u.h - w.h));
        if (std::fabs(o.e) < near || (o.b > 0 && std::fabs(g2) < near)) bias = 1;
        gap = g2 > 0 ? std::sqrt(g2) : 0;
        if (gap > 0 && std::fabs(o.f - gap) < 1e-10 * gap) return WHY_LENS;
    }
    bool lens = gap > 0 && o.f > gap;
    double from = 0, to = -1;  // the levels between which the root is; to < from: no upper end
    bool bracket = false;
    ys = gap > 0 && !lens ? std::fmax(gap, -o.f) : -o.f;
    if (gap > 0 && !lens && -o.f > gap) ys = -o.f;
    if (beyond(o.way(ys)) < 0) {
        view(true);
        const double g2 = o.b > 0 ? (sqr(o.b) - o.E).h : 0; const double g = g2 > 0 ? std::sqrt(g2) : 0;
        if (!lens && g > 0 && o.f > g) return WHY_LENS;
        ys = lens || !(g > 0) ? -o.f : std::fmax(g, -o.f);
    }
    Ts = o.time(ys); from = ys;
    if (ys < 0) {
        const double end = lens ? gap : 0, q = o.crest(end);
        if (q > 0) { if (beyond(o.way(-q)) < 0) bracket = true, to = -q; else from = -q; }
        if (!bracket && lens) {
            if (beyond(o.way(-gap)) < 0) bracket = true, to = -gap;
            else {
                if (beyond(o.way(gap)) < 0) view(true);
                from = gap;
            }
        }
    }
    const double lo = o.lo, hi = o.hi, e = o.e, AA = o.AA, x2 = o.x2, b = o.b, f = o.f, yT = o.yT; const dd &L = o.L, &R = o.R, &X2 = o.X2, &E = o.E; const bool back = o.back;
    if (room < 0x1p-44 * size) return WHY_TIE;
    Row q; double sum, slack;  // sum of the lengths, and the rounding error of the words as lengths
    const double bound = 0x1p-96;
    int kind = -1; double top = to, m0 = 0;
    if (!bracket) {
        const double g1 = vj - lo, g2 = vj - hi;
        double pv, hv, zv, kv;
        if (g1 <= AA) pv = std::sqrt(g1), hv = 0; else pv = A, hv = g1 / A - A;
        if (g2 <= AA) zv = std::sqrt(g2), kv = 0; else zv = A, kv = g2 / A - A;
        if (x2 >= (vj + lo) * (2 * pv + hv) + (vj + hi) * (2 * zv + kv)) kind = 0;
        else if (kv > 0 && x2 >= o.way(A)) kind = 1;
        else top = zv;
        if (kind == 0) {  // a cruise
            const dd G1 = vjj - L, G2 = vjj - R;
            dd P, H, Z, K;
            if (g1 <= AA) P = root(G1), H = {0, 0}; else P = {A, 0}, H = div(G1, A) + (-A);
            if (g2 <= AA) Z = root(G2), K = {0, 0}; else Z = {A, 0}, K = div(G2, A) + (-A);
            const dd C = div(X2 - (vjj + L) * (twice(P) + H) - (vjj + R) * (twice(Z) + K), twice(vjj));
            if (C.h < 0) return WHY_ROOT;
            q = {P.h, Z.h, H.h, K.h, C.h};
            slack = 2 * (P.l + Z.l) + H.l + K.l + C.l;
        }
    }
    if (kind == 1) {  // both held: m^2 + A^2 m + (A^2 (l+r) - (l^2+r^2) - A 2W)/2 = 0
        const double c0 = .5 * (AA * (lo + hi) - lo * lo - hi * hi - A * x2), disc = AA * AA - 4 * c0;
        if (!(disc > 0)) return WHY_ROOT;
        m0 = .5 * (std::sqrt(disc) - AA);
        const dd aa = sqr(A), C0 = half(aa * (L + R) - L * L - R * R - X2 * A), F = (aa + m0) * m0 + C0;
        const double s = 2 * m0 + AA, off = bound * (AA * std::fabs(m0) + m0 * m0 + AA * (std::fabs(lo) + std::fabs(hi)) + lo * lo + hi * hi + A * (mag + std::fabs(x2)));
        if (!(s > 0) || off > 0x1p-57 * s * AA) return WHY_ROOT;
        const dd M = two_sum(m0, -F.h / s), H = div(M - L, A) + (-A), K = div(M - R, A) + (-A);
        if (H.h < 0 || K.h < 0) return WHY_ROOT;
        q = {A, A, H.h, K.h, 0}; slack = H.l + K.l;
    }
    if (kind < 0) {
        // Which stretch of levels: held below -yT and above yT, free between.
        bool held = !o.free;
        if (!held && from < -yT) { if (top <= -yT) held = true; else if (o.way(-yT) >= x2) held = true, top = -yT; else from = -yT; }
        if (!held && top > yT) { if (from >= yT) held = true; else if (o.way(yT) < x2) held = true, from = yT; else top = yT; }
        if (held) {  // (l+r+y^2)(A^2+e+y^2) + 2A y(2r+y^2) - A 2W = 0
            const double c2 = lo + hi, c1 = AA + e, cc = A * x2; double y = bracket ? from : top, s = 0;
            if (!newton(from, top, y, s, [&](double y, double &s) { const double t = y * y; s = 2 * y * (c1 + c2 + 2 * t) + 2 * A * (2 * hi + 3 * t); return (c2 + t) * (c1 + t) + 2 * A * y * (2 * hi + t) - cc; })) return WHY_ROOT;
            const dd t = sqr(y), aa = sqr(A), A2 = aa + E, F = (L + R + t) * (A2 + t) + (twice(R) + t) * two_prod(2 * A, y) - X2 * A;
            const double off = bound * ((std::fabs(lo) + std::fabs(hi) + t.h) * (c1 + t.h) + 2 * A * std::fabs(y) * (2 * std::fabs(hi) + t.h) + A * (mag + std::fabs(x2)));
            if (!(off <= 0x1p-57 * s * std::fabs(y))) return WHY_ROOT;
            const dd Y = two_sum(y, -F.h / s), H = div(E + Y * Y, A) + (-A);
            if (H.h < 0 || Y.h > A || Y.h < -f) return WHY_ROOT;
            q = {A, Y.h, H.h, 0, 0}; slack = 2 * Y.l + H.l;
        } else {  // x = p + z: x^4 + 4(l+r) x^2 - 2 (2W) x - e^2 = 0
            const double c2 = 4 * (lo + hi), c1 = 2 * x2, c0 = e * e, xa = o.peak(from) + from, xb = o.peak(top) + top; double x = bracket ? xa : xb, s = 0;
            if (!newton(xa, xb, x, s, [&](double x, double &s) { const double t = x * x; s = (4 * t + 2 * c2) * x - c1; return (t + c2) * t - c1 * x - c0; })) return WHY_ROOT;
            const dd t = sqr(x), S = L + R, c = {4 * S.h, 4 * S.l}, F = (t + c) * t - twice(X2) * x - E * E;
            const double off = bound * ((t.h + 4 * (std::fabs(lo) + std::fabs(hi))) * t.h + 2 * (mag + std::fabs(x2)) * x + c0);
            if (!(off <= 0x1p-57 * s * x)) return WHY_ROOT;
            const dd XX = two_sum(x, -F.h / s), Q = div(E, XX), P = half(XX + Q), Z = half(XX - Q);
            if (P.h > A || P.h < b || Z.h < -f) return WHY_ROOT;
            q = {P.h, Z.h, 0, 0, 0}; slack = 2 * (P.l + Z.l);
        }
    }
    sum = 2 * (q.p + q.z) + q.h + q.k + q.c + f - b;
    if (!(sum < 6999.99 * J)) return WHY_LONG;
    if (!(-slack <= 0x1.fp-53 * sum)) return WHY_CHECK;  // within 2u of the least time
    // A raise of the limits by 2^-42 cannot save 2^-10: the furthest distance is convex in the time.
    if ((u.h != 0 || a0 != 0) && (w.h != 0 || af != 0) && room < (bias ? 0x1p-14 : 0x1p-32) * size && sum - Ts > 0x1p-12 * sum) return WHY_TIE;
    {   // The end of the motion of these very words.
        const double m1 = lo + q.p * (q.p + q.h), m2 = hi + q.z * (q.z + q.k), pace = std::fabs(lo) + std::fabs(hi) + std::fabs(m1);
        const double way = (m1 + lo) * (2 * q.p + q.h) + (m2 + hi) * (2 * q.z + q.k) + (m1 + m2) * q.c;
        if (!(std::fabs(m1 - m2) <= 0x1p-46 * pace) || !(std::fabs(way - x2) <= 0x1p-45 * pace * (sum + std::fabs(b) + std::fabs(f))) || !(q.p >= b && q.z >= -f)) return WHY_CHECK;
    }
    if (back) q = {q.z, q.p, q.k, q.h, q.c};
    out->row = 3; out->flip = down;
    out->words[0] = bits(p0); out->words[1] = bits(v0); out->words[2] = bits(a0); out->words[3] = bits(pf); out->words[4] = bits(vf); out->words[5] = bits(af);
    out->words[6] = bits(J); out->words[7] = 0; out->words[8] = bits(q.p); out->words[9] = bits(q.z); out->words[10] = bits(q.h); out->words[11] = bits(q.k); out->words[12] = bits(q.c);
    out->lead = out->down = 0; for (auto &x : out->way) x = 0;
    if (time) *time = sum / J;
    return DONE;
}
