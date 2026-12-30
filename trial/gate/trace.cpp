// trace: "T" and eleven numbers, one joint: the times that the search asks, and what it sees around the time T.
#include <cstdio>
#include "one.hpp"
int main() {
    double t, x[11];
    while (scanf("%la", &t) == 1) {
        for (double &y : x) if (scanf("%la", &y) != 1) return 1;
        const gate::Ask q{x[0], x[1], x[2], x[3], x[4], x[5], x[6], x[7], 1 / x[8], x[9], x[10], 0}; const auto o = gate::read(q, false, ROUNDED);
        printf("v0 %.9g a0 %.9g d %.9g vf %.9g af %.9g V %.6g A %.6g J %.6g\n first %.17g gap %.17g..%.17g full %.17g %.17g brief %.6g\n", x[1], x[2], x[3] - x[0], x[4], x[5], x[6], x[7], x[8], o.first, o.from, o.to, gate::full(o.side[0]), gate::full(o.side[1]), o.side[0].brief);
        auto see = [&](const char *what, double T) { printf("  %-8s %.17g", what, T); for (int g = 0; g < 2; ++g) { const auto m = gate::furthest(o.side[g], T); printf(" | %s %.4g rows, kind %d x %.4g y %.4g h %.3g k %.3g rate %.3g %s", gate::shut(o, m, T) ? "SHUT" : "open", gate::over(o, m, T) / (o.may(T) / AIM), m.kind, m.x, m.y, m.h, m.k, gate::rate(o.side[g], m), m.falls ? "falls" : ""); } puts(""); };
        see("library", t); see("lib+", t * (1 + 1e-12)); if (o.to > 0) see("gap end", o.to);
        double T = o.first;
        for (int i = 0; i < 8; ++i) { see("asked", T); const double was = T; if (T > o.from && T < o.to) T = o.to; for (int g = 0; g < 2; ++g) { const auto m = gate::furthest(o.side[g], T); if (gate::shut(o, m, T)) T = std::fmax(gate::opening(o, o.side[g], T, m), std::nextafter(T, INFINITY)); } if (T == was) break; }
    }
}
