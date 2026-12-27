# Spec: a joint in a given duration, and several moving joints together, with any end accelerations

One joint moves from `(0, v0, a0)` to `(D, vf, af)` under limits `V, A, J` on speed, acceleration and jerk, and takes
**exactly the duration `T` it is given**, or the answer says that it cannot. With it, several joints that are already
moving and already accelerating are brought to their targets at one common time.

[fixed-duration.md](fixed-duration.md) is the same problem with zero acceleration at both ends. This file removes that
restriction. The mathematics is in [position-jerk-general-1dof.md](position-jerk-general-1dof.md),
[sync-ndof.md](sync-ndof.md) and *The motion at a given duration* of [many-axes-modes.md](many-axes-modes.md).

**Status.** Both are implemented and proved: one joint in [`rattle/fixed_duration_general`](../rattle/fixed_duration_general/NOTES.md), several in
[`rattle/moving_axes_general`](../rattle/moving_axes_general/NOTES.md).
One joint with [different limits in each direction](#one-joint-with-different-limits-in-each-direction) is in the same
crate: two rows in binary64 that pass an exact test, or the answer that no motion of the duration ends near the
target.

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
                             in:  id movingdirectional n (D v0 a0 vf af v_min v_max a_min a_max J) × n
                             out: the same, or  id ErrorUndecided i T
                             with --exact, for each answer T > 0:  id exact QUESTIONS LEFT, LEFT being those that the enclosures leave to exact numbers
```

The first `ROW` is the least motion and the second the furthest one. A `ROW` is `sign n p z h k`: the sign of the first
jerk, which length is left out (`0` the first hold, `1` the cruise, `2` the second hold), and four numbers. In the form *apart* `n` is 3 larger, and
the row is that of the middle: the end ramps come before and after it. `h` and `k` are
`J` times a length, and `0` for the one that is left out.

## Not covered

* Directional conditions that fail, so states that must leave the limits first ([limits-and-durations.md](limits-and-durations.md)).
* Limits per direction for several joints are [at the end of this page](#several-joints-some-with-different-limits):
  the request `movingdirectional`.
* Phase synchronization, joints without synchronization, velocity control, minimum and discrete durations
  ([many-axes-modes.md](many-axes-modes.md)).
* That a common duration always exists below 7000 s.

## One joint with different limits in each direction

The joint has a limit for each direction: `v_min ≤ v ≤ v_max` and `a_min ≤ a ≤ a_max`, with `v_min, a_min < 0`, and
one jerk limit `J`. It moves from `(0, v0, a0)` to `(D, vf, af)` in exactly the duration `T`, or the answer says that
no motion of that duration exists. The durations of a move can have gaps: a motion of 0 s and motions from 4 s on,
and none between, in the example below. So "impossible" is said of this very `T` and not of the move.

A second request to the same program asks for it:

    id fixeddirectional D v0 a0 vf af v_min v_max a_min a_max J T

**Accepted** are the [inputs of the least-time problem with limits per
direction](position-jerk-directional-1dof.md#accepted-input-range-and-errors) (all finite, the size of every limit in
`[1e-6, 1e9)`, both end states within the limits, and each end state able to remove its acceleration without leaving
the speed limits, the target read backwards) and `0 ≤ T ≤ 7000`. Everything else is `id ErrorInvalidInput`, and
nothing else is.

**With the same limit in both directions**, `v_min = −v_max` and `a_min = −a_max`, the answer is that of
`fixedgeneral D v0 a0 vf af v_max a_max J T` above, with the same guarantees and the same rule for refusing: the
contract for two limits says of such a request what the contract for one limit says, so the one is a case of the
other. That is proved. That the answer is also the same text, bit for bit, is not a clause of the contract, which
allows more than one answer near the edge of its tolerances. It holds because the program calls the same function
with the same words, and a test compares the bytes of 6000 requests.

**With different limits** the answer is written as the answer above, `id ok P m low high`, and a program samples it
as it samples the rows for one limit. It is one of two:

* *Rows of its own.* The form *whole*: the weight `m` and two rows of binary64 numbers, each with one length left
  out (row numbers 0 to 2), so that both rows last exactly `T`. `P` is **the cap on the acceleration limits that the
  move needs**: the larger of the two limits halved `k` times, `P = max(a_max, −a_min) / 2ᵏ`, as often as a motion
  under the cap still ends near the target. The *pair under the cap* is `a_max' = min(a_max, P)` and
  `a_min' = max(a_min, −P)`: each limit as given where its size is at most the cap, and the cap in its place where
  it is larger. So the larger limit is lowered alone until it meets the smaller one, and then both. The row `high`
  is the motion that goes furthest within `[a_min', a_max']`, the row `low`, read in the mirrored direction, the one
  that goes least far. The speed limits are not lowered, as they are not for one limit. `P` is not used to read the
  rows. The guarantees below are for this answer.
* *The answer of narrowed limits* (below): any answer for one limit, with the `P` of that answer, which is at most
  the smaller of `a_max` and `−a_min`, and in either form, *whole* or a middle (row numbers 3 to 5).

For a pair of acceleration limits `[x, y]` write `A(x, y)` for the smaller of `max(y, −x)` and
`max(|a0|, |af|) + J T`, `V` for `max(v_max, −v_min)`, and `T⁺ = T + 2⁻¹⁰²² (1 + 1/J)` as above. The *allowance* of the
pair is

    R(x, y) = 2⁻⁴³ A(x, y) T⁺² + 2⁻⁵¹ (|v0| + |vf|) T⁺   or   2⁻⁴³ V T⁺,   whichever is less.

**The rule** for a pair of acceleration limits: it *refuses* when no motion of exactly `T` within that pair and the
speed limits ends within `R(x, y)/2` of `D`. `R/2` is the margin of a refusal for one limit with `A` and `V` for its
two limits. Write `R` for the allowance `R(a_min', a_max')` of the pair under the cap, and `A` for its
`A(a_min', a_max')`, which is the smaller of `P` and `max(|a0|, |af|) + J T`.

**Guarantees of `id ok P m low high` with rows of its own,** for the exact values of the numbers:

1. In each row every phase has a length `≥ 0`, and they add up to exactly `T`.
2. At every instant the acceleration is within `[a_min', a_max']`, and so within `[a_min, a_max]`, with no
   allowance, and the speed within `[(1 + 2⁻⁴³) v_min, (1 + 2⁻⁴³) v_max]`, for each row and for the mix: each speed
   limit has an allowance of its own size,
   [as for velocity control](velocity-state-1dof.md#binary64-guarantees-with-limits-per-direction). The jerk of a
   row is `J`, `0` or `−J`.
3. At the end of the mix the acceleration is exactly `af`, the speed is within `2⁻⁴³ min(A T⁺, V)` of `vf`, and the
   position within `2 R` of `D`: **the allowance of the cap that the move needs, not of the limits it was given.**
4. `P = max(a_max, −a_min) / 2ᵏ` for a whole `k ≥ 0`, `a_min' ≤ −2⁻⁵⁰⁰` and `2⁻⁵⁰⁰ ≤ a_max'`, both end accelerations
   are within `[a_min', a_max']`, and the rule does not refuse this pair: some motion within it ends within `R/2`
   of `D` (`side_within`, [below](#what-is-proved-and-how-it-is-tested)).
5. **The cap is needed.** One of three holds: `P` is below `2⁻³⁹⁹`, and no lower cap is tried; or `a0` or `af` is
   outside the pair under `P/2`, which is `[max(a_min, −P/2), min(a_max, P/2)]`; or the rule refuses that pair: no
   motion of exactly `T` within it ends within half its allowance of `D`.

**Why a cap on both limits,** and not both limits halved together: a move needs both directions, one to gain speed
and one to lose it, so the acceleration that it needs is bounded by the smaller limit. Two limits that are halved
together keep their ratio. The allowance is that of the larger one, and it is larger than what the move needs by
that ratio: for a move of `1` from rest to rest in `T = 7000` with `a` in `[−1e-6, 8e8]` twice that allowance is
`1.43`, and an answer that stands still is within it. Under the cap the pair for this move is
`[−8.9e-8, 8.9e-8]`, whatever the larger limit is.

**From rest to rest the allowance is a share of the move,** and how large a share follows from 5. Let `a` be the
smaller acceleration limit, `v` the speed limit in the direction of the move, and `c` the least of `P/2`, `a` and
`J T / 4`. Within `±c`, which the pair under `P/2` holds, a motion from rest to rest rises to the acceleration `c` and
back, twice. If its speed `c (T/2 − c/J)` stays within `v` it ends at `c (T/2 − c/J) T/2`, which is at least
`c T²/8`. Otherwise it reaches the speed `v` in less than `T/2`, cruises, and comes down in the same time, so it
ends beyond `v T/2`. The rule refuses the pair
under `P/2`, so `|D|` is larger than the smaller of the two, and `2R` is `2⁻⁴² min(min(P, J T) T⁺², V T⁺)` by its
definition. So

    2R < 2⁻⁴² min(min(P, J T) T⁺², V T⁺) / min(c T²/8, v T/2) · |D|

but for `P` below `2⁻³⁹⁹` and for `T` below `2⁻¹⁰²² (1 + 1/J)`. That is **at most `2⁻³⁴ |D|`, the bound for one
limit ([above](#errors-relative-to-the-motion)), where `P ≤ 4a` and `min(P T, V) ≤ 32 v`**: for a cap of at most
four times the smaller acceleration limit, and where the move is not held up by a speed limit that is far below
the other one. The [checker](../tests/check_fixed_directional.py) holds every answer from rest to rest to the
inequality. No proof checker has read this argument.

Two requests with limits of a similar size, both from rest to rest in `T = 7000` with `v` in `[−9e8, 8e8]`, `a` in
`[−9e8, 8e8]` and `J = 9e8`. With the allowance of the given limits `2R` would be `1.43`:

| `D` | answer with the given limits | with the cap that the move needs |
|---|---|---|
| `1` | standing still was within the allowance | `k = 53`, `a` in `[−1.0e-7, 1.0e-7]`, the end within `1.1e-12` |
| `1e-4` | the answer ended `8.1e-5` short: the weight is one binary64 number between two motions that end `1.2e13` apart | `k = 66`, `a` in `[−1.2e-11, 1.2e-11]`, the end within `1.4e-16` |

A program that names the given limits for these is refused by 5, and one that names the cap and stands still
by 3. With `a` in `[−1e-6, 8e8]`, limits `8e14` apart, the same holds: the cap for `D = 1` is `8.9e-8`, below both
limits, and `2R` is `9.9e-13`.

**What is left of this,** in three places. Each is what the contract says, and none is an error of the program.

*A target next to the furthest motion, with limits far apart.* There `P` is above `4a`: the move needs the smaller
limit in one direction and much more in the other. With `a` in `[−1e-6, 8e8]` as above, no motion from rest to rest
in `T = 7000` ends beyond `24.49999998`:

| `D` | `P` | pair under the cap | `2R / D` | the answer ends off by, of `D` |
|---|---|---|---|---|
| `1` | `8.9e-8` | `[−8.9e-8, 8.9e-8]` | `9.9e-13` | `7.5e-17` |
| `12` | `1.4e-6` | `[−1e-6, 1.4e-6]` | `1.3e-12` | `2.0e-16` |
| `24` | `9.1e-5` | `[−1e-6, 9.1e-5]` | `4.2e-11` | `2.1e-16` |
| `24.4` | `3.6e-4` | `[−1e-6, 3.6e-4]` | `1.7e-10` | `2.2e-17` |
| `24.499` | `0.047` | `[−1e-6, 0.047]` | `2.1e-8` | `1.7e-16` |
| `24.49999` | `2.98` | `[−1e-6, 2.98]` | `1.4e-6` | `6.5e-17` |
| `24.499999` | `2.98` | `[−1e-6, 2.98]` | `1.4e-6` | `3.0e-7` |
| `24.49999998`, the furthest | `2.98` | `[−1e-6, 2.98]` | `1.4e-6` | `3.4e-7` |

The allowance grows as the target nears the furthest motion, and stops at about `1.4e-6` of the move: the rule takes
a cap as soon as a motion under it ends within `R/2` of the target, and the furthest motion under the cap `2.98`
ends `3.4e-7 |D|` before the furthest motion of the given limits, which is within `R/2` of that cap. In the last two
rows that motion is the answer. **So a target within about `1e-6` of the furthest motion can be missed by up to
`3.4e-7` of the move, although the given limits reach it.** The same happens where the speed limit of the
direction ends the reach and the other speed limit is far larger: with `v` in `[−8e8, 1e-6]` and `a` in `[−8e8, 8e8]`
the furthest motion ends just below `0.007`, `2R` is `2.9e-7 |D|` for `D = 0.00699999`, and a target within `1e-9` of
the furthest motion is missed by `2.0e-7 |D|`. Where `P ≤ 4a` and `min(P T, V) ≤ 32 v`, what is lost in this way is
within the `2⁻³⁴ |D|` above.

*End accelerations.* The cap is not lowered below them (5), and different limits have
no form *apart*, which for one limit removes `a0` and builds up `af` at the full jerk and lowers the limit of the
middle alone. So a small move that starts or ends with a large acceleration has the allowance of that acceleration:
with `a0 = 1` and `D = 1e-4` under `a` in `[−9e8, 8e8]` as above, the pair is `[−1.7, 1.7]`, `2R` is `1.9e-5`, and the
answer ends `4.2e-9` from the target. With a larger one the allowance can exceed the move: with `v0 = −16` and `a0 = 2¹⁷` over
`D = 0.85` in 7000 s under `v` and `a` in `[−2²⁹, 2²⁸]` with `J = 2²⁹`, `2R` is `0.854`. Two rows that remove `a0` and
then stand still pass the test there, `0.85` from the target. The answer of the program ends `7.1e-5` from it.

*Speeds at the ends.* The inequality above is for a move from rest to rest. With speeds at the ends the allowance
is `2R` as defined, and no share of `|D|` is stated: `D` can be small against the way that the speeds cover in `T`.

**`id ErrorImpossible`** says that no motion of exactly `T` within the exact limits ends within `R(a_min, a_max)/2`
of `D`: the rule refuses the given pair. For different limits this is the whole rule, in both directions: the
program refuses exactly when no such motion exists, with one exception that only turns a refusal into an answer
(*narrowed limits*, below). `R/2` is the margin of the refusal for one limit, so **the rule for "impossible" uses
the same allowance on both sides** of the line between equal and different limits.

**It is said of exactly `T`**, and that is a decision. The possible durations of a move can be single numbers, and
such a number need not be a binary64 number. Then no request has it, and the binary64 number before it and the one
after it are both refused, rightly: no motion takes either duration. An example: from the speed 0 and the
acceleration 1 to the speed 0.5 and the acceleration 2, over `D = 2/27`, with `J = 3`, `v` in `[−1, 10]` and `a` in
`[−1, 2]`. The acceleration rises at the full jerk all the way, which takes `1/3 s`, and that is the only motion
that takes less than `5/3 s`: a longer one gains too much speed unless the acceleration goes down to `−1` first.
`1/3` is no binary64 number, and `T = 0.3333333333333333` and `T = 0.33333333333333337` are both `ErrorImpossible`.
The answer for one limit differs in such a case: it speaks of every duration above the binary64 number before `T`
and at most `T`, so it answers the request for the binary64 number after a single duration. A caller with
such a joint in a group gets the next duration that all joints can do (`T = 5/3` and above for this one), from
[the solver for several joints](#several-joints-some-with-different-limits).

**Narrowed limits.** A motion within `V' = min(v_max, −v_min)` and `A' = min(a_max, −a_min)` in both directions is
within the limits of the request. Where the rule above refuses, or no rows are found, the program asks
`fixedgeneral D v0 a0 vf af V' A' J T`, and if that is `ok` it is the answer, with the guarantees of one limit for
`V'` and `A'`. So `ErrorImpossible` is only said where the request with the narrowed limits is refused or not valid.
The contract does not say where this answer is given: it has the contract for one limit wherever it comes, and a
program that always gave it when there is one would keep the contract. That the program gives it only where the
rule refuses is tested, not proved: where the rule does not refuse, the check fails on an answer that does not pass
as rows of its own, as it fails on `ErrorUndecided`. (Under a cap below both acceleration limits, and with speed
limits of one size, the pair under the cap is one of equal limits, and the rows can be the same bytes as the answer
of the narrowed limits. They are checked as rows.)

**A limit that is widened does not turn `ok` into `ErrorImpossible`** in these cases, and the reason is in the
contract and not in a test:

* From equal limits: of a request with equal limits one speed limit, one acceleration limit, or one of each is
  widened by any amount. The narrowed limits of the new request are the old ones, so the old answer is still there
  to give.
* From different limits, when the answer was not one of narrowed limits: the rule did not refuse the old limits, so
  a motion within them ends within `R(a_min, a_max)/2` of `D`. It is within the wider limits, and that allowance
  does not shrink when a limit grows. (The cap of the answer can change with the limit.)

Not covered, in both cases because the narrowed limits of the new request are wider than those of the old answer:
an answer of narrowed limits to a request with different limits, when the narrower of the two limits is the one that
is widened; and a request with equal limits of which both speed limits, or both acceleration limits, are widened
(from `v` in `[−2, 2]` to `[−3, 4]` the narrowed limit is 3). The target is then between `R/2` and `2R` beyond the
furthest motion.

**`id ErrorUndecided`** is a third answer for different limits only. It says nothing about the request: a motion
within the allowance of the rule exists, and the program found no two rows of binary64 numbers for the pair under
the lowest cap that pass its exact test of the guarantees. Rows for a higher cap are not an answer: 5 would not hold. No request
of the tests gets this answer, but that it never comes is **not proved**. The hardest requests found have an end
speed on a speed limit of `1e-6` and the duration at an end of the possible ones, most of all where the start
state already reaches that limit when its acceleration is taken to zero; the roundings with a hold for what is
left of the duration are there for them, and the tests have such requests. A caller treats this answer
as it treats an error of the computation. Why it cannot be ruled out yet: the lengths of an extreme motion are
square roots and quotients, each row is rounded to binary64, and guarantee 2 gives a speed limit of `1e-6` an
allowance of `1e-19` also where the speed changes by `1e9` on the way; rounding the lengths one way breaks the limit,
the other way takes more than `T`. The program tries the roundings in a fixed order and tests each exactly. A proof
that one of them always passes needs an error analysis of these roundings that is not written.

**Why rows in binary64,** and not the two exact rows by name: the library drives joints from rows that a program
can sample, and promises for different limits what it promises for one. The exact table stays as what the refusal
is decided with. **Why the rule has an allowance:** the rule for one limit has one, and without it a limit that is
one binary64 number wider turned `ok` into `ErrorImpossible` (from rest to rest over `D = 2 + 1e-13` in `T = 4` with
`J = 1`, `v` in `[−2, 2]`: `ok` for `a` in `[−1, 1]`, refused for `a` in `[−1.0000000000000002, 1]`).

### How the answer is found

1. Not valid input: `ErrorInvalidInput`. Equal limits: the answer for one limit, above.
2. **Refusal.** The exact table below is asked whether the furthest motion reaches `D − R/2`, and whether the least
   far one stays at or before `D + R/2`. If one says no, no motion ends within `R/2` of `D`: the answer of the
   narrowed limits if that is `ok`, `ErrorImpossible` otherwise.
3. **The cap that the move needs.** The cap starts at the larger acceleration limit, where the pair under it is
   the given one. It is halved as long as it is at least `2⁻³⁹⁹`, both end accelerations are within the pair under
   half of it, and the table does not refuse that pair with its own allowance: 64 halvings at a time while that
   goes, then 8, then one. A limit below `1e9` has at most 429 halvings, which are at most 23 questions to the
   table. All that follows is for the pair under this lowest cap.
4. **Rows.** For each direction the lengths `p, z, h, k` of the exact row are rounded to binary64 in up to 28 ways,
   in a fixed order: the motion of no time; for the free row and for the row with a cruise five roundings each (the
   first ramp and hold rounded down and the second ramp and hold computed from them, so that the end is not slower
   than asked; the same from the other end; each length rounded on its own, the second ramp and hold one number up;
   and the first two with the given lengths one number up); for a motion whose acceleration never passes zero seven
   more (the first switch zero, one or two numbers lower, the size of the second one rounded up or down, with the
   first hold for what is left of the duration; and one with the second hold for what is left), and those seven read
   backwards; the free row with every length rounded down and a hold, the second or the first, for what is left;
   and at last the row of the speed limit with its first ramp and hold rounded down, the second switch the last
   number that leaves time, and the second hold for what is left. A hold changes the speed that follows it and a
   cruise does not: with the second hold no later speed is higher than in the exact row, but for the square of one
   rounding error, and with the first none is lower. The last rounding is for a start whose acceleration, taken to
   zero, already reaches the speed limit on which the motion ends: the first switch is then `a0` itself, and with a
   cruise the second switch would have to be rounded up for the end speed and down for the time. Nothing is assumed
   of these numbers.
5. **The exact test.** Each candidate is driven with exact arithmetic: every length `≥ 0`, the accelerations at the
   switches within the limits, the speed at every switch and at every turning point within the speed limits and their
   allowances, the speed at the end within its allowance. The first candidate that passes is the row. The weight is
   the binary64 number below `(D − X_low) / (X_high − X_low)` for the exact ends `X` of the two rows, in `[0, 1]`,
   and the end of the mix is tested against `2 R`.
6. If a direction has no row that passes, or the mix misses: the answer of the narrowed limits if that is `ok`,
   `ErrorUndecided` otherwise.

### The exact row

This is the table of step 2. It is exact, and it is not the answer.

For `high` use the given data. For `low` negate the displacement, both velocities and both accelerations,
and replace each interval `[x,y]` by `[−y,−x]`. Leave `J,T` alone. In either direction put

    b = a0, f = af, P = a_max, N = −a_min, V = J v_max
    l = J v0 − b²/2, r = J vf − f²/2, e = r − l, S = JT + b − f, U = P+N

The free row is the first applicable row of this table. It has no cruise.

| Number | Condition | p | z | h | k |
|---|---|---|---|---|---|
| 1 | S = 0 | b | −b | 0 | 0 |
| 2 | S²/4 − NS ≤ e ≤ PS − S²/4 | S/4 + e/S | S/4 − e/S | 0 | 0 |
| 3 | U² − NS ≤ e ≤ PS − U² | P | N | (e + NS − U²)/U | (PS − e − U²)/U |
| 4 | (P − N) S/2 ≤ e, with x = √(PS − e) | P | x − P | S − 2x | 0 |
| 5 | otherwise, with x = √(NS + e) | x − N | N | 0 | S − 2x |

Require `S ≥ 0`, `−NS ≤ e ≤ PS`, `p ≥ b` and `z ≥ −f`. If these fail, no motion joins
the states. If `p > 0`, `z > 0` and `l + p(p+h) > V`, replace the row by **6**, a cruise.
For `(A,g) = (P,V−l)` and `(N,V−r)` respectively set `(p,h)` and `(z,k)` to
`(min(A,√g), max(0,g/A−A))`. The cruise length is `c = S − 2(p+z) − h − k`, zero on the free rows.

All lengths below are in units of `1/J` seconds. Start at `b`, rise at jerk `J` to `p`, hold
for `h`, fall at jerk `−J` to `−z`, hold for `k` and rise at jerk `J` to `f`. On row 6
interrupt the fall at zero for `c`. With `m = l+p(p+h)`, the row covers

    X = (3 ((m+l)(2p+h) + (m+r)(2z+k) + 2mc) − 6lb + 6rf − b³ + f³) / (6J²).

Require `D ≤ X` in **both** directions with their respective signs: `D ≤ X_high`, and `−D ≤ X_low` for the row of the
reflected request. A target beyond one of the two is beyond every motion of the duration. Otherwise put `L = −X_low`
and `H = X_high` in the original coordinates and `w = (D−L)/(H−L)` if `L < H`, zero if equal. At every instant take
`w` times the high acceleration **minus** `1−w` times the low acceleration in its reflected coordinates.

The number of a direction is the number of its row, `6` for a cruise, and `0` where the states cannot be joined or
the target is beyond the row. Step 2 asks the direction `high` with the target `D − R/2` and the direction `low` with
`D + R/2`, and a `0` in either is the refusal.

An example with a gap: start and end at the speed 0 and the acceleration 1, with `D = 0`, `v` in `[−2, 4]`, `a` in
`[−1, 2]` and `J = 1`. The duration `0` is the motion that does nothing (rows `1` and `1`). Any other motion has to
lower the acceleration and raise it again without a change of speed, which takes 4 s at least: `T = 4` has the rows
`2` and `2`, `T = 5` the rows `4` and `5`, and every `T` above 0 and below 4 is `ErrorImpossible`, though the least
time of the move is 0.

### Exact comparisons

Clear positive denominators before comparing. For free rows use
`(m+r)S − e(2p+h)` for the expression inside the factor 3. It has at most one radical.
Determine the sign of `q+s√g` by the signs of the terms first, comparing `q²` and `s²g` only
when required. For a cruise the expression is `2VS − (V−l)(2p+h) − (V−r)(2z+k)`.
After subtracting rational losses, the test has the form `q ≥ s√g + t√h` with nonnegative
coefficients. Require `q ≥ 0` and test `q²−s²g−t²h ≥ 2st√(gh)` by the single radical rule.
In particular a zero residual passes exactly at contact.

### What is proved, and how it is tested

**The contract of the program, proved in AnTT for every request** (`Directional` in
[specs/Lib.antt](../rattle/fixed_duration_general/specs/Lib.antt)). It has one case for each form of answer:

* *Equal limits:* the answer is one for one limit and has the contract for one limit (`Fixed`, `Halved`), word for
  word. So the contract for one limit is a case of this one, and nothing of it had to be proved again.
* *`ok` with rows of its own:* the limits differ, the input is valid, and `P` is the cap (`Lowered`): at most the
  larger acceleration limit, and short of its word by a whole number of times `2⁵²`, which halves that limit so
  often. The pair under the cap (`floored` and `capped` in the contract) is at least `2⁻⁵⁰⁰` in size. The rule does
  not refuse it. The cap cannot be halved again (it is below `2⁻³⁹⁹`, or an end acceleration is outside the pair
  under half of it), or the rule refuses the pair under half of it. And the answer **passes the exact test** `sound`
  with the pair under the cap for its limits and its allowances. The test is a function in the
  contract ([specs/Directional.antt](../rattle/fixed_duration_general/specs/Directional.antt)) of the exact values
  of the request and of the answer: every length `≥ 0`; each row lasts exactly `T`; the acceleration at every switch
  is within `[a_min', a_max']`; the speed at every switch, and at each instant inside a ramp where the acceleration
  passes zero, is within the speed limits with their allowances; the end acceleration is `af`; the end speed is
  within its tolerance; `0 ≤ m ≤ 1`; and the end of the mix is within `2 R` of `D`. It gives guarantee 4's
  statement about the end accelerations as well: a row passes only if its first switch is at or above `a0` and at
  most the limit, and the same at the end and in the other direction.
* *`ok` of narrowed limits:* the answer has the contract for one limit of the request with `V'` and `A'`.
* *`ErrorImpossible`:* the table has the number `0` for the direction `high` at `D − R/2` or for `low` at `D + R/2`,
  and the request with the narrowed limits is refused or not valid, by the contract for one limit.
* *`ErrorInvalidInput`:* exactly for input that is not accepted.
* *`ErrorUndecided`:* the table refuses neither target, and the request with the narrowed limits has no answer.

**Proved in Lean** ([DirectionalExact](../lean/Trajectories/DirectionalExact.lean)): the table is a definition on any
ordered field (`DirectionalTable.side` for one direction, `rows` for both at one target); both directions have a
number exactly when a motion of the duration exists (`result_iff`), the mix of the two exact rows is one (`result_motion`), and where a direction has the number `0` for a
target, no motion of the duration ends at that target or beyond it in that direction (`side_far`, `side_near`). With
the two targets of step 2 this is the rule: a refusal means that no motion within the exact limits ends within `R/2`
of `D`. The other half is `side_within`: where neither direction has the number `0`, the one for `D − R/2` and the
other for `D + R/2`, some motion of the duration ends between the two targets, because the least far motion does
not end beyond the furthest one. So "the rule does not refuse" means that a motion within `R/2` of `D` exists, as
guarantee 4, the sentence on `ErrorImpossible` and the second case of a widened limit say. The theorems are for any
limits that hold both end states, so they say the same of the pair under a cap and of the pair under half of it,
which guarantee 5 asks with.

**Not proved by a proof checker**, and so [to be trusted](../docs/trust.md) or tested:

1. *From the exact test to the guarantees.* Guarantees 1 to 3 speak of every instant, and the test of points. The
   step between them is this argument, which no proof checker has read: on a phase the acceleration is linear in
   time and the speed quadratic, so the acceleration is extreme at the ends of a phase and the speed at the ends or
   where the acceleration is zero; the test has all of these points. The mix of two motions that keep a limit
   keeps it, since a limit is an interval, and its end state is the mix of the end states. For one limit this step is
   proved in AnTT (`Drives`); for different limits it is the first thing missing.
2. *The table in two languages.* The table of the contract is a translation of the Lean definition `side` to AnTT by
   [a script](../tools/directional_table.py). No proof checker compares the two texts. A test regenerates the
   translation, and one runs Lean's own table on the test cases and compares its numbers with the checker's.
3. *That `ErrorUndecided` never comes*, above.
4. *That a motion ends between the two targets of the rule, in AnTT.* The contract says that the table has no `0`
   for either direction. That this means a motion within `R/2` of `D` is Lean's theorem `side_within` about Lean's
   table, and the table of the contract is its translation (2). So guarantee 4's "some motion ends within `R/2`"
   and the reading of 5 as "no motion under half the cap is near enough" rest on Lean and on that translation, and
   the proof of the program does not use them.
5. *That the program gives the answer of narrowed limits only where the rule refuses.* The contract allows that
   answer for every request. It is tested.
6. *The share of the move from rest to rest.* The inequality above is an argument in this text. The checker holds
   every answer of the tests to it; no proof checker has read it.
7. *A tolerance that is a share of the move for a target next to the furthest motion with limits far apart, for a
   large end acceleration, or with speeds at the ends.* The contract admits what "What is left of this" above
   shows.
8. *One statement for both.* The contract is the contract for one limit where the limits are equal, by cases. A
   single statement about motions with two limits, of which the one for one limit is the case `v_min = −v_max`,
   `a_min = −a_max` by a theorem, is not written: the answer for one limit also has the form of a middle, which
   has no counterpart here.

**Tested.** The [exact checker](../tests/check_fixed_directional.py) does not use the program's test. It reads the
rows as the sampler does, integrates each phase with exact arithmetic and requires the guarantees: the duration,
every limit at the ends of each phase and at each turning point, the end state, the end of the mix. It decides the
rule for "impossible" itself, with the square roots of the exact rows, and requires the refusal exactly where the
rule refuses and the narrowed limits have no answer; an answer where the rule refuses has to be, byte for byte, the
program's answer for the narrowed limits. It reads `P` as the cap, builds the pair under it and under half of it,
and requires guarantees 4 and 5 with its own decision of the rule; from rest to rest it requires the inequality for
the share of the move. It fails on any `ErrorUndecided`. A refusal below the least time is checked
against the [least-time checker](../tests/check_position_jerk_directional.py), which computes it another way. Its
cases include states on a limit, limits `1e15` apart in size, targets at the end of a row and one binary64
number, `R/4`, `R/2`, `R` and `3R` beyond it, targets next to the furthest motion under limits far apart, and
durations at an end of the possible ones, also with an end speed on a speed limit of `1e-6` that the start state
already reaches. Further tests:

* the same bytes as `fixedgeneral` for 6000 requests with equal limits, and the same bytes for those as before this
  change;
* every `ok` request, with each of its four limits made one binary64 number wider in turn: none may become
  `ErrorImpossible`, for requests with equal limits and for requests with different ones, except in the case named as
  not covered above, which is counted;
* Ruckig is given the same moves with `T` as its minimum duration: it keeps `T` where the program has a motion and
  takes longer where the program refuses. Requests next to an end of the possible durations or displacements are not compared. An error of
  Ruckig's is not counted as agreement, and more than one in twenty fails the comparison.

**A search for the largest error against the move** was run once, apart from the tests, on 12,000 requests of
six kinds: acceleration limits far apart, speed limits far apart, and both, each from rest to rest (limits anywhere
in `[1e-6, 1e9)`); moves from `1e-300` to `1e13`; a start or end speed on a limit; and any states under limits far
apart. Half of the targets were put next to the furthest motion: on it, one binary64 number off, and a share of
`1e-4` to `1e-9` before or beyond it. The end of each answer with rows of its own was compared with the exact best
end: the target where a motion of the duration ends on it under the given limits, and else the end of the furthest
motion.

| kind | worst end, of `\|D\|` | where | largest `2R / \|D\|` for a target that a motion ends on |
|---|---|---|---|
| acceleration limits far apart, from rest to rest | `3.3e-7` | a target one binary64 number before the furthest motion | `1.9e-6` |
| speed limits far apart, from rest to rest | `2.1e-7` | the same, where the speed limit ends the reach | `1.8e-6` |
| both far apart, from rest to rest | `3.0e-7` | a target just beyond the furthest motion | `2.5e-6` |
| moves from `1e-300` to `1e13`, from rest to rest | `4.4e-16` | a move of `5.7e-94` | `2.3e-12` |
| a start or end speed on a limit | `9.2e-8` | a target just beyond the furthest motion | `1.7e-6` |
| any states, limits far apart | `1.8e-6` | a target just beyond the furthest motion, with an end speed of `−393` and `D = 18127` | `4.3e-4` |

So the worst case is the one in "What is left of this": a target at the edge of what the limits reach, where the
answer is the furthest motion under the cap and the weight is `0` or `1`. Where the weight is between the two, so
that the target is inside what the cap reaches, the worst end from rest to rest was `3.0e-11 |D|` and half of the
ends were within `3.5e-17 |D|`; the larger of these are requests with speed limits far apart, where the weight is
one binary64 number between two motions that end far apart. Moves below about `1e-114` in `T = 7000` have the cap
at its floor of `2⁻⁴⁰⁰`, and their error is not a share of the move but below `2⁻⁴⁴¹ T²`; one limit has the same
floor. No answer failed the checker, none was
`ErrorUndecided`, and none was an answer of narrowed limits where the rule does not refuse. Four of the worst
requests are among the requests of the tests.

Wrong programs that the proof refuses are in
[tests/attacks/fixed_duration_general](../tests/attacks/fixed_duration_general/src/directional.rt): one that uses
the upper limits in both directions, one that refuses without an allowance, one that exchanges the two rows, one
that never refuses and so gives a motion inside a gap, one that refuses the first duration after a gap, one that
names the given limits and stands still for a move of `1`, one that names the cap that the move needs and stands
still all the same, and one that gives the rows of the given limits for a move of `1e-4` and ends `8.1e-5` short.
The two that stand still are refused under `a` in `[−1e-6, 8e8]` too, and so is a third there, which names the cap
`2.5e7` that two limits halved together would keep.

### Several joints, some with different limits

    id movingdirectional n (D v0 a0 vf af v_min v_max a_min a_max J) × n

All joints start and end together, in one duration `T`. The answer is one of

    id ok n T (P m ROW ROW) × n  |  id ErrorInvalidInput 0  |  id ErrorTrajectoryDuration 0  |  id ErrorUndecided i T

**If every joint has the same limit in both directions**, or there is no joint, the answer has the guarantees of
`movinggeneral n (D v0 a0 vf af v_max a_max J) × n` in [Several joints](#several-joints): that is the clause of the
contract for such a group. That it is also the same text, bit for bit, is no clause: those guarantees admit more
than one answer within their tolerances. It holds because the program hands the joints to the same function, and a
test compares the bytes of 222 groups.

**Otherwise** a joint *has an exact motion* at a binary64 duration `T` if a motion of exactly `T` within its limits
ends exactly on its target. With different limits that is: both directions of [the exact row](#the-exact-row) have a
number at `T` for the target `D` itself, with no allowance. With equal limits it is the motion of
[Several joints](#several-joints).

1. **`ok n T …`:** every joint has a motion that has, at this `T`, all the guarantees of an answer `ok` of the request
   for one joint above (`fixeddirectional`, and so `fixedgeneral` for a joint with equal limits). And **no binary64
   duration below `T` has an exact motion of every joint.**
2. **`ErrorTrajectoryDuration`:** no binary64 duration up to `7000 s` has an exact motion of every joint.
3. **`ErrorUndecided i T`:** no binary64 duration below `T` has an exact motion of every joint; at `T` every joint with
   different limits has one, and every joint with equal limits is answered by the solver for one limit; and for the
   joint `i`, counted from 0, the request for one joint at `T` admits an answer that is no motion. The group does
   not go on to a later duration.
4. **`ErrorInvalidInput`** exactly for a joint that the request for one joint does not accept.

*Which answer of one joint.* The contract of the request for one joint admits more than one answer near the edge of
its tolerances, and the clauses 1 and 3 are stated with it: the motion of a joint in 1 meets that contract, and in 3
that contract admits an answer that is no motion. That the text of each joint is, byte for byte, what the request
for one joint answers at `T` follows from the source, where the group calls that very function, and is tested on
every answered group. That this answer for the joint `i` in 3 is no motion follows from the source too. Neither is
proved.

**What these guarantees leave open, and why they are worded so.**

* *Over binary64 durations, not over all real ones.* A joint with different limits can have a duration that stands
  alone and is no binary64 number, `1/3` in the example above. No request has it, so the group passes it over and
  takes that joint's next duration: the joint alone gets `T = 1.6666666666666667`, the binary64 number above `5/3`.
  "No real duration below the answer is common" would be false for it. No joint is left to arrive earlier than the
  others by a motion of its own.
* *Exact motions, not `ok`.* The promise about earlier durations is the one of [Several joints](#several-joints):
  it speaks of motions that end exactly on target. A duration below `T` at which every joint would be `ok` only by
  its allowance is passed over; that is allowed, and no error.
* *At `T` itself* the guarantee is, for each joint, an answer that meets its contract. That a joint with equal limits
  has an exact motion there is not promised, as it is not in [Several joints](#several-joints).
* *`ErrorUndecided`* is the answer of the same name for one joint, handed on with the place of the joint. The contract
  of that joint admits "no motion" as its answer there: the proof does not rule out that it is `ErrorImpossible`, which
  would say that the rule with its allowance refuses a target that the table reaches without one. The checker
  requires `ErrorUndecided` there.

**How it is found.** From `T = 0` on, each joint is asked in turn whether it objects to `T`:

* A joint with equal limits is asked as in [Several joints](#several-joints): the solver for one limit, and if it
  refuses, its search for the first duration at which the joint is no longer blocked in the same way.
* A joint with different limits is asked for the two numbers of the exact row at `T`. If a direction has none, the
  program finds *the way* in which that direction is blocked at `T` (below), and by bisection over the binary64
  numbers up to 7000 s, at most 63 questions to the exact table, a later duration at which it is blocked in the same
  way. Between two durations that are blocked in one way the direction is blocked, so the joint has no exact
  motion from `T` to that duration.

The first joint that objects moves `T` to the binary64 number after what it rules out, and all are asked again. When
no joint objects, each joint is asked the request for one joint at `T`, and these are the answers. Every move goes at
least one binary64 number forward and none goes beyond 7000 s, so the search ends.

**The ways to be blocked.** A way is a part of the table of [the exact row](#the-exact-row) and up to four sides
within it. In `S = J T + a0 − af` and the numbers `e, P, N, U, V, l, r` of that table, with `x = S²/4`:

| Part | Where | Blocked because | Sides |
|---|---|---|---|
| 1 | `S < 0`, `e < −NS` or `e > PS` | the states cannot be joined | |
| 2 | `S = 0` | row 1 fails | |
| 3, 4 | row 2 | the first switch is below `a0`, or the second below `−af` | |
| 5 | row 2, cut by the speed limit | the cruise falls short | `S ≤ 2 a0`; `S ≤ −2 af`; `S² ≤ 4 (V − l)` |
| 6 | row 2, not cut | the row falls short | the first two; whether a switch is at or below 0; whether the area has turned |
| 7, 8 | row 3 | the cruise, or the row, falls short | |
| 9, 12 | rows 4 and 5 | the free switch does not reach the end acceleration | whether the free switch is at or below 0 |
| 10, 13 | rows 4 and 5, not cut | the row falls short | the same; whether the area has turned |
| 11, 14 | rows 4 and 5, cut by the speed limit | the cruise falls short | |

Each test that chooses a row or a part is a comparison of polynomials in `S` of degree 2 at most, or of a square root
of a number that grows with `S`, and holds on an interval of `S` once the side is fixed: a quadratic that opens
upwards is at or below 0 on an interval, and at or above 0 on each side of its lowest point, which is what the sides
say. The reach of a cruise grows with `S`. The area of row 3 is a quadratic in `S` that opens upwards. The area of
row 2, divided by `S`, and the area of rows 4 and 5, as a function of the free switch, fall on one interval at most
and grow before and after it; *the area has turned* says that `S` is in that interval or after it, where the area has
no maximum inside, and before it the area grows. So within one way, a direction that falls short at two durations
falls short between them.

**What is proved.** In AnTT, for every request:

* The contract `Together` in [specs/Lib.antt](../rattle/moving_axes_general/specs/Lib.antt): the clauses 1 to 4
  above as they are worded there, with the contract of the request for one joint and not its text, and with "has no
  exact motion" as `Still`: for a joint with equal limits no motion of the model of
  [Several joints](#several-joints), for one with different limits a direction whose number in the table
  (`table_at`) is 0. And for joints that all have equal limits, or no joint, the contract `Moving` of the same
  joints, not its bytes.
* `stays` in [lemmas/Stays.antt](../rattle/moving_axes_general/lemmas/Stays.antt): for all rational numbers of the
  table, if a direction is blocked in the same way at `S₁` and at `S₃`, the table has no number at any `S₂` between
  them. It is about the table that the program computes
  ([specs/DirectionalTable.antt](../rattle/fixed_duration_general/specs/DirectionalTable.antt)), and the way
  ([specs/Ways.antt](../rattle/moving_axes_general/specs/Ways.antt)) is a function in the contract that the program
  is proved to compute.

**Not proved by a proof checker:**

1. *That a `0` of the table means that no motion exists.* As for one joint, that is Lean's theorem about Lean's
   table, and the table of the contract is its translation ([to be trusted](../docs/trust.md)).
2. *The intervals in Lean.* `stays` is proved in AnTT alone. Lean has the durations of one joint and their ends over
   the reals (`DirectionalSync`), and no theorem about the ways.
3. *That every blocked duration has a way.* Where the table has no number and the function of the ways gave the
   part 0, the search would go on by one binary64 number, which is right and could take very long. No request of
   the tests comes there, and the tests would not end if one did.
4. *A bound on the number of moves.* The search ends; how many moves it takes is measured, not proved.
5. *That `ErrorUndecided` never comes,* and that the answer of the joint is then `ErrorUndecided` and not
   `ErrorImpossible`, above.
6. *The bytes:* that the text of a joint is the text of the request for one joint, and that a group with equal
   limits has the text of `movinggeneral`. Both follow from the source and are tested.
7. *The same for every real duration* that does not stand alone.

**Wrong programs that the proof refuses** are in
[tests/attacks/fixed_duration_general](../tests/attacks/fixed_duration_general/src/sided.rt): one that starts its
search after a gap and so answers 4 s for a joint that can take 0 s, one that says that nothing is possible up to
7000 s for the same joint, one that gives up after the gap with `ErrorUndecided`, one that answers inside the gap
with a motion that stands still, and two that take a group with different limits for one with equal limits and the
other way round.

**Tested.** The [exact checker](../tests/check_moving_directional.py) does not use the ways. Every comparison of the
table is the sign of a polynomial in `T`, so between two neighbouring real roots of all these polynomials the number
of the table does not change. The checker finds all roots up to 7000 s with Sturm sequences on fractions, decides
each interval between them at one point, and each binary64 number next to a root by itself: no binary64 duration
below the answer may have a number in both directions for every joint. It requires for each joint the bytes of the
answer of the request for one joint at `T`, and for joints that all have equal limits the bytes of `movinggeneral`.
Its cases have groups in which the first duration of one joint lies in a gap of another, a joint whose duration
stands alone at a binary64 number (1 s) and one whose duration stands alone at `1/3 s`, which is none
(`0.5 1 0 2.5 9 −1 10 −9 10 27`: alone it gets `0.8816000679579244`, and 2 s beside a joint that needs 2 s), the same
groups with the joints in another order and with every sign exchanged, groups that cannot arrive in 7000 s and
inputs that are not valid: 989 groups, of which 866 are answered, 101 have no duration up to 7000 s and 22 are not
valid; 222 have equal limits throughout and the bytes of `movinggeneral`, and 389 are another order or the mirror
image of a group and get its duration. No group of the tests is answered `ErrorUndecided`, so that answer is checked
only on lines written by hand, in the tests of the checker.
