# Spec: a joint in a given duration, and several moving joints together, with any end accelerations

One joint moves from `(0, v0, a0)` to `(D, vf, af)` under limits `V, A, J` on speed, acceleration and jerk, and takes
**exactly the duration `T` it is given**, or the answer says that it cannot. With it, several joints that are already
moving and already accelerating are brought to their targets at one common time.

[fixed-duration.md](fixed-duration.md) is the same problem with zero acceleration at both ends. This file removes that
restriction. The mathematics is in [position-jerk-general-1dof.md](position-jerk-general-1dof.md),
[sync-ndof.md](sync-ndof.md) and *The motion at a given duration* of [many-axes-modes.md](many-axes-modes.md).

**Status.** Both are implemented and proved: one joint in [`rattle/fixed_duration_general`](../rattle/fixed_duration_general/NOTES.md), several in
[`rattle/moving_axes_general`](../rattle/moving_axes_general/NOTES.md).

## The motion at a duration

A motion is `Motion` of the one-axis general problem: an acceleration within `±A` that changes at most at the rate `J`,
from `a0` to `af`, whose integral is a speed within `±V` from `v0` to `vf`, whose integral covers `D`.

At a duration `T` there is one motion that goes furthest and one that goes least far, or there is no motion at all
(`FixedDuration.reach_isGreatest`, `motion_iff`). Every distance between the two is reached by **mixing** them: with the
weight `m` in `[0, 1]`, the position, speed, acceleration and jerk at each instant are `1 − m` times those of the least
motion plus `m` times those of the furthest one (`FixedDuration.between`). Mixing keeps every limit and both end states.

With zero end accelerations a family of motions with eight phases would be enough. It does not reach nonzero ones. The mix does. Its jerk changes where
one of the two rows changes its jerk, so it has at most 13 phases.

## One joint

Input: `D, v0, a0, vf, af, V, A, J, T` in binary64. Accepted: the inputs of position-jerk-general-1dof.md (all finite,
`V, A, J` in `[1e-6, 1e9)`, end states within the limits, both directional conditions), and `0 ≤ T ≤ 7000`. Everything
else is `ErrorInvalidInput`, and nothing else is.

**The answer** is an acceleration `P`, a *row* for each of the two motions, and the weight `m`. It has one of two forms.

* **Apart.** The joint first removes `a0` at the full jerk, at the end it builds up `af` at the full jerk, and between
  the two *end ramps* it drives a *middle* that starts and ends without acceleration. The end ramps are exact, and `P`, `m` and
  the rows are those of the middle alone.
* **Whole.** `P`, `m` and the rows are those of the whole motion. This form is only allowed if there is no such middle
  (guarantee 7).

The middle is a problem of its own, with `b = |a0|/J` and `f = |af|/J` for the durations of the end ramps:

| | |
|---|---|
| duration | `T' = T − b − f` |
| speeds | `v0' = v0 + a0 b/2` and `vf' = vf − af f/2`, which the directional conditions keep within `V` |
| distance | `D' = D − (v0 b + a0 b²/3) − (vf f − af f²/3)` |
| accelerations at its ends | `0` and `0` |

With `a0 = af = 0` the middle is the whole motion. A row is

    jerk +J up to the acceleration p | hold h | jerk −J down to −z | hold k | jerk +J up to the end

or its mirror image, with a cruise at acceleration zero in the middle if it reaches the
speed limit. The row of a middle starts and ends at the acceleration `0`. `P, p, z, h, k, m` are binary64 numbers. **One length is not returned:** one of the two holds, or the
cruise when there is one, is what the other phases leave of `T`. So each row lasts exactly `T`, by definition and not up to rounding, and
the durations of different joints are the same number.

**Guarantees of the form *whole*,** for the exact values of the numbers. `T⁺` is `T + 2⁻¹⁰²² (1 + 1/J)`: the duration, and a little for underflow.

1. In each row every phase has a length `≥ 0`, and they add up to exactly `T`.
2. At **every instant** the acceleration is within `P` and the speed within `(1 + 2⁻⁴³) V`, for each row and for the mix.
   The jerk of a row is `J`, `0` or `−J`, so that of the mix is within `J`.
3. At the end of the mix the acceleration is exactly `af`, the speed is within `2⁻⁴³ min(P T⁺, V)` of `vf`, and the position within
   `2⁻⁴² P T⁺² + 2⁻⁵⁰ (|v0| + |vf|) T⁺` of `D`, and also within `2⁻⁴² V T⁺`.
4. `T` has room for the change of state: some motion within the limits, of a duration above the binary64 number before
   `T` and at most `T`, goes from `(v0, a0)` to `(vf, af)`. It may end anywhere.
5. `P ≤ A`, and `P/2` is at most `|a0| + J T` or `|af| + J T`: up to the factor 2, no more than the jerk limit lets a motion of
   this duration reach.
6. **`P` is needed:** `P/2` is at most `|a0|` or `|af|`, or no motion of a duration in the step to `T` whose acceleration stays within
   `P/2` ends within `2⁻⁴⁴ (P/2) T⁺² + 2⁻⁵² (|v0| + |vf|) T⁺` of `D`, or within `2⁻⁴⁴ V T⁺`, whichever is less.

In 5 and 6, `P/2 ≤ 2⁻⁴⁰⁰` is also allowed: no lower limit is tried.

7. **There is no middle:** no motion of exactly the duration `T'` within the limits, from `v0'` to `vf'` and without acceleration at
   its ends, ends within `2⁻⁴⁴ a T'⁺² + 2⁻⁵² (|v0'| + |vf'|) T'⁺` of `D'`, where `a` is the smaller of `A` and `J T'`, or within
   `2⁻⁴⁴ V T'⁺`, whichever is less. If `T' < 0` there is none.

8. **`P` is not halved again,** for a reason that can be computed: `P < 2⁻³⁹⁹`, or `P/2` is below `|a0|` or `|af|`, or the solver described below finds no motion with
   the limit `P/2`. It finds one whenever 6 says that there is one, and also some whose end is a little further off. So for a target just beyond reach, where 6 is met by many
   `P`, this one keeps `P` near what the solver needs.
9. **The solver finds no middle either:** `T' < 0`, or it finds none with the limit `A`, halved for as long as it stays at least `J T'`. It finds one whenever 7 says that there is
   one, and also for a target a little further off.

**Guarantees of the form *apart*.** The middle has 1 to 6 and 8 for its own numbers `D', v0', 0, vf', 0, T'`, where the step to `T'` is `T'` alone. So `P/2` is at most `J T'`,
and no middle within `P/2` arrives. For the motion from `(v0, a0)` to `(vf, af)`, end ramps included:

1. In each row every phase has a length `≥ 0`, and they add up to exactly `T`.
2. At every instant the acceleration is within `A` and the speed within `(1 + 2⁻⁴³) V`, for each row and for the mix. In the middle the
   acceleration is within `P`.
3. At the end of the mix the acceleration is exactly `af`, and the speed is off by no more than that of the middle, so by `2⁻⁴³ min(P T'⁺, V)`. The
   position is off by no more than that of the middle and what this error of the speed covers in the last ramp:
   `2⁻⁴² P T'⁺² + 2⁻⁵⁰ (|v0'| + |vf'|) T'⁺ + 2⁻⁴³ P T'⁺ f`, and also `2⁻⁴² V T⁺`.

Guarantee 4 is there because 1 to 3 alone would let a program answer a `T` that is
too short, when the change of speed is less than the tolerance. It allows a duration one binary64 number below `T`
because some feasible durations are isolated. With `D = v0 = vf = 0` and `a0 = af`, the only durations below
`4 a0/J` may be `0`; with `a0 < af` it can be the single duration `(af − a0)/J`, which is seldom a binary64 number.

**`ErrorImpossible` is truthful, for the whole step and with a margin:** no motion of any duration above the binary64
number before `T` and at most `T` ends within `2⁻⁴⁴ a T⁺² + 2⁻⁵² (|v0| + |vf|) T⁺` of `D`, where `a` is the smaller of `A` and
`max(|a0|, |af|) + J T`, or within `2⁻⁴⁴ V T⁺`, whichever is less. The step is there for durations so short that the distance between two binary64 numbers is no longer a small part of
them.

So the two answers exclude each other up to the tolerances, and a wrong program is caught by one of the clauses:

| Wrong program | Clause that it breaks |
|---|---|
| never moves, or moves another distance | 3 with 6, unless the acceleration that the way needs is below `2⁻³⁹⁹` (see below) |
| stands still because the change of speed is small | 3 (the end acceleration is exact) or 4 |
| names a large `P` so that its errors are allowed | 5 or 6, and for a target just beyond reach 8, or 9 for the form *whole*; targets that only a whole motion reaches stay open (see *Why 9 is there*) |
| removes `a0`, then stands still, and names `P = 2 abs a0` | 7 for the form *whole*, 3 with 6 of the middle for the form *apart* |
| names a form that does not exist | a row has a number from `0` to `5`, and both rows have the same form |
| takes another duration | 1 |
| ignores a limit | 2 |
| refuses valid input | `ErrorInvalidInput` is exact |
| refuses a possible duration | `ErrorImpossible` is truthful |
| does not return | the function is total |

## Errors relative to the motion

An allowed error must be a share of the motion, never of a limit. The first contract had errors that were shares of `V`. Under limits near
`1e9` a joint that never moves met it, if `D` was about `1e-5`.

The size of a motion is not in the input: `D` can be small because the joint hardly moves, or because it goes far and comes back. What
every motion to the target has in common is the acceleration that it needs. That is `P`. Without guarantee 5, `P` could be as large as
`A` for a target that no motion reaches. Without 6, it could be so for every target. No term has `V`, `A` or `J` alone, except the speed limit in 2: a
motion that comes this close to `V` has that size.

**Why the shares of `V` and `V T⁺` are there too.** A share of `P T⁺²` is not enough on a long cruise. There the acceleration lasts for a small part of the
time, so `P T²` is much larger than the way. For `V = 1`, `T = 7000` and `A = J = 9.9·10⁸` the second contract let a joint that never moves
answer a target 20 % beyond reach. No motion goes further than `V T`, and no speed is above `V`. So each error is held to a share of both sizes, and
the smaller one counts. The bound by `V` can only refuse more answers: under limits near `1e9` the share of `P T²` is still the smaller one on small moves.

**Why the end ramps are set apart.** `P` cannot be below `|a0|` or `|af|`. Under a large jerk limit an end acceleration lasts for a very
small part of the time, so `P T²` says nothing about the motion. For `a0 = 131072`, `v0 = −16`, `V = A = J = 2²⁹` and `T = 7000`
the third contract allowed an error of 0.85 m. A program that only removes `a0` and then stands still met it for `D = 0.85`, in the wrong
direction. It was not only the contract. The program mixed two rows with `P > |a0|` whose ends are 10¹³ m apart, and one step of the weight
is a millimetre there. For `D = 10⁻⁴`, `a0 = 10⁶`, `V = A = J = 9·10⁸` and `T = 7000` it missed the target by 0.33 mm. The middle has no
acceleration at its ends, so its `P` goes down to what the way between the end ramps needs, and the ends of its two rows
come together.

**When there is no middle,** `P T²` is a size of the motion. Then the way is about as far as `A`, or the jerk limit, or the speed limit allows
in the time, or the change of speed takes all of the time, or the end ramps do, up to a factor that does not depend on the limits.

**What the contract leaves open.** `P/2 ≤ 2⁻⁴⁰⁰` is allowed without a reason, so a joint may stand still if its way is below about
`2⁻⁴⁰⁰ T²`: `2⁻³⁷⁵ m` for `T = 7000`.

**Why 8 is there.** If `D` is beyond the furthest motion but within the tolerance, 6 is met by every `P` whose half falls short of `D` by the margin. On a long cruise
that can be a much larger `P` than the motion has. The errors stay bounded, since the shares of `V` and `V T⁺` hold as well. But with such a `P` an answer could ignore a
change of the end speed below `2⁻⁴³ V`. For `v0 = V = A = J = T = 1`, `vf = 1 − 2⁻⁴⁴` and `D = 1 + 2⁻⁴⁴` a joint that keeps the speed `1` meets 1 to 7 with `P = 1`
([proof](../tests/attacks/fixed_duration_general/proofs/Keeps.antt)). The program always halved further: it answers `P = 1/4` and slows down. Guarantee 8 says so, and refuses `P = 1`.

**Why 9 is there.** In the form *whole* 8 stops at `|a0|` and `|af|`. So a joint with an end acceleration could do the same in that form, if the target was just beyond the reach of a
middle, where 7 is silent: 7 speaks of half the tolerance only. For `D = 8.47916666666715`, `v0 = 0.875`, `a0 = 0.5`, `vf = 1 − 2⁻⁴³`, `af = 0`, `V = A = J = 1` and `T = 8.5` a joint that
removes `a0` and then keeps the speed `1` meets 1 to 8 with `P = 0.5`, because `P/2` is below `a0`. It ignores the whole change of the end speed. The solver finds a middle there, the program answers *apart*, and
9 refuses the form *whole* ([proof](../tests/attacks/fixed_duration_general/proofs/Whole.antt)).

*What stays open.* Every target that a whole motion reaches and no middle does. There the form *whole* is right, 7 and 9 say nothing more, and 8 stops at `|a0|` and `|af|`. So `P` can be up to twice the larger of the two, and an
answer may ignore a change of the end speed up to `2⁻⁴³ min(P T⁺, V)`, although an exact motion may exist. All the bounds of 1 to 6 hold there as well. These targets can span a share of `V (b + f)`: a middle
has to start and end without acceleration, and a whole motion can keep `a0` for a while and get further. For `D = 8.15`, `v0 = a0 = 0.5`, `vf = 1 − 2⁻⁴³`, `af = 0`, `V = A = J = 1` and `T = 8.5` a middle gets to about `8.06` only, and a
motion that ends at the speed `1` meets 1 to 9 with `P = 0.5`. The same two rows do so for targets from `8.08` to `8.24`. Only where both forms get equally far, as in the example of 9, is this a thin band, at
most `2⁻⁴² V (b + f)` wide on a long cruise: the tolerance of a middle is a share of `V T'⁺` and that of a whole motion one of `V T⁺`.

**From rest to rest** the errors are a share of the distance itself, for every program that meets 1 to 7: the end misses `D` by at most `2⁻³⁴ |D|`, and the
speed there is at most `2⁻³⁶ |D| / T`, but for `P/2 ≤ 2⁻⁴⁰⁰` and for `T` below `2⁻¹⁰²² (1 + 1/J)`. If `|D|` were below `P T²/64` and `V T/128`, a motion within `P/2` would arrive, which 6
rules out ([proof](../tests/attacks/fixed_duration_general/proofs/Rest.antt)).

**For any states at the ends** the same argument gives a share of the numbers of the problem ([proof](../tests/attacks/fixed_duration_general/proofs/Ends.antt)). With
`S = |D| + (|v0| + |vf|) T + (|a0| + |af|) T²` the end misses `D` by at most `2⁻²⁷ S`, and `vf` by at most `2⁻²⁸ S / T`. `S` can be much larger than the motion's own change, for example when a
fast joint slows down a little. The second bound is for that case. Let `C = |D − v0 T| + |vf − v0| T + (|a0| + |af|) T²`, which is `0` for a joint that only
keeps its speed. If `|v0| T + 512 C ≤ V T`, so that the joint is not close to the speed limit, the end misses `D` by at most `2⁻³¹ C + 2⁻⁴⁹ (|v0| + |vf|) T`, and `vf` by at most `2⁻³³ C / T`. For
the form *apart* this second bound and its condition are in the numbers of the middle, and the position has `2⁻⁴¹ |af| T'²` more. The exceptions are the same as from rest to rest, and a middle shorter
than `2⁻¹⁰²² (1 + 1/J)`.

**The term with the speeds** in the position is a few rounding steps of `T` times the speeds of the motion. `T` is a binary64
number, and a joint that passes at the speed `v0` is `v0` times further on for each unit of time. When its only possible duration lies
between two binary64 numbers, no answer is closer. The end speed gets no such term, so a joint that passes at a high speed must not
ignore a small change of it.

**How.** First the limit `A` is halved, without asking, as long as it stays at least `max(|a0|, |af|) + J T`: no motion of this duration loses
anything by that. One call of the solver then tells whether there is a motion. If there is, the same is done for the middle, with `J T'` for
the bound. If there is a middle, its limit is halved again as long as there still
is one, and the last is `P`. For the middle these halvings may start with a guess in binary64 of how many there will be: the solver is asked at that limit first, and goes on from there
if it finds a motion. If it finds none, it starts again without the guess. So `P` is a limit with a motion at `P` and none at `P / 2`, and usually needs two calls of the solver instead of one for each halving.
The answer can depend on the guess where the target is within a rounding error of the edge of the tolerance: the solver can refuse a middle at the first limit and find one at the guess. Then the answer is that middle, and without the guess
it would be a whole motion, or a middle with a larger `P`. Both meet everything stated here. The refusal at the next half is 8, and the proof of 6. If there is none, that refusal is 9, and the proof of 7, and the limit of the whole motion is halved instead, down
to `max(|a0|, |af|)`. A halving takes 1 from the exponent, and it stops at
`2⁻⁴⁰⁰`, so below `10⁹` there are at most 429 of them for one form, and the solver is called at most 432 times. The rows go only as far as the motion needs, so their rounding errors, and that of
the weight, are small against it.

**Wrong programs that must be refused,** each kept as a test under limits of `9e8`: never moves; moves the wrong way; ignores a
small change of speed, from rest and while passing at speed; ignores a small distance while passing at speed; names a `P` that is not needed. And two on a cruise of 7000 s under limits of `9.9e8`: never
moves, and answers a target 4 % beyond reach. And with a large `a0` under large limits: removes `a0` and stands still, in both forms and with
each `P` that the form allows, and names the form *whole* although there is a middle. Three more are kept as proofs in
[`tests/attacks/fixed_duration_general`](../tests/attacks/fixed_duration_general/src/gaps.rt): keeps its speed for a target just beyond reach, in both forms, and answers several joints with a `T` that the solver for one joint refuses.

## Several joints

Input: `n ≥ 1` joints, each `D, v0, a0, vf, af, V, A, J` as above. The answer is one duration `T`, a binary64 number, and
one answer as above for each joint.

1. **Together:** every joint has the guarantees above for this one `T`.
2. **No later than the optimum, to rounding:** every real number that is a duration of motions of all joints that end
   exactly on target is larger than the binary64 number just below `T`. In particular
   `T ≤ (1 + 2⁻⁵²) T_sync + 2⁻¹⁰⁷⁴`, with the synchronized optimum `T_sync` of sync-ndof.md.
3. **`ErrorTrajectoryDuration` is truthful:** every common duration is more than `7000 s`.
4. `ErrorInvalidInput` exactly for an input outside the range, or no joint.
5. **`T` can be asked again:** the solver for one joint has an answer for every joint at `T`, so `motion_of_exactly_this_duration` below refuses none of them.

Only one side is bounded: `T` can be earlier than `T_sync` when every joint arrives within its
tolerances without an exact common duration. How much earlier has no small bound, because the least duration of a joint can jump. For `D = 1.875 − 10⁻¹³`, `v0 = 1`, `vf = 2`,
`a0 = af = 0`, `V = 3`, `A = 1`, `J = 4` the answer is `1.25` s, where the joint ends `10⁻¹³` off the target. A motion that ends exactly on it takes about `5.27` s.

**Two functions for other crates**, under the names that [many-axes-modes.md](many-axes-modes.md) asks for:

* `least_common_duration`: a `T` alone, or the error, with guarantees 2 to 5. The guarantees do not say that this `T` is that of the answer above: next to a jump they admit both durations. The
  program finds both with the same search.
* `motion_of_exactly_this_duration`: for one joint and a duration, the answer of the first part of this page with all its guarantees. It is not
  `ErrorImpossible` exactly for the durations at which the joint is answered. So a caller who has `T` from the first function can prove that
  the second one gives a motion. The guarantees alone do not say that: between half the tolerance and twice the tolerance they allow both a motion and
  a refusal.

And `step`, one move of the search described below: the answers at `T`, or the next `T` to ask for. It is for a search that starts at a later
duration or asks only for some of them. No common duration is skipped, and the count of ways that are left, at most `16 n`, falls.

## How it is found

**One joint.** Remove the end accelerations by extending the motion to acceleration zero at both ends. In the direction
in which the extended end speed is the larger one, every duration belongs to one *level* `y`, the lower switch and its
hold together, and the furthest motion of that duration is the profile of that level (`Level.farthest`). The duration
grows with the level. A level is *open* if its profile starts at `a0` or above and ends at `af` or below in the sense of
its last ramp. The levels that are not open are those below `−af`, and those strictly between `−√g` and `√g` for one
number `g` of the end states. Which of these holds at `T`, and whether the profile passes the speed limit, are signs of
`q + s √w` for exact numbers, so they are decided without rounding. Then the row is rounded, and the last length is left
to `T`. The least motion is the furthest one of the mirrored joint. Where the two rows end is computed exactly. `D` beyond
one of them by more than the tolerance is refused, and otherwise the weight is found by bisection.

**The reasons.** Inside the program a refusal has a reason, and it is proved what the reason means for every motion of a
duration in the step to `T`, wherever it ends. `margin` is the one of `ErrorImpossible`.

| Reason | Meaning |
|---|---|
| `Never` | there is no motion with this change of state |
| `Far` | every motion ends before `D`, by more than `margin` |
| `Near` | every motion ends beyond `D`, by more than `margin` |

The search below needs them, to know which direction falls short. The caller of one joint sees only `ErrorImpossible`.

**Several joints.** Start at `T = 0`. While a joint refuses `T`, move `T` to the first binary64 number at which that joint is no longer
blocked in the same way, and ask all joints again. No common duration is skipped. This asks only whether there is a motion, one call of the
solver for each joint. The limits `P` are halved once, at the last `T`.

*The way a joint is blocked* is a direction, the furthest or the least motion, and the class of `T` in it:

| Class of `T` | In terms of the level `y` of that duration | Blocked |
|---|---|---|
| `Short` | before the first level | always |
| `Gap` | between the durations of `−√g` and `√g` | always |
| `Held`, `HeldPast` | `y < 0` and the peak is held at `A`; before and after the area turns | if the motion falls short of `D` |
| `Ramp`, `RampPast` | the same with a peak below `A` | if it falls short |
| `High` | `y ≥ 0` | if it falls short |
| `Other` | the duration of a single ramp | one number at most |

Each class is an interval of durations. In each class the distance of the furthest motion has no maximum inside: if it is below
`D` at two durations, it is below `D` between them. So **the durations at which a joint is blocked in one way are an interval**, if "falls short" is decided
exactly. It is: the distance at exactly `T` is `q + s √w`, or in a cruise a number less two such roots, so its comparison with `D` needs no rounding.

**The number of steps.** A joint can be blocked in 16 ways, 8 classes in 2 directions, and each is left at most once. So for `n` joints `T` moves
at most `16 n` times. Each move is a search over the binary64 numbers up to 7000 s: at most 12 tests from a guess, then a bisection of at most 63 steps. None of them calls the solver. The solver is called
at most `n (16 n + 1)` times on the way, and at most `431 n` times at the end, for the middles, the guesses and the halvings. (An older program asked the
rounded solver in its bisection. Next to the target its answers could change back and forth, so the number of its steps had no known bound.)

This differs from `SyncSearch.tSync_isLeast_search`, which picks the least of finitely many candidate roots. Those are
roots of polynomials, and comparing them across joints exactly is an open question of many-axes-modes.md. The search over
binary64 numbers does not need it, because the answer is a binary64 number.

## The programs, for tests

```
fixed_duration_general_cli   in:  id fixedgeneral D v0 a0 vf af V A J T
                             out: id ok P m ROW ROW  |  id ErrorInvalidInput  |  id ErrorImpossible
moving_axes_general_cli      in:  id movinggeneral n (D v0 a0 vf af V A J) × n
                             out: id ok n T (P m ROW ROW) × n  |  id ErrorInvalidInput 0  |  id ErrorTrajectoryDuration 0
                             with --exact, for each answer T > 0:  id exact QUESTIONS LEFT, LEFT being those that the enclosures leave to exact numbers
```

The first `ROW` is the least motion and the second the furthest one. A `ROW` is `sign n p z h k`: the sign of the first
jerk, which length is left out (`0` the first hold, `1` the cruise, `2` the second hold), and four numbers. In the form *apart* `n` is 3 larger, and
the row is that of the middle: the end ramps come before and after it. `h` and `k` are
`J` times a length, and `0` for the one that is left out.

## Not covered

* Directional conditions that fail, so states that must leave the limits first ([limits-and-durations.md](limits-and-durations.md)).
* Phase synchronization, joints without synchronization, velocity control, minimum and discrete durations
  ([many-axes-modes.md](many-axes-modes.md)).
* That a common duration always exists below 7000 s.
