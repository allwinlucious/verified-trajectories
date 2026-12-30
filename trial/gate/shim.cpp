// The trial behind the plain function of trial/judge. -DPOSITIONS: the row with the rounding of the positions added.
#include "one.hpp"
#include "judge.h"
#ifdef POSITIONS
constexpr bool positions = true;
#else
constexpr bool positions = false;
#endif
extern "C" double trial_plan(const Given *g, size_t n, double least, double cycle, Answer *out) {
    gate::Ask q[16];
    gate::One o[16];
    gate::Motion m[16];
    for (size_t i = 0; i < n; i++) {
        q[i] = {g[i].p0, g[i].v0, g[i].a0, g[i].pf, g[i].vf, g[i].af, g[i].V, g[i].A, 1 / g[i].J, g[i].low, g[i].down, 0, g[i].J};
        const gate::Way w = gate::get_back(q[i]);
        out[i].t1 = w.t1, out[i].t2 = w.t2;
    }
    const double T = gate::plan(q, n, o, m, positions, least, cycle);
    if (!(T >= 0)) return T;
    for (size_t i = 0; i < n; i++) {
        Answer &a = out[i];
        for (int k = 0; k < 2; k++) {
            const gate::Shape &s = m[i].m[k];
            a.p[k] = s.p, a.z[k] = s.z, a.w[k] = s.speed;
            a.x[k] = s.x, a.y[k] = s.y, a.h[k] = s.h, a.k[k] = s.k, a.kind[k] = s.kind, a.A[k] = m[i].A[k], a.B[k] = m[i].B[k];
        }
        a.share = m[i].share, a.v = q[i].v0, a.a = q[i].a0, a.pos = q[i].p0, a.form = 1;
    }
    return T;
}
