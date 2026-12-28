#pragma once
#include <cmath>
#include <cstdint>
#include <cstring>
struct dd { double h, l; };
static inline dd two_sum(double a, double b) { double s = a + b, t = s - a; return {s, (a - (s - t)) + (b - t)}; }
static inline dd quick(double a, double b) { double s = a + b; return {s, b - (s - a)}; }
static inline dd two_prod(double a, double b) {
#ifdef __FMA__
    double p = a * b; return {p, __builtin_fma(a, b, -p)};
#else
    double p = a * b, t = 134217729.0 * a, ah = t - (t - a), al = a - ah; t = 134217729.0 * b; double bh = t - (t - b), bl = b - bh;
    return {p, ((ah * bh - p) + ah * bl + al * bh) + al * bl};
#endif
}
static inline dd operator-(dd a) { return {-a.h, -a.l}; }
// The accurate sum, so that the error is a share of the result's operands also with other signs.
static inline dd operator+(dd a, dd b) { dd s = two_sum(a.h, b.h), t = two_sum(a.l, b.l); s = quick(s.h, s.l + t.h); return quick(s.h, s.l + t.l); }
static inline dd operator+(dd a, double b) { dd s = two_sum(a.h, b); return quick(s.h, s.l + a.l); }
static inline dd operator-(dd a, dd b) { return a + (-b); }
static inline dd operator*(dd a, dd b) { dd p = two_prod(a.h, b.h); return quick(p.h, p.l + (a.h * b.l + a.l * b.h)); }
static inline dd operator*(dd a, double b) { dd p = two_prod(a.h, b); return quick(p.h, p.l + a.l * b); }
static inline dd half(dd a) { return {a.h * .5, a.l * .5}; }
static inline dd twice(dd a) { return {a.h * 2, a.l * 2}; }
static inline dd div(dd a, double b) { double q = a.h / b; dd r = a + (-two_prod(q, b)); return quick(q, r.h / b); }
static inline dd div(dd a, dd b) { double q = a.h / b.h; dd r = a - b * q; return quick(q, r.h / b.h); }
static inline dd sqr(double a) { return two_prod(a, a); }
static inline dd root(dd a) { if (a.h <= 0) return {0, 0}; double s = std::sqrt(a.h); dd r = a - sqr(s); return quick(s, r.h / (2 * s)); }
