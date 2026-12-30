// The trial behind one plain function, so that two states of it can be judged by the same program. -DWAITS: the state that knows starts outside.
#include "one.hpp"
#include "judge.h"
extern "C" double trial_plan(const Given *g, size_t n, double least, double cycle, Answer *out) {
    one::Ask q[16];
    one::One room[16];
    one::Shape shapes[16][2];
    double share[16];
    for (size_t i = 0; i < n; i++) {
        q[i] = one::Ask{g[i].p0, g[i].v0, g[i].a0, g[i].pf, g[i].vf, g[i].af, g[i].V, g[i].A, g[i].J < INFINITY ? 1 / g[i].J : 0};
        q[i].low = g[i].low, q[i].down = g[i].down;
        out[i].t1 = out[i].t2 = 0;
#ifdef WAITS
        { one::Way w = one::get_back(q[i]); out[i].t1 = w.t1, out[i].t2 = w.t2; }
#endif
    }
#ifdef WAITS
#ifdef MENDED
    double T = n == 1 && least == 0 && cycle == 0 ? one::plan_near<true>(q, room, shapes, share) : one::plan<true>(q, n, room, shapes, share, least, cycle);
#else
    double T = one::plan<true>(q, n, room, shapes, share, least, cycle);
#endif
#else
    if (cycle > 0) return -2;
    double T = one::plan<true>(q, n, room, shapes, share, least);
#endif
    for (size_t i = 0; i < n; i++) {
        for (int k = 0; k < 2; k++) out[i].p[k] = shapes[i][k].p, out[i].z[k] = shapes[i][k].z, out[i].w[k] = shapes[i][k].w;
        out[i].share = share[i], out[i].v = q[i].v0, out[i].a = q[i].a0, out[i].pos = q[i].p0;
    }
    return T;
}
