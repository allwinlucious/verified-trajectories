// The trial behind the types of the C interface: the same checks of what is asked, and the same records, word for word in their layout, so that the
// library's own functions sample them. Only what the trial covers: position control, every joint with the group, no jerk limit, limits that are
// the same in both directions.
#pragma once
#include <xmmintrin.h>

#include "bang.hpp"
#include "motion.h"

namespace bang {

inline uint64_t bits(double x) {
    uint64_t b;
    std::memcpy(&b, &x, 8);
    return b;
}

inline bool settings() { return (_mm_getcsr() & 0xffc0) == 0x1f80; }  // round to nearest, no flush to 0, exceptions masked

// The way back into the speed limit, and the state after it.
inline void lead(const Request &r, const Joint &j, const Motion &o, uint32_t &kind, uint32_t &down, uint64_t *way, double &p, double &v) {
    kind = down = 0, p = r.p0, v = r.v0;
    for (int k = 0; k < 6; k++) way[k] = 0;
    if (o.lead > 0) {
        kind = 2, down = r.v0 > 0;
        way[0] = bits(r.p0), way[1] = bits(r.v0), way[3] = bits(j.A), way[5] = bits(o.lead);
        p += (r.v0 + j.v0) * 0.5 * o.lead, v = j.v0;
    }
}

inline bool plain(uint32_t control, const motion_state &e, const motion_limits &l) {
    return (control == MOTION_POSITION) & (e.a == 0) & (l.j_max == INFINITY) & (l.v_min == 0) & (l.a_min == 0);
}

inline uint32_t front(const motion_input *in, motion_trajectory *out) {
    if (!settings()) return MOTION_FLOAT_SETTINGS;
    if (!plain(in->control, in->target, in->limits)) return MOTION_INVALID_INPUT;
    Request r{in->current.p, in->current.v, in->target.p, in->target.v, in->limits.v_max, in->limits.a_max};
    Joint j;
    Motion o;
    if (Code c = plan(&r, 1, &j, &o)) return c;
    double p, v, T = o.T - o.lead;
    lead(r, j, o, out->lead, out->down, out->way, p, v);
    // Between the ends the time is that of the one ramp, and what is left for this speed a rounding. The record knows only up and down.
    if ((o.w > j.lo) & (o.w < j.hi)) o.w = o.w - j.lo < j.hi - o.w ? j.lo : j.hi;
    double t1 = std::fabs(o.w - v) * j.each, t3 = std::fabs(o.w - o.vf) * j.each;
    out->row = 2, out->flip = 2 * o.w < v + o.vf;  // one of the ramps may be empty, up to a rounding
    uint64_t *w = out->words;
    w[0] = bits(p), w[1] = bits(v), w[2] = 0, w[3] = bits(r.pf), w[4] = bits(r.vf), w[5] = 0, w[6] = bits(1), w[7] = bits(o.A);
    w[8] = bits(t1), w[9] = bits(std::fmax(T - t1 - t3, 0)), w[10] = bits(t3), w[11] = w[12] = 0;
    return MOTION_OK;
}

inline uint32_t front(const motion_joint *in, size_t n, motion_move *out, uint64_t *cycles, uint32_t *joint) {
    if (joint) *joint = MOTION_NO_JOINT;
    if (!settings()) return MOTION_FLOAT_SETTINGS;
    if (n == 0 || n > 16) return MOTION_INVALID_INPUT;
    Request r[16];
    Joint j[16];
    Motion o[16];
    bool good = true;
    for (size_t i = 0; i < n; i++) {
        good &= (in[i].mode == MOTION_TIME) & plain(in[i].control, in[i].target, in[i].limits);
        r[i] = {in[i].current.p, in[i].current.v, in[i].target.p, in[i].target.v, in[i].limits.v_max, in[i].limits.a_max};
    }
    if (!good) return MOTION_INVALID_INPUT;
    if (Code c = plan(r, n, j, o)) return c;
    for (size_t i = 0; i < n; i++) {
        motion_move &m = out[i];
        std::memset(&m, 0, sizeof m);
        double p, v;
        lead(r[i], j[i], o[i], m.lead, m.down, m.way, p, v);
        m.shared = 1;
        uint64_t *w = m.words + 14;
        // The library takes a record only if both ramps surely fit into the time, so a speed on the edge gives way by a few units.
        double T = o[i].T - o[i].lead, all = o[i].A * T, sign = o[i].w < v ? -1 : 1, gap = std::fabs(o[i].w - v);
        double over = gap + std::fabs(v + sign * gap - r[i].vf) - all + 3 * U * (all + std::fabs(o[i].w));
        gap = std::fmax(gap - 0.5 * std::fmax(over, 0), 0);
        w[0] = 2 | (uint64_t)(o[i].w < v) << 32;
        w[1] = bits(T), w[2] = bits(o[i].A), w[3] = w[20] = bits(p), w[4] = w[21] = bits(v), w[5] = w[22] = bits(-0.0);
        w[6] = bits(r[i].pf), w[7] = w[23] = bits(r[i].vf), w[10] = bits(gap), w[25] = w[26] = bits(1);
    }
    if (cycles) *cycles = 0;
    return MOTION_OK;
}

}  // namespace bang
