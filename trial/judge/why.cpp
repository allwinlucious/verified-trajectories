// why: reads "T n" and n lines of nine numbers; for each joint that the trial shuts at T, why: the speed, or the way, and the shortfall in units of the row it counts and of the row of a group.
#include <cstdio>
#include <vector>
#include "one.hpp"
int main() {
    double T; int n;
    while (scanf("%la %d", &T, &n) == 2) {
        for (int i = 0; i < n; ++i) {
            double x[9]; for (double &y : x) if (scanf("%la", &y) != 1) return 1;
            one::Ask q{x[0], x[1], x[2], x[3], x[4], x[5], x[6], x[7], 1 / x[8]}; const double room = n > 1 ? 0x1.8p-43 : 0x1.8p-44;
#ifdef ROWS
            const one::One o = one::read(q, room, n > 1);
#else
            const one::One o = one::read(q, room);
#endif
            const double u = q.v0, w = q.vf, own = fabs(u) + fabs(w) + (q.a0 * q.a0 + q.af * q.af) * q.e, d = q.pf - q.p0;
            const double most = fmin(q.A, fmax(fmax(fabs(q.a0), fabs(q.af)), fmax(2 * fabs(w - u) / T, 4 * fabs(2 * d - (u + w) * T) / (T * T)))), size = n > 1 ? fmin(most * T + own, q.V) : fmin(own, q.V);
            if (T < o.first * (1 - 0x1p-38) - 0x1p-40) printf("SOON %.3g ", (o.first - T) / T);
            for (int g = 0; g < 2; ++g) {
                if (T > o.from[g] && T < o.to[g]) printf("GAP of the speed: to its nearer end %.3g of T, %.3g of the rows of speed | ", fmin(T - o.from[g], o.to[g] - T) / T, fmin(T - o.from[g], o.to[g] - T) * q.A / (size * 0x1p-43));
                const auto m = one::furthest(o.side[g], T); const double v = one::over(o, o.side[g], m, T);
                if (one::shut(o, o.side[g], m, T)) printf("WAY short by %.3g of the row, with own/size %.3g, T J/A %.3g | ", -v / (size * T * (n > 1 ? 0x1p-42 : 0x1p-43)), fmin(own, q.V) / size, T / (q.A * q.e));
            }
        }
        puts("");
    }
}
