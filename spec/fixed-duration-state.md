# Spec: a given duration for joints that are controlled one level lower

[fixed-duration-general.md](fixed-duration-general.md) answers position control with a jerk limit: a motion of **exactly** a given
duration, or that there is none. A group that arrives together can also have joints of three other kinds. This file is
about them. Two of them are the same problem.

| Joint | `x` | from `u` to `w` | limit `M` on `\|x\|` | limit `R` on its rate | its integral `D` |
|---|---|---|---|---|---|
| position control, no jerk limit | the speed | `v0`, `vf` | `v_max` | `a_max` | `pf − p0` |
| velocity control, jerk limit | the acceleration | `a0`, `af` | `a_max` | `j_max` | `vf − v0` |

The third, velocity control without a jerk limit, needs one acceleration for the whole duration: `(vf − v0) / T`.

**Status.** Implemented and proved in [`rattle/fixed_duration_state`](../rattle/fixed_duration_state/NOTES.md).

## The motion at a duration

A motion of duration `T` is a function `x` with `x(0) = u`, `x(T) = w`, `|x| ≤ M` and `|x(s) − x(r)| ≤ R |s − r|`, whose
integral is `D` (`Changes` in `rattle/velocity_state/specs/Motion.antt`). The answer is a **level**: `x` goes from `u` to
the level `L` at the full rate, stays there, and goes to `w` at the full rate. With `S = R T`, this fits into `T` if
`|L − u| + |L − w| ≤ S`, and then `R` times the integral is

    G(L) = L S − ½ (L − u) |L − u| − ½ (L − w) |L − w|.

`G` grows with `L`, so the level for a given `D` is unique up to levels with no time at them, and found by bisection.

**How far a motion can go.** With `k = S + u + w`, no motion has more than

    H(S) − ½ (u² + w²),   H(S) = k² / 4  if k ≤ 2 M,  and M (k − M) otherwise,

as `R` times its integral, and the level `min(M, k/2)` has exactly that. `H(S)` is the largest `p k − p²` over all `p ≤ M`.
So it is a maximum of straight lines in `S`: it is **convex**. The least integral is the same with all signs turned.

## Which durations are blocked

A duration is impossible in one of three ways, and in each way on **one** interval:

| Way | When | Interval because |
|---|---|---|
| `Short` | `R T < \|w − u\|` | it starts at 0 |
| `High` | `H(R T) < R D + ½ (u² + w²)`: even the furthest motion falls short | `H` is convex |
| `Low` | the same with `D, u, w` turned | the same |

Everything here is a polynomial in the inputs, so the program decides each way **exactly**, without a tolerance. Let `T⁻` be
the binary64 number before `T`. A word `T` counts as blocked in the way `High` if both `T⁻` and `T` are: then, because `H` is convex, so is
every real duration between them. A possible duration may lie strictly between two binary64 numbers and be isolated: from
`u = 1` to `w = 2` over `D = 1/2` with `R = 3` and `M = 5` the straight ramp takes `1/3`, and every other motion takes `5/3` or
more. Then the word after `1/3` is answered.

The third kind of joint is blocked only in the way `Short`: `a_max T < |vf − v0|`.

## A limit for each direction

`step_both` takes two limits on `x`, `−L ≤ x ≤ M`, for velocity control of a joint that speeds up and slows down at different rates. The rate `R` is the same both ways. Only one thing changes: the furthest motion has the level
`min(M, k/2)` as before, and the least one the level `−min(L, k'/2)`, with `k'` the `k` of the signs turned. So `High` is decided with `M` and `Low` with `L`, each still on one interval, and the answer keeps to the limit of its direction. With `L = M`
it is the answer for one limit, which the program computes this way. Reason: the group under a protective stop, and joints that follow a speed, need these limits too.

`u` and `w` have to be within the two limits, and `L` in the range of `M`. Position control without a jerk limit is not asked this way: two acceleration limits are two rates there.

## Input

| Number | Accepted |
|---|---|
| the start and the target of the integral | finite; `D` is their exact difference |
| `M`, `R` | in `[1e-6, 1e9)` |
| `u`, `w` | finite, within `±M` |
| `T` | finite, in `[0, 7000]`; `−0.0` is the duration `0`, and `T⁻` is `0` for it |

Everything else is `ErrorInvalidInput`, and nothing else is.

## The answer

A direction and one binary64 number `δ ≥ 0`: the level is `L = u + δ`, or `L = u − δ`. For the third kind, `δ` is the size of the acceleration.

1. The motion lasts exactly `T`: the time at the level is what the two ramps leave, and it is not negative.
2. `|x| ≤ M` and the rate `R` hold exactly, at every instant. `x` starts at `u` and ends at `w` exactly.
3. The integral misses `D` by at most `δ⁺ T + ½ (|u| + |w|) (T − T⁻)`, and on one side only. `δ⁺` is the distance from `δ` to the next
   binary64 number, at most `2⁻⁵² δ + 2⁻¹⁰⁷⁴`. So the error is a share of the motion itself and never of a limit. The second
   part is what the end states cover in the rounding step of the duration. **No larger `δ` fits:** with the next binary64 number the
   motion does not fit into `T`, or passes `M`, or ends beyond `D`. So `δ` is the largest number that does not pass the target; the next one can end nearer to it, on the other side. Without this a joint that already moves could ignore a small change
   of `D`, up to the second part.
4. For the third kind: the acceleration is within `a_max`, and the speed misses `vf` by at most `δ⁺ T`. With the next number the acceleration
   is above `a_max`, or the speed ends beyond `vf`. If `vf = v0` the acceleration is `0`, also for `T = 0`, where any acceleration ends at `vf`.
5. **`ErrorImpossible` is truthful:** no real duration in `(T⁻, T]` has a motion that ends exactly on target.

| Wrong program | Clause that it breaks |
|---|---|
| does not move | 3: `δ = 0` allows an error of `2⁻¹⁰⁷⁴ T`, and the part of the end states |
| answers a `T` that is too short for the change of `x` | 1 |
| goes to a level beyond `M`, or ramps faster | 1 and 2 |
| goes the wrong way | 3 |
| keeps the speed 1 for 1 s where `D = 1 + 2⁻⁵³` | 3: a larger `δ` fits |
| names the acceleration `a_max` for `T = 0` | 4 |
| refuses a possible duration | 5 |
| stops its search too early or late | the group's `Shortest` in [duration-settings.md](duration-settings.md) |

## Steps

| Search | At most |
|---|---|
| the number `δ` | 63 |
| the end of one blocked interval | 63 |
| ways that a joint is blocked, each left for good | 3, and 1 for the third kind |

## The program, for tests

```
fixed_duration_state_cli     in:  id level P Q u w M R T  |  id ramp P Q R T
                             out: id ok DIRECTION δ  |  id ErrorInvalidInput  |  id ErrorImpossible
```

`P` and `Q` are the start and the target of the integral, `ramp` is the third kind, and `DIRECTION` is `1` or `-1`.
