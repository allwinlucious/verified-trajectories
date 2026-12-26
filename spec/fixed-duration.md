# Spec: which durations are possible for one joint, from a speed to a speed

One joint moves from `(0, v0)` to `(D, vf)` under limits `V, A, J` on speed, acceleration and jerk, starting and ending
with **zero acceleration**, and takes **exactly the duration `T` it is given**. This file says for which `T` there is such a motion. It is the special case of
[fixed-duration-general.md](fixed-duration-general.md) that Lean's theorems below are about, and it is easier to read first.

(Changed on 2026-12-25: this file also specified two programs, `fixed_duration` for one joint and `moving_axes` for several. `fixed_duration_general` and `moving_axes_general` answer all their
inputs and those with end accelerations, the library uses them, and nothing needed the older two any more. So they were removed, with their part of this file.)

**What only the removed programs promised.** The general programs take the same inputs without end accelerations, the same exact `T` and the same bound on it, and their refusals are truthful too. But in five places the
old contract was stricter. Here `w` is the largest of `|v0|`, `|vf|` and `|D| / T`, `S = |D| + (|v0| + |vf|) T`, `a` the smaller of `A` and `J T`, and `P` the limit that an answer names. Terms for underflow are left out.
The old clauses are in `rattle/fixed_duration/specs/Motion.antt` before commit 1390cda, the new ones in [`Contract.antt`](../rattle/fixed_duration_general/specs/Contract.antt).

| What | Old promise, and its clause | Promise now, and its clause |
|---|---|---|
| position at the end | within `2⁻⁴⁶ V T` (`Arrived`) and `2⁻⁴⁴ w T` (`Measured`) of `D` | within `2⁻⁴² V T` (`course`, twice) and `2⁻⁴² P T² + 2⁻⁵⁰ (abs v0 + abs vf) T` (`reach`, twice), both in `Drives`. In terms of the move: `2⁻³⁴ abs D` from rest to rest, `2⁻²⁷ S` otherwise ([proved](fixed-duration-general.md#errors-relative-to-the-motion)) |
| speed at the end | within `2⁻⁴⁷ V` (`Arrived`) and `2⁻⁴⁵ w` (`Measured`) of `vf` | within `2⁻⁴³ V` (`pacing`) and `2⁻⁴³ P T` (`speeding`), both in `Drives`. In terms of the move: `2⁻³⁶ abs D / T` from rest to rest, `2⁻²⁸ S / T` otherwise |
| speed limit at every instant | `V` exactly (`Held` in `Row`) | `(1 + 2⁻⁴³) V` (`Follows` in `Drives`) |
| largest speed on the way | at most `4 w` (`Held` in the row of `Measured`) | only the speed limit |
| a refusal: no motion ends this near `D` | `2⁻⁴⁷ abs v0 T`, `2⁻⁴⁷ abs vf T` and `2⁻⁴⁸ abs D` (`Margin` in `Impossible`) | the smaller of `2⁻⁴⁴ a T² + 2⁻⁵² (abs v0 + abs vf) T` and `2⁻⁴⁴ V T` (`Unreached`). That is less when `a T` is below about an eighth of the end speeds, for a joint that passes through |

The form of an answer differs as well: the old one was one row of at most eight phases with the jerk `J`, `0` or `−J`, the new one is a mix of two rows. These are the contracts. The program itself is
much closer than it promises: in 5,946 random moves from rest to rest it missed `D` by at most `2⁻⁵¹ abs D`.

## Which durations are possible

A motion is what [position-jerk-state-1dof.md](position-jerk-state-1dof.md) calls one ([`Moves`](position-jerk-state-1dof.md#real-motions-in-antt)
there): an acceleration within `±A` that changes at most at the rate `J` and is zero at both ends, whose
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

## No gaps

The durations that are impossible for one reason have no gaps: if `T₁ < T₂` are both `Far` for a joint, so is every
real number in between, and likewise for `Short` and `Near`. The reason: a hold at the peak turns a motion of duration `T` into one of any longer duration, which goes further if the
peak speed is positive. For a negative peak, the two-ramp displacement is convex in the peak.

Over the reals, Lean proves that the impossible durations have no gaps (`Blocked.zero_domain_mono`,
`zero_far_between`, `zero_blocked_two`, at `J = 1`). It does not prove the criterion of *Which durations are possible*
in the form above: that proof was removed on 2026-12-25 because no other proof or program used it.
`FixedDuration.feasible_iff` decides by other comparisons whether a motion of duration `T` exists, for any jerk limit
and any end accelerations. These theorems are about real numbers and are not joined to any program.
