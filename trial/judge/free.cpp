// free LIB COUNT SEED: one, two and seven joints without a jerk limit, by bang.hpp, next to the library. The end is followed in 113 bits.
#include <quadmath.h>
#include <map>
#include "bang.hpp"
#include "judge.h"
#include "kinds.h"
typedef __float128 Q;
#include "traps.h"
template <size_t N> static void run(char **a) {
    void *h = dlopen(a[1], RTLD_NOW | RTLD_LOCAL);
    std::vector<Lib> libs{{(decltype(&motion_plan))dlsym(h, "motion_plan"), (decltype(&motion_duration))dlsym(h, "motion_duration"), (decltype(&motion_sample))dlsym(h, "motion_sample"), (decltype(&motion_plan_joints))dlsym(h, "motion_plan_joints"), (decltype(&motion_move_duration))dlsym(h, "motion_move_duration"), (decltype(&motion_move_sample))dlsym(h, "motion_move_sample")}};
    if (const char *w = getenv("N"); w && atoi(w) != (int)N) return;
    Traps<N> kinds(libs, atoi(a[3]));
    setvbuf(stdout, 0, _IOLBF, 0);
    for (std::string kind : {"moving", "through", "onward", "tie", "ties", "+last", "+short", "+turn", "+faint", "+far", "+wide", "+wide tie", "-beside", "all", "halved"}) {
        std::map<std::string, long> n; double off = 0, worst = 0, seconds = 0;
        for (int i = atoi(a[2]); i > 0; --i) {
            auto j = kinds.ask(kind, false); bang::Request r[N]; bang::Joint room[N]; bang::Motion o[N]; motion_move m[N]; double L = 0;
            for (size_t k = 0; k < N; ++k) r[k] = {j[k].current.p, j[k].current.v, j[k].target.p, j[k].target.v, j[k].limits.v_max, j[k].limits.a_max};
            const uint32_t code = libs[0].joints(j.data(), N, 0, m, N, 0, 0); if (!code) for (auto &x : m) { double d; libs[0].move_duration(&x, &d); L = std::max(L, d); }
            const auto said = bang::plan(r, N, room, o); if (code || said) { ++n[code && said ? "neither" : code ? "library none" : "REFUSED"]; continue; }
            const double T = o[0].T;
            for (size_t k = 0; k < N; ++k) {  // the speed w, kept within what the rate allows after the start and before the end
                const Q A = o[k].A, v0 = r[k].v0, v = o[k].lead > 0 ? copysignq(fminq(fabsq(v0), r[k].V), v0) : v0, f = r[k].vf, t = (Q)T - o[k].lead; Q w = o[k].w;
                const Q t1 = fabsq(w - v) / A, t3 = fabsq(f - w) / A, way = (v0 + v) / 2 * o[k].lead + (v + w) / 2 * t1 + w * (t - t1 - t3) + (w + f) / 2 * t3, s = fmaxq(fabsq(v0), fmaxq(fabsq(f), fabsq(w)));
                if (s * T > 0) off = std::max(off, (double)(fabsq(way - ((Q)r[k].pf - r[k].p0)) / (0x1p-53Q * s * T)));
            }
            const double more = T - L, may = L * 0x1p-38 + 0x1p-40; if (more > may) ++n["longer"], worst = std::max(worst, more / L), seconds = std::max(seconds, more); else if (more < -may) ++n["shorter"]; else ++n["same"];
        }
        printf("%d %-10s", (int)N, kind.c_str()); for (auto &[k, v] : n) printf(" | %s %ld", k.c_str(), v); if (worst) printf(" | longer by up to %.2g times, %.2g s", worst, seconds); printf(" | misses by %.3g units\n", off);
    }
}
int main(int, char **a) { run<1>(a), run<2>(a), run<7>(a); }
