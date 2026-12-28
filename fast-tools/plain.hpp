// Position control without a jerk limit: closed forms. Unproved prototype. Units: metres and seconds.
#pragma once
#include "group.hpp"
struct Plain { double v0, vf, V, A, d; dd half2, D2; double own; };  // half2 = (v0^2 + vf^2) / 2, D2 = A * d
struct Ramps { double T, w, t1, t2, t3; };  // v0 to the speed w, w for t2, then to vf
template <bool guess = false> static inline int plain_first(const motion_state &c, const motion_state &t, const motion_limits &m, Plain &j, dd &time, dd &peak, bool once) {
    const double A = m.a_max, V = m.v_max, v0 = c.v, vf = t.v;
    if (m.j_max != INFINITY || !range(A) || !range(V) || t.a != 0 || m.v_min != 0 || m.a_min != 0) return WHY_INPUT;
    if (!(std::fabs(v0) <= V) || !(std::fabs(vf) <= V) || !(std::fabs(c.p) < 1e60) || !(std::fabs(t.p) < 1e60)) return WHY_START;
    const dd d = once ? dd{t.p - c.p, 0} : two_sum(t.p, -c.p), q0 = sqr(v0), q1 = sqr(vf);
    j.v0 = v0, j.vf = vf, j.V = V, j.A = A, j.d = d.h; j.half2 = half(q0 + q1); j.D2 = d * A;
    if (guess) { const double r = .5 * (vf >= v0 ? q1.h - q0.h : q0.h - q1.h), s = j.D2.h >= r ? 1 : -1, g = std::fmax(0., j.half2.h + s * j.D2.h), VV = V * V;
        time = {((g >= VV ? 2 * V + (g - VV) / V : 2 * std::sqrt(g)) - s * (v0 + vf)) / A, 0}; return DONE; }
    // The direct ramp ends |vf^2 - v0^2| / 2A away, with the sign of vf - v0 times that of the sum.
    const dd ramp = half(vf >= v0 ? q1 - q0 : q0 - q1), off = j.D2 - ramp;
    const double size = std::fabs(j.D2.h) + q0.h + q1.h;
    if (std::fabs(off.h) <= 0x1p-90 * size) { if (off.h != 0) return WHY_TIE; peak = {vf, 0}; time = div(two_sum(std::fmax(v0, vf), -std::fmin(v0, vf)), A); return DONE; }
    // A target next to the end of the direct ramp, as near as the spec allows: the ramp, and nothing is shorter.
    if (v0 != vf && std::fabs(off.h) <= A * std::fmin(0x1p-50 * (std::fabs(c.p) + std::fabs(t.p)), 0x1p-11 * std::fabs(d.h))) { peak = {vf, 0}; time = div(two_sum(std::fmax(v0, vf), -std::fmin(v0, vf)), A); return DONE; }
    if ((v0 != 0) && (vf != 0) && std::fabs(off.h) < 0x1p-32 * size) return WHY_TIE;
    const double s = off.h > 0 ? 1 : -1; const dd g = j.half2 + (s > 0 ? j.D2 : -j.D2), VV = sqr(V);
    if (g.h >= VV.h) {  // a cruise: T = (2V - s(v0 + vf)) / A + (g - V^2) / (A V)
        const dd c = g - VV; if (c.h < 0) return WHY_TIE;
        const dd sum = two_sum(v0, vf); peak = {s * V, 0};
        time = div(div(c, V) + 2 * V + (s > 0 ? -sum : sum), A);
    } else { const dd w = root(g), sum = two_sum(v0, vf); peak = w * s; time = div(twice(w) + (s > 0 ? -sum : sum), A); }
    return time.h < 6999.9 ? DONE : WHY_LONG;
}
static inline int plan_plain(const motion_input *in, Ramps *out) {
    if (in->control != 0) return WHY_INPUT;
    Plain j; dd t, W; const int why = plain_first(in->current, in->target, in->limits, j, t, W, false); if (why) return why;
    const double w = W.h, t1 = std::fabs(div(W + (-j.v0), j.A).h), t3 = std::fabs(div(W + (-j.vf), j.A).h); double t2 = ((t + (-t1)) + (-t3)).h;
    if (std::fabs(w) < j.V) { if (std::fabs(t2) > 0x1p-51 * t.h) return WHY_CHECK; t2 = 0; } else t2 = std::fmax(0., t2);
    const double way = .5 * (j.v0 + w) * t1 + w * t2 + .5 * (w + j.vf) * t3;
    if (std::fabs(way - j.d) > 0x1p-50 * (std::fabs(j.v0) + std::fabs(w) + std::fabs(j.vf)) * t.h + 0x1p-49 * (std::fabs(in->current.p) + std::fabs(in->target.p))) return WHY_CHECK;
    *out = {t.h, w, t1, t2, t3}; return DONE;
}
static inline int plan_plain_group(const motion_joint *q, int n, Ramps *out) {
    Plain j[16]; dd t[16], w[16]; double T = 0;
    auto ceil = [](dd x, double &s) { const double unit = up(x.h) - x.h; s = x.h; if (x.l == 0) return true; if (std::fabs(x.l) < 0x1p-40 * unit) return false; if (x.l > 0) s = up(s); return true; };
    for (int i = 0; i < n; ++i) { const int why = q[i].control ? WHY_INPUT : plain_first<true>(q[i].current, q[i].target, q[i].limits, j[i], t[i], w[i], false); if (why) return why; T = std::fmax(T, t[i].h); }
    double own[16]; bool sure[16] = {};
    for (int i = 0; i < n; ++i) own[i] = t[i].h;
    for (bool more = true; more;) {
        more = false;
        for (int i = 0; i < n; ++i) if (!sure[i] && own[i] >= T * (1 - 1e-8)) {
            const int why = plain_first(q[i].current, q[i].target, q[i].limits, j[i], t[i], w[i], false); if (why) return why;
            if (!ceil(t[i], own[i])) return WHY_COVER;
            sure[i] = more = true;
        }
        T = 0; for (int i = 0; i < n; ++i) if (own[i] > T) T = own[i];
    }
    // Blocked: v0 and vf have one sign, and the joint can neither be so slow nor turn in that time.
    for (int turn = 0; turn <= n; ++turn) {
        bool again = false;
        for (int i = 0; i < n; ++i) {
            const Plain &k = j[i]; if (!(k.v0 * k.vf > 0)) continue;
            const double s = k.v0 > 0 ? -1 : 1; const dd g = k.half2 + (s > 0 ? k.D2 : -k.D2);  // the turning point's square
            if (g.h <= 0) { if (g.h > -0x1p-40 * k.half2.h) return WHY_TIE; continue; }
            const double low = std::fmin(std::fabs(k.v0), std::fabs(k.vf));
            const dd r = root(g); if (r.h >= low * (1 + 1e-12) || own[i] >= T) continue;  // its own time ends no gap
            const dd sum = two_sum(std::fabs(k.v0), std::fabs(k.vf)), a = div(sum + (-twice(r)), k.A), b = div(sum + twice(r), k.A);
            if (T > a.h * (1 - 1e-12) && T < b.h) {
                if (T < a.h * (1 + 1e-12)) return WHY_TIE;
                if (!ceil(b, T)) return WHY_COVER; own[i] = T; again = true;
            }
        }
        if (!again) break;
    }
    if (!(T < 6999.9)) return WHY_LONG;
    for (int i = 0; i < n; ++i) {
        // v0 to c, c for the rest, c to vf, with the full acceleration: the way grows with c.
        const Plain &k = j[i]; const double A = k.A, a = std::fmin(k.v0, k.vf), b = std::fmax(k.v0, k.vf), iA = 1 / A, TT = T;
        // Between a and b the way is linear in c; past b it is b-side: w^2 - (A T + v0 + vf) w + A d + half2 = 0.
        double c; const double mid = A * TT - (b - a);
        if (own[i] >= T && std::fabs(mid) <= 0x1p-50 * A * TT + 0x1p-51 * (std::fabs(a) + std::fabs(b)) && a != b) {  // the direct ramp
            const double t1 = 0, way = .5 * (a + b) * TT; if (std::fabs(way - k.d) > 0x1p-48 * (std::fabs(a) + std::fabs(b)) * TT + 0x1p-49 * (std::fabs(q[i].current.p) + std::fabs(q[i].target.p))) return WHY_CHECK;
            out[i] = {T, k.vf, TT, t1, 0}; continue;
        }
        const dd dA = k.D2, lin = dA + (-half(sqr(b) - sqr(a)));  // way(c) A = c (A T - b + a) + (b^2 - a^2)/2 for a <= c <= b
        const double c0 = mid > 0 ? lin.h / mid : 0;
        if (mid > 0 && c0 >= a && c0 <= b) c = c0;
        else {
            const double s = mid <= 0 ? (lin.h >= 0 ? 1 : -1) : c0 > b ? 1 : -1;  // in the direction s: x = s c, x^2 - B x + (s A d + half2) = 0
            const double b1 = A * TT + s * (k.v0 + k.vf), c1 = k.half2.h + s * dA.h, d1 = b1 * b1 - 4 * c1;
            if (d1 > 0x1p-3 * b1 * b1 && b1 > 0 && std::fabs(s * (k.v0 + k.vf)) < .75 * A * TT && std::fabs(c1) > .125 * (k.half2.h + std::fabs(dA.h))) c = s * 2 * c1 / (b1 + std::sqrt(d1));
            else {
            const dd B = two_prod(A, TT) + two_sum(s * k.v0, s * k.vf), C = k.half2 + (s > 0 ? dA : -dA);
            dd D = B * B - twice(twice(C)); 
            if (D.h < 0) { if (D.h < -0x1p-40 * (B.h * B.h)) return WHY_BLOCKED; D = {0, 0}; }
            const dd R = root(D); const double x = B.h > 0 ? 2 * div(C, B + R).h : .5 * (B - R).h;
            c = s * x;
            }
        }
        if (std::fabs(c) > k.V) { if (std::fabs(c) > k.V * (1 + 0x1p-45)) return WHY_CHECK; c = c > 0 ? k.V : -k.V; }
        const double t1 = std::fabs(c - k.v0) * iA, t3 = std::fabs(c - k.vf) * iA; double t2 = TT - t1 - t3;
        if (t2 < 0) { if (t2 < -0x1p-46 * TT) return WHY_CHECK; t2 = 0; }
        const double change = std::fmax(std::fabs(c - k.v0), std::fabs(c - k.vf));
        const double way = .5 * (k.v0 + c) * t1 + c * t2 + .5 * (c + k.vf) * t3;
        if (std::fabs(way - k.d) > 0x1p-48 * (change + std::fabs(k.v0) + std::fabs(k.vf)) * TT + (own[i] >= T ? 0x1p-49 * (std::fabs(q[i].current.p) + std::fabs(q[i].target.p)) : 0)) return WHY_CHECK;
        out[i] = {T, c, t1, t2, t3};
    }
    return DONE;
}
