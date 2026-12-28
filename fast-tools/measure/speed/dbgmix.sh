#!/bin/bash
cd /home/user/verified-trajectories; S=/tmp/claude-0/s/609004310841/scratchpad
cp rattle/fast/src/group_near.rt $S/gn.keep; cp rattle/fast/src/c.rt $S/c.keep
cat >> rattle/fast/src/group_near.rt <<'X'

pub fn dbg_mix(q: &crate::plain::Joint, time: f64, o: &mut [f64]) -> usize {
    let Ok((k, _)) = crate::group::known(q) else { return 0; };
    let s = &k.s;
    let span = spanned(s, time);
    let t = whole(s, span);
    let mut i = 0;
    let nd = max(2.0 * need(s.u.high, s.w.high, s.d2.high, span), max(s.a0.abs(), s.af.abs()));
    let (all, long) = (two_prod(time, s.jerk), around(s, span));
    let (over, under) = (lasting(s, time, s.a0, s.af), lasting(s, time, -s.a0, -s.af));
    let (may, twice) = errors(s, 0.0, 0.0, 0.0, span, true);
    for start in [nd, s.cap] {
        for part in [0.0, 0.9, -0.9, 0.45, -0.45] {
            let near = moved(s, held(s, part * may), 0.0);
            let (m, cap) = gentle(&whole(&near, span), long, start, s.cap, s.speed.high);
            let high = corrected(&onwards(&near, false), &m.high.row, over, long, s.a0, s.af);
            let low = corrected(&onwards(&near, true), &m.low.row, under, long, -s.a0, -s.af);
            let (a, b) = (run(s, false, &high, all), run(s, true, &low, all));
            let mix = max(min(b.way.high / (a.way.high + b.way.high), 1.0), 0.0);
            let q = Move { time, cap, mix, low, high, apart: 0, kinds: 0 };
            let code = strays_closely(s, &t, time, span, &q);
            for x in [start, cap, m.high.fit as f64, m.low.fit as f64, part, a.off.high / may, a.way.high / twice, b.off.high / may, b.way.high / twice, mix, code as f64,
                high.p - s.a0, high.z + s.af, high.h, high.k, high.c, low.p + s.a0, low.z - s.af, low.h, low.k, low.c] { o[i] = x; i += 1; }
        }
    }
    i
}
X
cat >> rattle/fast/src/c.rt <<'X'

#[unsafe(no_mangle)]
pub extern "C" fn dbg_mix(q: &Joint, time: f64, out: &mut [f64]) -> usize { crate::group_near::dbg_mix(q, time, out) }
X
$S/b.sh $1; cp $S/gn.keep rattle/fast/src/group_near.rt; cp $S/c.keep rattle/fast/src/c.rt
