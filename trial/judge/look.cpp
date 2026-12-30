// look < cases: how the trial sees a request, one line of p0 v0 a0 pf vf af V A J low down each.
#include <cstdio>
#include <initializer_list>
#include "one.hpp"
int main() {
    double x[11];
    while (std::scanf("%la %la %la %la %la %la %la %la %la %la %la", x, x + 1, x + 2, x + 3, x + 4, x + 5, x + 6, x + 7, x + 8, x + 9, x + 10) == 11) {
        one::Ask q{x[0], x[1], x[2], x[3], x[4], x[5], x[6], x[7], 1 / x[8]}; q.low = x[9], q.down = x[10];
        std::printf("\nd %.6g v %.6g to %.6g a %.6g to %.6g V %.4g A %.4g J %.4g\n", x[3] - x[0], x[1], x[4], x[2], x[5], x[6], x[7], x[8]);
        one::Way b = one::get_back(q); if (b.t1 + b.t2 > 0) std::printf("  back %g %g\n", b.t1, b.t2);
        one::One o = one::read(q, 0x1.8p-44); std::printf("  soonest %.17g, no speed from %.6g to %.6g, %.6g to %.6g\n", o.first, o.from[0], o.to[0], o.from[1], o.to[1]);
        one::One r[1]; one::Shape s[1][2]; double sh[1], F = one::plan<true>(&q, 1, r, s, sh), H = one::plan<false>(&q, 1, r, s, sh);
        std::printf("  formulas %.17g halving %.17g\n", F, H);
        for (int k = 0; k < 2; k++) for (double T : {o.first, F, H}) if (T > 0) { auto m = one::furthest(o.side[k], T); std::printf("  %s T %.10g over %.4g p %.4g z %.4g w %.4g falls %d shut %d opens %.10g\n", k ? "back " : "ahead", T, m.over, m.p, m.z, m.w, m.falls, one::shut(o, o.side[k], m, T), one::shut(o, o.side[k], m, T) ? one::opening<true>(o, o.side[k], T) : 0); }
    }
}
