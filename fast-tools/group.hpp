// Several joints in position control that arrive together: the least times once, then one mix of two motions for each joint.
#pragma once
#include "one.hpp"
static inline double up(double x) { uint64_t w = bits(x) + 1; std::memcpy(&x, &w, 8); return x; }
// A row of the time S (times J): twice the way, and the level. fit: 1 if there is such a motion, 0 if not, -1 if unsure.
struct Fixed { Row q; double way, level, m, wide; int fit; };
struct Move { double T, cap, M; Row low, high; uint32_t apart, kinds; };  // low is of the mirrored joint

static inline Fixed fixed(double S, double l, double r, double b, double f, double P, double V) {
    Fixed x; x.fit = 1; const double sum = S + b - f, e = r - l, PS = P * sum;
    x.wide = 0;
    double p, z, h = 0, k = 0, c = 0;
    const double a = e / sum; p = .25 * sum + a; z = .25 * sum - a;
    const double slim = 0x1p-46 * (PS + std::fabs(l) + std::fabs(r) + P * P);
    if (!(sum > 0) || PS - std::fabs(e) < slim) { x.fit = !(sum > 0) || PS - std::fabs(e) < -slim ? 0 : -1; x.way = 0; x.level = -f; return x; }
    if (p > P || z > P) {
        h = (e + PS - 4 * P * P) / (2 * P), k = (PS - e - 4 * P * P) / (2 * P);  // both held, if both are positive
        if (h > 0 && k > 0) p = z = P;
        else if (h > k) z = std::sqrt(PS - e) - P, p = P, h = std::fmax(0., sum - 2 * (z + P)), k = 0;
        else p = std::sqrt(PS + e) - P, z = P, k = std::fmax(0., sum - 2 * (p + P)), h = 0;
    }
    const double lower = 0x1p-46 * (sum + P + std::fabs(b) + std::fabs(f));
    x.level = z;
    if (p < b + lower || z < -f + lower) {
        x.fit = p < b - lower || z < -f - lower ? 0 : -1;
        if (x.fit < 0 && b == 0 && f == 0 && (p < 0 || z < 0)) { x.fit = 0; }
        x.way = 0; return x;
    }
    double m = l + p * (p + h);
    if (p > 0 && z > 0 && m > V) {
        const double g = V - l, i = V - r, PP = P * P;
        if (g > PP) p = P, h = g / P - P; else p = std::sqrt(std::fmax(g, 0.)), h = 0;
        if (i > PP) z = P, k = i / P - P; else z = std::sqrt(std::fmax(i, 0.)), k = 0;
        c = sum - 2 * (p + z) - h - k; m = V; x.level = P;
        if (c < 0 && c > -0x1p-47 * sum) { if (h > 0) h = std::fmax(0., h + c); else p += c; c = 0; }  // the rounding of the time
        if (p < b || z < -f || c < 0) { x.fit = -1; x.way = 0; return x; }
    }
    x.way = (m + l) * (2 * p + h) + (m + r) * (2 * z + k) + 2 * m * c;
    x.wide = (std::fabs(m) + std::fabs(l)) * (2 * std::fabs(p) + h) + (std::fabs(m) + std::fabs(r)) * (2 * std::fabs(z) + k) + 2 * std::fabs(m) * c;
    x.q = {p, z, h, k, c}; x.m = m;
    return x;
}
// Both rows of a problem in the time S for the way W2 (twice): 1 mixed, 0 surely not, -1 unsure; side: which one fails.
struct Mix { Fixed lo, hi; double M; int side; };
static inline int mix(double S, double l, double r, double ul, double ur, double b, double f, double x2, double y2, double P, double V, double allow, bool ends, Mix &m) {
    m.hi = fixed(S, l, r, b, f, P, V);
    m.side = 2; if (m.hi.fit != 1) return m.hi.fit;
    m.lo = fixed(S, -ul, -ur, -b, -f, P, V);
    if (m.lo.fit != 1) return m.lo.fit;
    // Above: hi.way - x2 >= 0; below: lo.way - y2 >= 0, where x2 and y2 are twice the way in the two directions.
    const double A = m.hi.way - x2, B = m.lo.way - y2, off = 0x1p-48 * (m.hi.wide + m.lo.wide + std::fabs(x2) + std::fabs(y2));
    if (A < off || B < off) {
        m.side = A < B ? 0 : 1; const double c = A < B ? A : B;
        if (!(ends && c > -allow)) return c < -off ? 0 : -1;
        m.M = A < B ? 1 : 0; return 1;
    }
    m.M = B / (A + B); return 1;
}

// The first time after a blocked one at which the joint arrives again, from the level `from` of the direction `down` on.
static inline int later(const Joint &j, bool down, double from, Found &out) {
    View o; j.view(o, down); Judge beyond{j.size};
    const int why = onward(j, o, down, from, beyond, out); out.first = 0; return why;
}

template <int MAX = 16> static inline int plan_group(const motion_joint *q, int n, Move *out, int *blocked = nullptr) {
    Joint j[MAX]; Found g[MAX]; double own[MAX], T = 0;
    // The time in seconds, rounded up; false where a binary64 number is too near to tell.
    auto ceil = [](dd t, double J, double &s) {
        const dd x = div(t, J); s = x.h; const double unit = up(x.h) - x.h;
        if (x.l == 0 && t.l == 0) { const dd y = two_prod(s, J); if (y.h == t.h && y.l == 0) return true; }
        if (std::fabs(x.l) < 0x1p-40 * unit) return false;
        if (x.l > 0) s = up(x.h);
        return true;
    };
    // Guesses say which joint takes longest. Its least time is certified; the others only have to arrive in that time.
    for (int i = 0; i < n; ++i) {
        int why = prepare(q[i].control, q[i].current, q[i].target, q[i].limits, j[i], true); if (why) return why;
        why = first<true>(j[i], g[i]); if (why) return why;
        own[i] = g[i].time.h / j[i].J;
        if (own[i] > T) T = own[i];
    }
    for (bool sure[MAX] = {}, more = true; more;) {
        more = false;
        for (int i = 0; i < n; ++i) if (!sure[i] && own[i] > T * (1 - 1e-8)) {
            const int why = first(j[i], g[i]); if (why) return why;
            if (!ceil(g[i].time, j[i].J, own[i])) return WHY_COVER;
            sure[i] = more = true;
        }
        T = 0; for (int i = 0; i < n; ++i) if (own[i] > T) T = own[i];
    }
    for (int turns = 0;; ++turns) {
        if (turns > 3 * n) return WHY_BLOCKED;
        if (!(T < 6999)) return WHY_LONG;
        bool again = false;
        for (int i = 0; i < n && !again; ++i) {
            const Joint &k = j[i]; const double S = T * k.J, iS = 1 / S, b = k.a0, f = k.af, D2 = 2 * (k.pf - k.p0) * k.J * k.J;
            const bool ends = own[i] == T;
            Mix m; Move &o = out[i]; o.T = T; const double V = k.vjj.h;
            const double l = k.l.h, r = k.r.h, ul = k.ul.h, ur = k.ur.h;
            int fit = 0; double P = 0; bool apart = false;
            if (b != 0 || f != 0) {  // the middle: the end accelerations are taken away at the full jerk
                const double B = std::fabs(b), F = std::fabs(f), S2 = S - B - F;
                if (S2 > 0x1p-20 * S) {
                    const double s = b > 0 ? ul : l, w = f > 0 ? r : ur;  // the speeds without the accelerations
                    const double way = D2 - 2 * (k.v0 * k.J * B + b * B * B * (1. / 3)) - 2 * (k.vf * k.J * F - f * F * F * (1. / 3));
                    const double i2 = 1 / S2, need = std::fmax(std::fabs(w - s) * i2, 2 * std::fabs(way - (s + w) * S2) * i2 * i2);
                    P = std::fmin(k.A, 2 * need);
                    if (P > 0x1p-300) for (;; P = std::fmin(k.A, 2 * P)) {
                        fit = mix(S2, s, w, s, w, 0, 0, way, -way, P, V, 0x1p-45 * S2 * std::fmin(P * S2, V), ends, m);
                        if (fit || P == k.A) break;
                    }
                    // Where it is too near to tell whether a middle arrives, the whole motion is the answer. Today's contract forbids that.
                    apart = fit == 1;
                }
            }
            if (!apart) {
                const double x2 = (k.even + k.odd).h, y2 = (k.even - k.odd).h;
                const double need = std::fmax(std::fabs(k.vf - k.v0) * k.J * iS, 2 * std::fabs(D2 - (k.v0 + k.vf) * k.J * S) * iS * iS), low = std::fmax(std::fabs(b), std::fabs(f));
                P = std::fmin(k.A, std::fmax(2 * need, low));
                if (P < 0x1p-300) {  // it stands
                    if (l == 0 && r == 0 && D2 == 0) { o.cap = 0; o.M = 0; o.low = o.high = {0, 0, 0, 0, S}; o.apart = o.kinds = 0; continue; }
                    return WHY_TIE;
                }
                for (;; P = std::fmin(k.A, 2 * P)) {
                    const double allow = 0x1p-45 * S * std::fmin(P * S, V);
                    fit = mix(S, l, r, ul, ur, b, f, x2, y2, P, V, allow, ends, m);
                    if (fit == 1 || P == k.A) break;
                }
                if (fit < 0 && ends) {  // its own fastest motion: the row that the time came from
                    const Row &w = g[i].q; Row t = g[i].back ? Row{w.z, w.p, w.k, w.h, w.c} : w;
                    const double L = g[i].down ? -ul : l, R = g[i].down ? -ur : r, X = g[i].down ? y2 : x2, m1 = L + t.p * (t.p + t.h), m2 = R + t.z * (t.z + t.k), len = 2 * (t.p + std::fabs(t.z)) + t.h + t.k + t.c;
                    const double way = (m1 + L) * (2 * t.p + t.h) + (m2 + R) * (2 * t.z + t.k) + (m1 + m2) * t.c, big = std::fabs(L) + std::fabs(R) + std::fabs(m1);
                    if (!(std::fabs(m1 - m2) + 0x1p-51 * big <= 0x1p-43 * std::fmin(P * S, V)) || !(std::fabs(way - X) + 0x1p-50 * big * len <= 2 * S * std::fmin(0x1p-42 * P * S + 0x1p-50 * (std::fabs(l) + std::fabs(r)), 0x1p-42 * V))) return WHY_CHECK;
                    o.cap = P; o.apart = 0; o.kinds = 2; o.M = g[i].down ? 0 : 1; o.low = o.high = t; continue;
                }
                if (fit < 0) return WHY_TIE;
                if (!fit) {
                    if (ends) return WHY_BLOCKED;
                    // Blocked: where the joint arrives again.
                    if (blocked) ++*blocked;
#ifdef TRACE
                    printf("  at %.17g joint %d blocked, side %d level hi %.6g lo %.6g\n", T, i, m.side, m.hi.level, m.lo.level);
#endif
                    int why; double s;
                    if (m.side == 2) {
                        // Between the levels -g and g: at the end of the gap, in the direction that arrives first.
                        View w; const bool d = b < 0; k.view(w, d);
                        double gap2 = w.b > 0 ? (sqr(w.b) - w.E).h : -1; bool dd2 = d;
                        if (!(gap2 > 0)) { dd2 = !d; k.view(w, dd2); gap2 = w.b > 0 ? (sqr(w.b) - w.E).h : -1; }
                        if (!(gap2 > 0)) return WHY_BLOCKED;
                        const double y = std::sqrt(gap2), x = w.x2 - w.way(y);
                        if (std::fabs(x) < 0x1p-44 * k.size) return WHY_TIE;
                        if (x < 0) { dd2 = !dd2; }
                        // The other direction ends its gap at its own level of the same time.
                        View z; k.view(z, dd2); const double from = x < 0 && z.back == w.back ? w.f : y;
                        why = later(k, dd2, from, g[i]);
                        if (why) return why;
                        if (g[i].time.h < S) return WHY_BLOCKED;
                    } else {
                        const Fixed &z = m.side == 0 ? m.hi : m.lo; const bool d = m.side == 1;
                        View w; k.view(w, d);
                        const double at = z.q.c > 0 || (z.q.h > 0 && z.q.k > 0) ? 2 * P : w.back ? z.q.p : z.q.z;  // both held: past the level A
                        why = later(k, d, at, g[i]); if (why) return why;
                        if (g[i].time.h < S) return WHY_BLOCKED;
                    }
                    if (!ceil(g[i].time, k.J, s)) return WHY_COVER;
                    if (!(s > T)) return WHY_BLOCKED;
#ifdef TRACE
                    printf("    next %.17g\n", s);
#endif
                    T = own[i] = s; again = true; break;
                }
            }
            // The one check of the answer: the speeds at the end of both rows. The way is met by the weight.
            const double S2 = apart ? S - std::fabs(b) - std::fabs(f) : S;
            const double s = apart ? (b > 0 ? ul : l) : l, w = apart ? (f > 0 ? r : ur) : r, sm = apart ? -s : -ul, wm = apart ? -w : -ur, may = 0x1p-43 * std::fmin(P * S2, V) - 0x1p-51 * (std::fabs(s) + std::fabs(w));  // the allowance less the rounding of the speeds
            const Row &h = m.hi.q, &c = m.lo.q;
#ifdef DEBUG
            if (!(std::fabs(s + h.p * (h.p + h.h) - w - h.z * (h.z + h.k)) <= may) || !(std::fabs(sm + c.p * (c.p + c.h) - wm - c.z * (c.z + c.k)) <= may)) { static int n; if (n++ < 6)
                printf("joint %d ends %d apart %d fit %d P %.6g A %.6g S2 %.6g V %.6g s %.6g w %.6g M %.3g high %.6g %.6g %.6g %.6g %.6g (%.3g) low %.6g %.6g %.6g %.6g %.6g (%.3g) may %.3g\n", i, ends, apart, fit, P, k.A, S2, V, s, w, m.M, h.p, h.z, h.h, h.k, h.c, s + h.p * (h.p + h.h) - w - h.z * (h.z + h.k), c.p, c.z, c.h, c.k, c.c, sm + c.p * (c.p + c.h) - wm - c.z * (c.z + c.k), may); }
#endif
            if (!(std::fabs(s + h.p * (h.p + h.h) - w - h.z * (h.z + h.k)) <= may) || !(std::fabs(sm + c.p * (c.p + c.h) - wm - c.z * (c.z + c.k)) <= may)) return WHY_CHECK;
            if (!(0x1p-50 * (m.hi.wide + m.lo.wide) <= 2 * S2 * std::fmin(0x1p-42 * P * S2 + 0x1p-50 * (std::fabs(s) + std::fabs(w)), 0x1p-42 * V))) return WHY_CHECK;
            o.cap = P; o.M = m.M; o.low = c; o.high = h; o.apart = apart; o.kinds = 0;
        }
        if (!again) return DONE;
    }
}
