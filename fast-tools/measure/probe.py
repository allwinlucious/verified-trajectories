"""Adds (or, with `off`, takes away) an export that tells where the test for a shorter motion says no."""
import sys,re
R='rattle/fast/src/'
O='''
//PROBE
/// crest_closely as it is asked in a waiting stretch of both directions.
pub fn probe_crest(start: &State, target: &State, limits: &Limits, out: &mut [f64; 200]) -> u32 {
    let Ok(s) = accept(start, target, limits, false) else { return 256; };
    for down in [false, true] {
        let (v, ok) = read(&s, down);
        let i = if down { 8 } else { 0 };
        out[i] = -5.0;
        if !(v.f > 0.0) | !ok { continue; }
        let g = gap_of(&s, &v, false);
        let lens = (g.end > 0.0) & (g.end < v.f);
        if unsure(&v, &g) { continue; }
        let (e, h) = if lens { (g.end, g.hair) } else { (0.0, 0.0) };
        let (q, sure) = crest_closely(&s, &v, e, h, v.f);
        let (q2, sure2) = crest(&s, &v, e, h, v.f);
        out[i] = q; out[i + 1] = if sure { 1.0 } else { 0.0 }; out[i + 2] = q2; out[i + 3] = if sure2 { 1.0 } else { 0.0 };
        out[i + 4] = if v.back { 1.0 } else { 0.0 }; out[i + 5] = if lens { 1.0 } else { 0.0 };
    }
    0
}
'''
P='''
//PROBE
#[unsafe(no_mangle)]
pub extern "C" fn fast_ask(input: &Request, time: f64) -> u32 {
    let Ok(s) = crate::one_check::accept(&input.current, &input.target, &input.limits, false) else { return 256; };
    if crate::near::unbeaten(&s, time * s.jerk) { 1 } else { 0 }
}
#[unsafe(no_mangle)]
pub extern "C" fn fast_clear(input: &Request, time: f64) -> u32 {
    let Ok(s) = crate::one_check::accept(&input.current, &input.target, &input.limits, false) else { return 256; };
    let (v, at) = crate::one_check::stretch(&s, false);
    if crate::near::surely_from(&s, &v, &at, time * s.jerk) { 1 } else { 0 }
}
#[unsafe(no_mangle)]
pub extern "C" fn fast_group_clear(input: &Request, time: f64) -> u32 {
    let q = crate::plain::Joint { mode: 0, control: input.control, current: input.current, target: input.target, limits: input.limits };
    let Ok((k, _)) = crate::group::known(&q) else { return 256; };
    let last = crate::plain_group_near::reach(time);
    if last > 0.0 && crate::group_near::shut_from(&k, last) { 1 } else { 0 }
}
#[unsafe(no_mangle)]
pub extern "C" fn fast_crest(input: &Request, out: &mut [f64; 200]) -> u32 {
    crate::one_check::probe_crest(&input.current, &input.target, &input.limits, out)
}
#[unsafe(no_mangle)]
pub extern "C" fn fast_probe(input: &Request, out: &mut [f64; 200]) -> u32 {
    crate::near::probe(&input.current, &input.target, &input.limits, out)
}
'''
N='''
//PROBE
fn tell(out: &mut [f64; 200], at: &mut usize, x: f64) { if *at < 200 { out[*at] = x; *at += 1; } }
fn flag(x: bool) -> f64 { if x { 1.0 } else { 0.0 } }
fn tell_at(out: &mut [f64; 200], at: &mut usize, v: &View, a: &Stretch) {
    tell(out, at, a.why as f64); tell(out, at, a.ends as f64); tell(out, at, a.from); tell(out, at, a.to); tell(out, at, flag(a.shut)); tell(out, at, a.first);
    tell(out, at, flag(v.back)); tell(out, at, flag(v.down)); tell(out, at, v.b); tell(out, at, v.f); tell(out, at, v.e);
}
pub fn probe(start: &State, target: &State, limits: &Limits, out: &mut [f64; 200]) -> u32 {
    let Ok(s) = accept(start, target, limits, false) else { return 256; };
    let mut n = 0;
    let at = &mut n;
    let (v, t) = stretch(&s, false);
    tell_at(out, at, &v, &t);                                       // 0..10
    let one = fastest(&s, v, &t);
    let two = list(&s);
    for x in [one, two] {                                           // 11..26 (8 each)
        if let Some(x) = x {
            let w = view(&s, x.v.down);
            let row = turned(w.back != x.v.back, &x.row);
            let time = summed(&row);
            tell(out, at, span(&s, &w, time) / s.jerk);
            tell(out, at, faults(&s, &w, time, &row, true) as f64);
            tell(out, at, flag(unbeaten(&s, span(&s, &w, time))));
            tell(out, at, row.p); tell(out, at, row.z); tell(out, at, row.h); tell(out, at, row.k); tell(out, at, row.c);
        } else { for i in 0..8 { tell(out, at, -9.0); } }
    }
    let x = if two.is_some() { two } else { one };
    let Some(x) = x else { return 1; };
    let w = view(&s, x.v.down);
    let whole = span(&s, &w, summed(&turned(w.back != x.v.back, &x.row)));
    let time = reach(&s, whole);
    let may = room(&s, SIZES[0].0);
    for off in [may, -may] {                                        // 27 + 34 each
        if let Some(open) = corner(&s, off, if off > 0.0 { limited(&s, may, false) } else { -limited(&s, may, true) }, two_prod(1073741824.0, s.jerk)) {
            tell(out, at, flag(short_of(&open, time)));
            tell(out, at, flag(slower(&open, time)));
            let (v, a) = stretch_to(&open, false, PAST);
            tell_at(out, at, &v, &a);
            let y = lasts_for(&sharp(&open, &v), time);
            let y = if y < a.from { a.from } else { y };
            tell(out, at, y);
            tell(out, at, flag(slow_enough(&open, &v, y))); tell(out, at, flag(long_enough(&open, &v, y, time))); tell(out, at, flag(short(&open, &v, y)));
            let (v, a) = stretch_to(&open, false, FIRST);
            tell_at(out, at, &v, &a);
            tell(out, at, match ends(&open, &v, &a) { Some(z) => subtract(z, two_sum(v.b, -v.f)).high - time, None => -9.0 });
        } else { for i in 0..29 { tell(out, at, -8.0); } }
        tell(out, at, flag(cruises_at(&s, off, off, 2.2737367544323237e-13, time)));
        tell(out, at, flag(cruises_at(&s, off, off, 6.821210263296962e-13, time)));
    }
    let more = by(may, 1.000000001);
    tell(out, at, flag(unpeaked(&s, false, time, more)));
    tell(out, at, flag(unpeaked(&s, true, time, more)));
    tell(out, at, time); tell(out, at, whole); tell(out, at, may);
    for off in [may, -may] {
        let Some(open) = corner(&s, off, if off > 0.0 { limited(&s, may, false) } else { -limited(&s, may, true) }, two_prod(1073741824.0, s.jerk)) else { continue; };
        let (v, a) = stretch_to(&open, false, PAST);
        let y = lasts_for(&sharp(&open, &v), time);
        let y = if y < a.from { a.from } else { y };
        let (x, sure, _) = past(&open, &v, y, false);
        tell(out, at, x); tell(out, at, flag(sure));
        let root = closer(&open, &v, &guess(&v, open.speed.high, &a));
        tell(out, at, match least(&open, &v, &a, &root) { Some(z) => subtract(z, two_sum(v.b, -v.f)).high - time, None => -9.0 });
        tell(out, at, length(&v, open.speed.high, &root) - (v.b - v.f) - time);
        tell(out, at, root.kind as f64); tell(out, at, root.x); tell(out, at, v.free);
    }
    0
}
'''
for f,t in (('c.rt',P),('near.rt',N),('one_check.rt',O)):
    s=open(R+f).read(); s=s.split('\n//PROBE')[0].rstrip('\n')+'\n'
    if len(sys.argv)<2: s+=t
    open(R+f,'w').write(s)
