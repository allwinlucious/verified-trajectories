// why: reads "T n" and n lines of nine numbers; tells for each joint what the search says of the time T, in rows.
#include <cstdio>
#include "one.hpp"
int main() {
    double T; int n;
    while (scanf("%la %d", &T, &n) == 2) {
        for (int i = 0; i < n; ++i) {
            double x[9]; for (double &y : x) if (scanf("%la", &y) != 1) return 1;
            gate::Ask q{x[0], x[1], x[2], x[3], x[4], x[5], x[6], x[7], 1 / x[8], x[6], x[7], 0}; const auto o = gate::read(q, n > 1, false);
            const double row = o.may(T) / AIM;
            if (T < o.first) printf("SOON by %.3g of T | ", (o.first - T) / T);
            if (T > o.from && T < o.to) printf("GAP of the speed, from T-%.3g T to T+%.3g T | ", (T - o.from) / T, (o.to - T) / T);
            for (int g = 0; g < 2; ++g) { const auto m = gate::furthest(o.side[g], T); if (gate::shut(o, m, T)) printf("WAY %d short by %.3g rows, kind %d, x %.3g y %.3g, T/brief %.3g | ", g, -gate::over(o, m, T) / row, m.kind, m.x, m.y, T / o.side[g].brief); }
        }
        puts("");
    }
}
