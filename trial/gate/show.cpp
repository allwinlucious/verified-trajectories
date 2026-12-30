// show: lines of eleven hex numbers, one joint each: what the program reads of it, and its answer.
#include <cstdio>
#include "one.hpp"
int main() {
    double x[11];
    while (scanf("%la %la %la %la %la %la %la %la %la %la %la", x, x + 1, x + 2, x + 3, x + 4, x + 5, x + 6, x + 7, x + 8, x + 9, x + 10) == 11) {
        gate::Ask q{x[0], x[1], x[2], x[3], x[4], x[5], x[6], x[7], 1 / x[8], x[9], x[10], 0}; const auto o = gate::read(q, false, false); gate::One r; gate::Motion m;
        printf("v0 %.9g a0 %.9g d %.9g vf %.9g af %.9g V %.6g A %.6g J %.6g low %.6g down %.6g\n first %.17g gap %.17g..%.17g brief %.6g\n", x[1], x[2], x[3] - x[0], x[4], x[5], x[6], x[7], x[8], x[9], x[10], o.first, o.from, o.to, o.side[0].brief);
        const double T = gate::plan(&q, 1, &r, &m, false); printf(" T %.17g share %g\n", T, m.share);
        for (int i = 0; i < 2; ++i) { const auto &s = m.m[i]; printf("  %d kind %d x %.6g h %.6g k %.6g y %.6g over %.4g rows, speed %.6g p %.6g z %.6g falls %d\n", i, s.kind, s.x, s.h, s.k, s.y, s.over / (o.may(T) / AIM), s.speed, s.p, s.z, s.falls); }
    }
}
