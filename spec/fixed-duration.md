# Spec: one joint in a given duration, and several moving joints together

One joint moves from `(0, v0)` to `(D, vf)` under limits `V, A, J` on speed, acceleration and jerk, starting and ending
with **zero acceleration**, and takes **exactly the duration `T` it is given**. If no motion does that, the answer says
so. With it, several joints that are already moving are brought to their targets at one common time.

This is the step from [one moving joint](position-jerk-state-1dof.md), which finds the fastest time, to
[many moving joints](sync-ndof.md). Nonzero end accelerations are not covered (last section).

## Which durations are possible

A motion is what [position-jerk-state-1dof.md](position-jerk-state-1dof.md) calls one (`Moves` in its
`specs/Motion.antt`): an acceleration within `±A` that changes at most at the rate `J` and is zero at both ends, whose
integral is a speed within `±V` from `v0` to `vf`, whose integral covers `D`.

Let `rt(w)` be the least time of a speed change `w ≥ 0`: `2 √(w/J)` when `J w ≤ A²`, else `w/A + A/J`. For a peak speed
`m ≥ max(v0, vf)` let

    R(m) = rt(m − v0) + rt(m − vf)
    reach(m, T) = m T − ½ (m − v0) rt(m − v0) − ½ (m − vf) rt(m − vf)

`reach(m, T)` is how far a joint gets that ramps to `m`, stays there and ramps to `vf`, when `R(m) ≤ T`. A motion of
duration `T` that covers `D` or more exists exactly when some `m` in `[max(v0, vf), V]` has `R(m) ≤ T` and
`D ≤ reach(m, T)`. Mirrored (`D, v0, vf` negated) the same says when a motion covers `D` or less. So `T` is impossible
for one of three reasons:

| Reason | Meaning |
|---|---|
| `Short` | `T < rt(abs(vf − v0))`: too short even to change the speed |
| `Far` | every motion of duration `T` ends before `D` |
| `Near` | every motion of duration `T` ends beyond `D`: the joint cannot waste enough time |

**Blocked durations.** `Near` can happen at a `T` *above* the fastest time. A joint that enters and leaves at speed 1 and
has to cover little can pass straight through, or stop and come back, and nothing in between. With `D = v0 = vf = 1` and
`V = A = J = 1`, `T = 1` is possible, `T = 3` is not, and `T = 8` is.

## One joint

Input: `D, v0, vf, V, A, J, T` in binary64. Accepted: all finite, `V, A, J` in `[1e-6, 1e9)`, `|v0|, |vf| ≤ V`,
`0 ≤ T ≤ 7000`. Everything else is `ErrorInvalidInput`, and nothing else is.

**The motion** (a *row*) has at most eight phases, with jerks `K = ±J`:

    hold e | ramp r, h, r with K, 0, −K | cruise c | ramp q, g, q with −K, 0, K

`e, r, h, q, g` are binary64 numbers and `c` is **not returned**: it is what is left,
`c = T − e − (2r + h) − (2q + g)`. So the duration is `T` by definition and not up to rounding.

**Guarantees of a row,** for the exact values of the numbers:

1. Every phase has a length `≥ 0`, and they add up to exactly `T`.
2. At **every instant** the jerk is within `J`, the acceleration within `A` and the speed within `V`. No tolerance.
3. At the end the acceleration is exactly `0`, the speed is within `2⁻⁴⁷ V` of `vf`, and the position within
   `2⁻⁴⁶ V (T + 2⁻¹⁰²²)` of `D`.
4. `T` has room for the speed change: some motion of duration exactly `T` goes from `v0` to `vf` (it may end anywhere).
   In other words `T ≥ rt(abs(vf − v0))`, so a row is never the answer when the reason is `Short`.

Guarantee 4 is there because 1 to 3 alone would let a program stand still when the ramp does not fit. With `D = 0`,
`v0 = 0`, `vf = 7e-6` and `V = 999999999`, the speed `0` is within `2⁻⁴⁷ V ≈ 7.1e-6` of `vf`, so standing still for `T = 0`
has guarantees 1 to 3, while the ramp to `vf` takes `8 s` with `A = J = 1e-6`.

5. **The end error is a share of the move.** Let `w` be the speed that the move itself asks for: the largest of `|v0|`,
   `|vf|`, `|D| / (T + 2⁻¹⁰²²)` and `2⁻⁹⁶⁰`. The row keeps guarantees 1 to 3 with `4 w` in place of `V`. So its position is
   within `2⁻⁴⁴ · max(|v0| T, |vf| T, |D|)` of `D`, its end speed within `2⁻⁴⁵ w` of `vf`, and it is never faster than `4 w`,
   up to underflow (`2⁻⁹⁶⁰` is far above the binary64 numbers that lose digits, and far below any real speed).

Guarantee 5 is there because 3 alone lets a row leave out a small move when `V` is far beyond reach. With `D = 1e-6`,
`v0 = vf = 0`, `V = 999999999` and `A = J = 1e-6`, `2⁻⁴⁶ V T` is `1e-6` at `T = 0.0704 s` already, so standing still was a right
answer from there on, while a motion takes at least `3.17 s`. Until 2026-12-24 the program itself answered that way: it
compared the end with a share of `V T`. It now compares with a share of `m T`, where `m` is the top speed of the row it
found, and that is at most four times `w`: a row that does not wait covers nearly half of `m T` or stays near its end
speeds, and a row that waits never passes them. The share is not taken of the row's own top speed in the promise, because
a row that waits for hours and then hops at the last moment has a top speed and hardly moves.

With `v0` or `vf` not zero the error is still a share of `|v0| T` or `|vf| T`, also when `D` is much smaller. That is the
size of the numbers that have to cancel in such a move: one digit of a phase time changes the end by that much.

**`ErrorImpossible` is truthful, with a margin:** no motion of duration exactly `T` ends anywhere within
`2⁻⁴⁷ max(|v0|, |vf|) (T + 2⁻¹⁰²²)` of `D`, nor within `2⁻⁴⁸ |D|` of it. The margin is why it does not matter how `D` was
rounded in its last digits. It was `2⁻⁴⁷ V (T + 2⁻¹⁰²²)` before guarantee 5. That cannot stay: in the example above a joint
can reach every place near `0` within that margin of `D`, and no row can be a right answer, so there would be no answer at all.

**A row does not say that an exact motion to `D` exists.** It says that the joint arrives within the tolerances of
guarantee 5. When `D` is `Far` or `Near`, but only by about that, a row is a right answer all the same.

**Why eight phases are enough.** With `v0 ≤ vf`, start from the row that ramps to `vf` at once and stays there. Raising the
peak above `vf` moves the end continuously up to the furthest one. Waiting at `v0` before the ramp moves it back, down
to the row that waits as long as possible. From there, dipping below `v0` first moves it continuously to the nearest
end. So every position between the nearest and the furthest is the end of one of these rows. The mixture of two extremal
motions in [many-axes-modes.md](many-axes-modes.md), which needs up to 13 phases, is not needed here.

## Several joints

Input: `n ≥ 1` joints, each `D, v0, vf, V, A, J` as above. The answer is one duration `T`, a binary64 number, and one row
for each joint.

1. **Together:** every row has the guarantees above for this one `T`.
2. **No later than the optimum, to rounding:** let `T'` be the duration, any real number, of motions of all joints that
   end exactly on target. Then `T'` is larger than the binary64 number just below `T`. In particular
   `T ≤ (1 + 2⁻⁵²) T_sync + 2⁻¹⁰⁷⁴`, with the synchronized optimum `T_sync` of [sync-ndof.md](sync-ndof.md).
3. **`ErrorTrajectoryDuration` is truthful:** every common duration is more than `7000 s`.
4. `ErrorInvalidInput` exactly for an input outside the range, or no joint.

**Only one side is bounded: `T` can be earlier than `T_sync`.** If every joint arrives within the tolerances of its row at
`T`, then `T` is a right answer, with or without an exact common duration near it. Those tolerances are shares of each
joint's own move (guarantee 5), so this takes joints that nearly have a common duration. Example: two joints that can each
only pass straight through, in times that differ in the 17th digit. They may have no exact common duration until much later.

Guarantee 4 holds here too: `T` is never too short for the speed change of any joint.

**How `T` is found.** Start at `T = 0`. While a joint cannot make `T`, for one of the reasons above, move `T` to the first
binary64 number at which that joint is no longer impossible *for that reason*, by bisection. Nothing is skipped because
the durations that are impossible for one reason have no gaps: if `T₁ < T₂` are both `Far` for a joint, so is every
real number in between, and likewise for `Short` and `Near`.

## The proof in outline

* *Furthest motion* (from the proof of the one-joint solver): the speed of a motion of duration `T ≤ R(m)` never exceeds
  `m`, and then its position is at most `reach(m, T)`.
* *The search ends next to the furthest row.* Its last step is one binary64 number of the ramp, so the true peak is
  within a few `2⁻⁵² m` for the row's own top speed `m`, and rounding the ramps down costs a few `2⁻⁵²` of their time.
  Together this is less than the margin of a refusal. The climb never looks at `V` beyond `m`, so it is also one for the
  limit `m`.
* *Room for the speed change:* the shortest ramp from `v0` to `vf`, then the speed `vf` for the rest of `T`, is a motion.
  So `T` has room exactly when it is not `Short`.
* *No gaps:* a hold at the peak turns a motion of duration `T` into one of any longer duration, which goes further if the
  peak speed is positive. For a negative peak, the two-ramp displacement is convex in the peak.

Over the reals, Lean proves the criterion of *Which durations are possible* for any jerk limit
(`PeakSpeed.covers_iff_jerk`, with `rt` as in `rt_jerk`; `exact_iff` is the two-sided statement at `J = 1`) and that
the impossible durations have no gaps (`Blocked.zero_domain_mono`, `zero_far_between`, `zero_blocked_two`, at
`J = 1`). Those theorems are about real numbers and are not joined to the programs, whose proofs are in AnTT.

## The programs, for tests

```
fixed_duration_cli    in:  id fixed D v0 vf V A J T
                      out: id ok e r h q g K  |  id ErrorInvalidInput 0 0 0 0 0 0  |  id ErrorImpossible 0 0 0 0 0 0
moving_axes_cli       in:  id moving n (D v0 vf V A J) × n
                      out: id ok n T (e r h q g K) × n  |  id ErrorInvalidInput 0  |  id ErrorTrajectoryDuration 0
```

## Not covered

* **Nonzero accelerations at the start or the end.** The row family above does not reach them, and the blocked intervals
  get a second cause ([position-jerk-general-1dof.md](position-jerk-general-1dof.md)).
* Phase synchronization, joints without synchronization, velocity control, minimum and discrete durations
  ([many-axes-modes.md](many-axes-modes.md)).
* That a common duration always exists. Here a duration above 7000 s is refused, and nothing more is claimed.
* Any bound on the running time.
