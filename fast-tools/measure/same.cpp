// same LIBRARY LIBRARY COUNT SEED : random requests of every kind for several joints, answered by two versions of the library. Says how many
// answers differ in a bit, in the error or in the joint that it names, and by how much their durations do. The first few are printed in full.
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <dlfcn.h>
#include <map>
#include <random>
#include <string>
#include <vector>
#include "motion.h"
struct Library { decltype(&motion_plan_joints) plan; decltype(&motion_move_duration) lasts; };
static Library load(const char *name) {
    void *h = dlopen(name, RTLD_NOW | RTLD_LOCAL);
    if (!h) { puts(dlerror()); exit(1); }
    return {(decltype(&motion_plan_joints))dlsym(h, "motion_plan_joints"), (decltype(&motion_move_duration))dlsym(h, "motion_move_duration")};
}
int main(int n, char **a) {
    if (n < 5) return 1;
    const Library x = load(a[1]), y = load(a[2]);
    std::mt19937_64 random(strtoull(a[4], nullptr, 0));
    auto draw = [&](double lo, double hi) { return lo + (hi - lo) * ((random() >> 11) * 0x1p-53); };
    auto chance = [&](double p) { return draw(0, 1) < p; };
    std::map<std::string, long> count;
    double worst = 0;
    long shown = 0;
    for (long i = atol(a[3]); i > 0; --i) {
        const int start = random() % 3, kind = random() % 3;   // kind: with a jerk limit, without, mixed
        const bool line = chance(.15), mixed = chance(.3), odd = chance(.3), whole = chance(.2);
        const size_t J = chance(.02) ? 17 : 1 + random() % 8;
        const double far = std::pow(10, chance(.8) ? 0 : draw(-12, 6)), scale = std::pow(10, chance(.8) ? 0 : draw(-5, 5));
        std::vector<motion_joint> joints;
        for (size_t k = 0; k < J; ++k) {
            motion_joint q{};
            const double v = draw(.5, 3) * scale, c = draw(1, 10) * scale, j = draw(10, 100) * scale;
            q.limits.v_max = v, q.limits.a_max = c, q.limits.j_max = j;
            q.current.p = draw(-3, 3) * far, q.target.p = draw(-3, 3) * far;
            if (start) q.current.v = draw(-.8, .8) * v, q.current.a = draw(-.8, .8) * c;
            if (start == 2) q.target.v = draw(-.8, .8) * v, q.target.a = chance(.5) ? 0 : draw(-.5, .5) * c;
            if (kind == 1 || (kind == 2 && chance(.5))) q.limits.j_max = INFINITY, q.target.a = 0;
            if (whole) for (double *z : {&q.limits.v_max, &q.limits.a_max, &q.current.p, &q.target.p, &q.current.v, &q.target.v, &q.current.a}) *z = std::round(*z * 4) / 4;
            if (line) {
                q.mode = MOTION_LINE;
                if (k) { const double r = draw(-1, 1); q = joints[0]; q.current.p = 0; q.target.p = r * (joints[0].target.p - joints[0].current.p); for (double *z : {&q.current.v, &q.target.v, &q.current.a, &q.target.a}) *z *= r; }
                else q.current.p = 0;
            } else if (mixed) q.mode = random() % 6;
            if (odd && chance(.4)) switch (random() % 8) {
                case 0: q.limits.v_max = INFINITY; break;
                case 1: q.limits.a_max = INFINITY; break;
                case 2: q.limits.v_max = 0; break;
                case 3: q.limits.a_max = 0; break;
                case 4: q.control = MOTION_VELOCITY; break;
                case 5: q.target = q.current; break;
                case 6: q.current.v *= 3; break;
                case 7: q.limits.v_min = -q.limits.v_max * draw(.3, 1.5); break;
            }
            joints.push_back(q);
        }
        motion_joints_settings set{chance(.8) ? 0 : draw(0, 8), chance(.8) ? 0 : draw(.001, .5)};
        std::vector<motion_move> p(J), q(J);
        for (auto *m : {&p, &q}) memset(m->data(), 0, J * sizeof(motion_move));
        uint64_t s = 0, t = 0;
        uint32_t f = 0, g = 0;
        const uint32_t b = x.plan(joints.data(), J, &set, p.data(), J, &s, &f), c = y.plan(joints.data(), J, &set, q.data(), J, &t, &g);
        count["answers"]++;
        count["error " + std::to_string(b)]++;
        std::string what;
        if (b != c) what = "code " + std::to_string(b) + " to " + std::to_string(c);
        else if (b && f != g) what = "joint named";
        else if (!b && s != t) what = "cycles";
        else if (!b && memcmp(p.data(), q.data(), J * sizeof(motion_move))) {
            what = "bits";
            double off = 0;
            for (size_t k = 0; k < J; ++k) { double u = 0, w = 0; x.lasts(&p[k], &u); y.lasts(&q[k], &w); off = std::max(off, std::fabs(u - w) / std::max(u, 1e-300)); }
            worst = std::max(worst, off);
            if (off > 1e-11) what = "duration";
        }
        if (what.empty()) continue;
        count["DIFFERENT " + what]++;
        if (what == "bits" || shown++ > 3) continue;
        printf("%s, joints %u %u, setting %.17g %.17g\n", what.c_str(), f, g, set.min_duration, set.cycle);
        for (auto &e : joints) printf("  %u %u  %.17g %.17g %.17g  %.17g %.17g %.17g  %.17g %.17g %.17g %.17g\n", e.mode, e.control, e.current.p, e.current.v, e.current.a, e.target.p, e.target.v, e.target.a, e.limits.v_max, e.limits.a_max, e.limits.j_max, e.limits.v_min);
    }
    for (auto &[k, v] : count) printf("%s: %ld\n", k.c_str(), v);
    if (worst > 0) printf("durations differ by a share of %.1e at most\n", worst);
}
