// ends LIB JOINTS KIND COUNT SEED: how often two looks decide that nothing is shorter. The trial's loop goes from blocked time to blocked time. A step from x to
// y is decided if the same direction is shut at x and just before y, by three quarters of the row, and x and y lie on one of its two pieces (Openings.lean).
#include <map>
#include "one.hpp"
#include "judge.h"
#include "kinds.h"
#include "traps.h"
template <size_t N> static void run(char **a) {
    void *h = dlopen(a[1], RTLD_NOW | RTLD_LOCAL);
    std::vector<Lib> libs{{(decltype(&motion_plan))dlsym(h, "motion_plan"), (decltype(&motion_duration))dlsym(h, "motion_duration"), (decltype(&motion_sample))dlsym(h, "motion_sample"), (decltype(&motion_plan_joints))dlsym(h, "motion_plan_joints"), (decltype(&motion_move_duration))dlsym(h, "motion_move_duration"), (decltype(&motion_move_sample))dlsym(h, "motion_move_sample")}};
    Traps<N> kinds(libs, atoi(a[5])); std::map<std::string, long> n; long looks = 0, asked = 0, most = 0;
    for (int i = atoi(a[4]); i > 0; --i) {
        auto j = kinds.ask(a[3], true); one::One o[N]; double T = 0; bool good = true, usable = true;
        for (size_t k = 0; k < N; ++k) {
            auto &x = j[k]; usable &= x.limits.j_max < INFINITY; one::Ask q{x.current.p, x.current.v, x.current.a, x.target.p, x.target.v, x.target.a, x.limits.v_max, x.limits.a_max, 1 / x.limits.j_max};
            if (x.limits.v_min) q.low = -x.limits.v_min; if (x.limits.a_min) q.down = -x.limits.a_min;
            one::get_back(q); o[k] = one::read(q, N == 1 ? 0x1.8p-44 : 0x1p-47), T = std::fmax(T, o[k].first);
        }
        if (!usable) { ++i; continue; }
        ++asked; long steps = 0; size_t fine = 0;
        for (size_t k = 0; fine < N && steps < 100 && T < 7000; k = k + 1 < N ? k + 1 : 0) {
            const double was = T;
            for (int s = 0; s < 2; ++s) if (T > o[k].from[s] && T < o[k].to[s]) T = o[k].to[s];
            for (int s = 0; s < 2; ++s) {
                auto &q = o[k].side[s]; const auto x = one::furthest(q, T); if (!one::shut(o[k], q, x, T)) continue;
                const double y = std::fmax(one::opening<true>(o[k], q, T), std::nextafter(T, INFINITY)), before = y - (0x1p-38 * y + 0x1p-40); ++steps, looks += 2;
                if (before <= T) { ++n["steps within what is allowed"]; T = y; continue; }
                const auto e = one::furthest(q, before); bool gap = false; for (int g = 0; g < 2; ++g) gap |= o[k].from[g] > T && o[k].from[g] < y && o[k].to[g] > o[k].from[g];
                const bool shut = one::over(o[k], q, e, before) < 0;
                if (gap) ++n["steps past a gap of the speed"], good = false; else if (!shut) ++n["steps too near to tell"], good = false; else if (x.falls && !e.falls) ++n["steps from the falling part"], good = false; else ++n["steps decided"];
                T = y;
            }
            fine = T == was ? fine + 1 : 0;
        }
        most = std::max(most, steps); ++n[!(T < 7000) || steps >= 100 ? "REQUESTS without an answer" : steps ? good ? "REQUESTS decided" : "REQUESTS not decided" : "REQUESTS at the first time"];
    }
    printf("%d %-15s", (int)N, a[3]); for (auto &[k, v] : n) printf(" | %s %ld", k.c_str(), v); printf(" | %.2f looks a request, at most %ld\n", (double)looks / asked, 2 * most);
}
int main(int, char **a) { atoi(a[2]) == 1 ? run<1>(a) : run<7>(a); }
