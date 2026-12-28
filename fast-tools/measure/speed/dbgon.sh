#!/bin/bash
# dbgon.sh OUT.so: the checkout with the debugging functions, built, and taken out again
cd /home/user/verified-trajectories; S=/tmp/claude-0/s/609004310841/scratchpad
cp rattle/fast/src/group_near.rt $S/gn.keep; cp rattle/fast/src/c.rt $S/c.keep
cat $S/dbgfn.rt >> rattle/fast/src/group_near.rt
cat >> rattle/fast/src/c.rt <<'X'

#[unsafe(no_mangle)]
pub extern "C" fn dbg_list(q: &Joint, out: &mut [f64]) -> usize { crate::group_near::dbg(q, out) }
#[unsafe(no_mangle)]
pub extern "C" fn dbg_at(q: &Joint, time: f64) -> u32 { crate::group_near::dbg_at(q, time) }
#[unsafe(no_mangle)]
pub extern "C" fn dbg_lands(q: &Joint, time: f64) -> u32 { let Ok((k, _)) = crate::group::known(q) else { return 0; }; if crate::search::Comes::lands(&crate::group_near::Near::new(&k.s), time).is_some() { 1 } else { 0 } }
#[unsafe(no_mangle)]
pub extern "C" fn dbg_search(joints: &[Joint], out: &mut [Move]) -> u32 { crate::group_all::plan_waiting(joints, &[crate::waiting::NONE; 16][..joints.len()], out) }
// the end
X
$S/b.sh $1; cp $S/gn.keep rattle/fast/src/group_near.rt; cp $S/c.keep rattle/fast/src/c.rt
