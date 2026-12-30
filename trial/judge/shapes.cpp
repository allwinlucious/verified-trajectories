// shapes COUNT SEED: how the furthest way changes with the duration. For random speeds, accelerations and limits per direction it is computed in 113 bits at
// 600 durations. After the times in which the speed cannot be gained no way may rise and then fall, or a direction could open twice there. Before them
// the way may rise once, fall and rise again.
#include <quadmath.h>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <random>
typedef __float128 Q;
struct S { bool gained; Q way; };
static S at(Q u, Q b, Q w, Q f, Q V, Q A, Q B, Q T) {  // the jerk limit is 1
    const Q x0 = u - b * b / 2, x1 = w - f * f / 2, t = T + b - f, D = x1 - x0; if (!(t > 0)) return {false, 0};
    Q p = A, z = B, x = ((t - A - B) * B + D) * A / (A + B), t1;
    if (x >= A * A && x - D >= B * B) t1 = x / A + A; else {
        p = (t / 2 + 2 * D / t) / 2, z = (t / 2 - 2 * D / t) / 2;
        if (p > A || z > B) { const Q first = sqrtq(fmaxq(B * t + D, 0)) - B, last = sqrtq(fmaxq(A * t - D, 0)) - A; if (p > A && last <= B) p = A, z = last; else if (first <= A) z = B, p = first; else p = A, z = B; }
        if (p < b || z < -f) return {false, 0};
        if (p < A) x = p * p, t1 = 2 * p; else x = D + z * z, t1 = t - 2 * z;
    }
    Q s = x0 + x, way;
    if (s > V && p > 0 && z > 0) { auto tau = [](Q y, Q a) { return y >= a * a ? y / a + a : 2 * sqrtq(fmaxq(y, 0)); }; way = V * t - ((V - x0) * tau(V - x0, A) + (V - x1) * tau(V - x1, B)) / 2; }
    else way = (x0 + s) / 2 * t1 + (s + x1) / 2 * (t - t1);
    return {true, way};
}
int main(int, char **a) {
    std::mt19937_64 r(atol(a[2])); auto in = [&](double l, double h) { return l + (h - l) * ((r() >> 11) * 0x1p-53); };
    long asked = 0, gaps = 0, twice = 0, more = 0, before = 0; 
    for (long i = atol(a[1]); i > 0; --i) {
        const double A = std::pow(10, in(-1.5, 1)), B = r() % 3 ? A * std::pow(10, in(-1.5, 1.5)) : A, V = std::pow(10, in(-2, 2)), low = r() % 3 ? V * std::pow(10, in(-1.5, 1.5)) : V;
        double b = in(-B, A), f = in(-B, A), u, w; const int k = r() % 4; if (k == 0) f = b * in(.5, 1.5); if (k == 1) b = r() & 1 ? A : -B; if (k == 2) f = r() & 1 ? A : -B; if (f > A || f < -B) continue;
        u = in(-low, V), w = r() % 2 ? u + (f * std::fabs(f) - b * std::fabs(b)) / 2 * (1 + in(-1, 1) * std::pow(10, in(-6, 0))) : in(-low, V); if (r() % 4 == 0) u = V - b * std::fabs(b) / 2;
        const double su = u + b * std::fabs(b) / 2, sw = w - f * std::fabs(f) / 2; if (std::fmax(std::fmax(u, w), std::fmax(su, sw)) > V || std::fmin(std::fmin(u, w), std::fmin(su, sw)) < -low) continue;
        ++asked; const int n = 600; const double end = 6 * (A + B) + 4 * (V + low) / std::fmin(A, B); int stretch = 0, turns[4] = {}, state = 0; bool was = false; Q last = 0, top = 0;
        const double first = std::pow(10, -in(2, 6));
        for (int m = 0; m < n; ++m) {
            const Q T = (Q)end * powq(first, 1 - (Q)m / (n - 1)); const S s = at(u, b, w, f, V, A, B, T);
            if (!s.gained) { was = false; continue; }
            if (!was) { was = true, ++stretch, state = 0, last = s.way; continue; }
            const Q by = s.way - last, hair = 1e-28Q * (fabsq(s.way) + V * T + A * A * A); last = s.way;
            const int now = by > hair ? 1 : by < -hair ? -1 : 0; if (now && now != state) { if (state == 1 && now == -1 && stretch < 4) ++turns[stretch]; state = now; }
        }
        gaps += stretch > 1, more += stretch > 2; if (stretch > 1) { before += turns[1] > 0; if (turns[2]) { if (!twice) printf("rises and falls after the gap: v %a a %a to v %a a %a V %a A %a B %a\n", u, b, w, f, V, A, B); ++twice; } if (turns[1] > 1) puts("two tops before the gap"); } else if (turns[1] > 1) puts("two tops without a gap");
        (void)top;
    }
    printf("%ld shapes, %ld with a gap of the speed, %ld with more than one; a top before the gap in %ld, after it in %ld\n", asked, gaps, more, before, twice);
}
