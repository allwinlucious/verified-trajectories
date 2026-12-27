# Jerk-limited position with limits per direction (1 DoF)

One joint, from any state within the limits to any admissible target state, in the least time, with a jerk
limit `J` and separate limits in each direction:

    v_min ≤ v(t) ≤ v_max,    a_min ≤ a(t) ≤ a_max,    |a(t) − a(s)| ≤ J |t − s|,

with `v_min < 0 < v_max` and `a_min < 0 < a_max`. This is the problem of
[limits-and-durations.md, section 1](limits-and-durations.md#1-different-limits-in-each-direction), whose
real-number theory is proved in `lean/Trajectories/Directional*.lean`: the closed form as the least root, the
explicit test for a duration, and the touch criterion without the quartic. With `v_min = −v_max` and
`a_min = −a_max` it is the problem of [position-jerk-general-1dof.md](position-jerk-general-1dof.md).

**Status.** The solver is the crate [`rattle/position_jerk_directional`](../rattle/position_jerk_directional/NOTES.md),
proved for every input with no axiom and no unproved module. It has a text program of its own, and the motion
library calls it to plan a position for a joint whose limits differ by direction.
[Proof status](#proof-status) lists what is proved and what is tested.

## Accepted input range and errors

The input is ten binary64 words, `D v0 a0 vf af v_min v_max a_min a_max J`, with `D = pf − p0`.

- Every word is finite.
- `v_max`, `a_max` and `J` lie in `[L_LO, 1e9)` with `L_LO = 1e-6` (its binary64 value), and `−v_min` and
  `−a_min` lie in the same range. So `v_min ≥ 0` or `a_min ≥ 0` is invalid.
- Both states are within the limits: `v_min ≤ v0, vf ≤ v_max` and `a_min ≤ a0, af ≤ a_max`. A current state
  outside the limits is a recovery ([section 2](limits-and-durations.md#2-a-current-state-outside-the-limits)),
  which this solver does not do.
- Both directional conditions hold:

      v_min ≤ v0 + a0|a0|/(2J) ≤ v_max,    v_min ≤ vf − af|af|/(2J) ≤ v_max.

Anything else is `ErrorInvalidInput`. A valid input whose least duration `T*` exceeds `7e3 s` is
`ErrorTrajectoryDuration`. There is no other refusal: every valid input with `T* ≤ 7e3 s` gets a profile.
All comparisons are exact, those of the directional conditions included.

## Answers

A row is `id ok sign p z h k c`, read as in
[position-jerk-general-1dof.md](position-jerk-general-1dof.md#profiles): with `sign` = ±1, `b = sign·a0` and
`f = sign·af`, the phases have the jerk and duration

    sign·J for (p − b)/J,   0 for h/J,   −sign·J for (p + z)/J,   0 for k/J,   sign·J for (z + f)/J,

and when `c > 0` the third phase is split at acceleration zero into `p/J` and `z/J` with a cruise of `c/J`
between them. The duration `T` is the exact sum. The words `p`, `z` are accelerations and `h`, `k`, `c` are `J`
times a duration.

With limits per direction the hold `h` is at the limit of the direction of `sign` and the hold `k` at the limit
against it, which now differ. A profile whose **second** hold is positive (`k > 0` without a cruise at the speed
limit) does not occur with symmetric limits unless the first is positive too; here it is a case of its own.

## Guarantees

For every profile, driven phase by phase from the exact start state in real arithmetic, with the **pace** of
the row

    S = |v0| + |vf| + (|p|(p + h) + |z|(z + k) + (f|f| − b|b|)/2 + 2·2⁻¹⁰²² (|p| + |z| + J T + 2⁻¹⁰²²)) / J,

where `b = sign·a0` and `f = sign·af`:

- Every phase duration is nonnegative and `c ≥ 0`. The jerk is `±J` or `0`.
- At **every instant** `a_min ≤ a(t) ≤ a_max`, exactly, and `v_min − 2⁻⁴¹ S ≤ v(t) ≤ v_max + 2⁻⁴¹ S`.
- At the end the acceleration is exactly `af`, the velocity is within `2⁻⁴¹ S` of `vf`, and the position within
  `2⁻⁴¹ S (T + 2⁻¹⁰²²/J)` of the target.
- `T*` is attained and no motion within the four limits takes less time. With `δ = 2⁻¹⁰⁷⁴`,

      |T − T*| ≤ 2⁻⁵² T* + δ/J,

  and `T = 0` when `T* = 0`. Next to a jump of the least time, and only there, `T*` is the least time of a
  displacement `e` a rounding error from `D`, and `T` can be less than the least time for `D` itself:
  [*Near a jump of the least time*](#near-a-jump-of-the-least-time). The other bounds of this list do not change:
  the row ends within its tolerance of `D`, not only of `e`.
- The row is exactly what [`solve`](../rattle/position_jerk_directional/specs/Solve.antt) gives for the exact
  input, or next to a jump for that `e`. `solve` is a function, so each `e` has one row.

**What the pace is.** `S` is what the row does: the speeds at its two ends, and every change of its speed added
up without sign. For a row with nonnegative phase durations the first three parts of the bracket are `J` times
the integral of `|a(t)|` over the row: `|p|(p + h)` is what is gained above zero, `|z|(z + k)` what is lost below
it, both for a row from rest to rest, and `(f|f| − b|b|)/2` sets the two ends right. The last part only matters
for underflow. From rest to rest `S` is twice the top speed.

`S` contains no limit. Reason: a bound relative to the limits admits wrong rows for a small move under large
limits. For `D = 2⁻²⁰` from rest to rest under limits near `1e9`, an end error of `2⁻⁴³ v_max T` is larger than the
move, so a row that stands still would pass. A row that stands still for `h/J` has `S = 2⁻¹⁰²¹ (h + 2⁻¹⁰²²)/J`.

`S` contains no acceleration that the row only starts from, ends at or passes through. Reason: until 2026-12-25
the pace was `|v0| + |vf| + (a0² + af² + p(p + h) + z(z + k) + 2·2⁻²⁰⁴⁴)/J`, and `a0²/J` is the speed it would take
to remove `a0`, not a speed the motion has. On a short move between two standing accelerations that pace was far
above the move, and a review found a wrong row that the clauses admitted. For `D = 9.800002080483096e-13`,
`v0 = 0`, `a0 = af = 1`, `vf = 1.4000002000345069e-06`, `J = 1` the row `1 1 -1 1.3999999959314722e-06 0 0` holds
the acceleration 1 for the whole time and never uses the jerk. It misses `vf` by `2.0e-13`, which is `1.5e-7` of
`vf`. The old pace was 4 and `2⁻⁴³·4 = 4.5e-13` covered the miss. Now `S = 2.8e-6` and `2⁻⁴¹ S = 1.3e-18`: the row
is refused, under any limits. This is proved: the row is the second wrong solver of
[`tests/attacks/position_jerk_directional`](../tests/attacks/position_jerk_directional/src/lib.rt). The solver's
own row for this input misses `vf` by `2.8e-17` of it.

The constant is `2⁻⁴¹` where it was `2⁻⁴³`. Reason: where the lower acceleration of the row is at or below zero,
the proof compares the old scale with `S` and loses a factor of 4 (`old_pace` in
[`proofs/Pace.antt`](../rattle/position_jerk_directional/proofs/Pace.antt)). Where it is above zero, the case of
the row above, the rounding bounds are done again on `S`
([`proofs/Raised.antt`](../rattle/position_jerk_directional/proofs/Raised.antt)). For a row of the solver the
new allowance is at most 4 times the old one, and much less wherever an acceleration at an end is large for the
move.

**What the proved bound still admits.** `S` contains the two end speeds, also for the error of the velocity. A
row that misses a change of speed below `2⁻⁴¹` of the end speeds meets these clauses. From `v0 = 2²⁹` to
`vf = 2²⁹ + 2⁻²⁰` over `D = 2²⁰ + 2⁻³⁰` with `J = 1`, a row that keeps its speed for the least time `2⁻⁹ s` misses
`vf` by 8 steps of binary64 and is admitted by them. The last clause refuses it, and so does the tested bound
below. Reason for the end speeds: the rounding bounds of
[`proofs/Sound.antt`](../rattle/position_jerk_directional/proofs/Sound.antt) are stated on a scale that contains
them.

**A second, smaller bound (tested, not proved).** Let `R` be every change of speed along the row added up without
sign, the integral of `|a(t)|`, plus `2·2⁻²⁰⁴⁴/J`: the pace without the end speeds. For every row of the solver
the checker requires, next to the clauses above:

- `v_min − 2⁻⁴⁶ R ≤ v(t) ≤ v_max + 2⁻⁴⁶ R` at every instant, and the final velocity within `2⁻⁴⁶ R` of `vf`;
- the final position within `2⁻⁴⁶ (|v0| + R) (T + 2⁻¹⁰²²/J)` of the target.

On 20,582 rows, 3,657 of them short moves on standing accelerations under limits up to `9e8`, the largest misses
were `3.3·2⁻⁵² R` for the velocity, `0.33·2⁻⁵² R` beyond a speed limit and `2.3·2⁻⁵² (|v0| + R) T` for the
position. Reason for the small misses: the hold of the peak takes the time that the rounding leaves, and to first
order that hold gives back the speed that the rounded switch lost. The proof does not show the smaller constant,
nor a velocity error without the end speeds.

**The speed limits are kept up to that allowance, not exactly.** The accelerations are rounded towards zero and
keep `[a_min, a_max]` exactly. The speeds are sums of rounded parts, and a target velocity on a limit can be
missed on either side, so the speed is promised within `2⁻⁴¹ S` of `[v_min, v_max]` and tested within `2⁻⁴⁶ R`.
For `0 -1 2 -1 -2 -1 1 -2 2 1` the row has `p = z = 2`, `R = 4` and `S = 6` under `|v| ≤ 1`, so the proved
allowance there is `3·2⁻⁴⁰` of the speed limit.

**A target a rounding error beyond a jump of the least time does not cost a detour.** `T*` jumps where the first
root of the closed form appears or disappears. The exact comparisons of the solver decide which side of a jump the
input is on, so the least time of the exact input can be a long detour where a short motion ends one binary64 step
away. In the example `1 0 1.5 1` of the table below the single ramp ends at `7/6` after 1 s, and a target just
below it needs 4.60 s. The owner decided on 2026-12-24 that a rounding error of the
target must not cost that. The symmetric solver has a rule for it, and this solver has that rule with the same
clauses and allowances: since 2026-12-25 at four of the five kinds of motion that the symmetric solver lists, and
since 2026-12-26 at the fifth too, a [crest](#crests). The rule is the next section. The places where `T*` jumps
are in the section after it.

### Near a jump of the least time

Write `T*(D)` for the least time at the displacement `D`. A row of duration `T` satisfies one of:

1. **Exact:** `T*(D) ≤ 7e3` and `T` is accurate as above to `T*(D)`.
2. **Nearby:** `T*(e) ≤ 7e3` and `T` is accurate as above to `T*(e)` for one binary64 number `e`, where all of
   these hold:
   - **Jump.** One of the five motions below ends between `e` and `D`, with `D` strictly beyond its end, and no
     motion that takes a little longer gets further than it in that direction.
     [`jumps`](../rattle/position_jerk_directional/specs/Jump.antt) is the exact form: comparisons of rationals,
     with the square roots squared away.
   - **Only these motions.** `e` is the end of that motion, or where that is no binary64 number, the next one on
     the side away from `D`: the same motion ends between `e` and its binary64 neighbour `x` towards `D`
     (`jumps` for `x` and `e`). No other number is ever allowed.
   - **Height.** The least time really jumps there: every motion for `x` takes at least `(1 + 2⁻¹⁰) T`.
   - **Rounding.** `|e − D| ≤ 2⁻⁴⁹ (|p0| + |pf|)` and `|e − D| ≤ 2⁻¹⁰ |D|`. For a displacement alone, which is
     what the ten words of the text program are, `|p0| + |pf|` is `|D|`. The library also takes two positions
     (`fastest_between`). Neither a limit nor a duration is in this bound.
   - **End.** `|e − D| ≤ 2⁻⁴¹ S (T + 2⁻¹⁰²²/J)` with the pace `S` of the row, and the row ends within that
     tolerance of `D`, as every row does.
   - **Gain.** Every motion for `D` itself takes at least `(1 + 2⁻¹⁰) T`.

Everywhere else `e = D`. These are `Exact`, `Nearby` and `Aside` of
[`specs/Contract.antt`](../rattle/position_jerk_directional/specs/Contract.antt). Every allowance is a part of
the move or of the row: of the positions, of `|D|`, of the row's own duration and pace.

**The five motions** are those of the first three rows and of the last row of the table in the next section. The
first four have at most one ramp of the acceleration each way, and the fifth has three ramps:

| | Motion | Why a little more time does not help |
|---|---|---|
| 1 | The **direct motion**, the quickest between the two end states, where its two waiting speeds have one sign | Waiting loses ground: the target lies on the side that the waiting speeds point away from. |
| 2 | The same as a **single ramp through zero** (`a0 ≤ 0 ≤ af` or the mirror), with a negative speed where the acceleration is zero | The same. |
| 3 | The **last motion before the gap** of durations in which nothing joins the two states | There is no motion that takes a little longer. |
| 4 | The **first motion after the gap**, with its trough held at the limit or not | As in 1. |
| 5 | A **crest**, with its peak held at the limit or not | Its waiting speed is zero and falls: it gets furthest of all motions that take a little less or a little more time. |

A single ramp that keeps its sign (`a0 af > 0`) is a motion of kind 3.

**Crests are in the list since 2026-12-26**, as in `position_jerk_general`: [*Crests*](#crests), at the end of
this section, has the reason and the tests.

**A single ramp that ends at no binary64 number keeps its detour too.** A single ramp with `a0 af > 0` is the
only motion of its duration, with none for a while before and after it. If its end `c` is no binary64 number,
every number near `c` needs the detour, also the `e` that the rule would allow, so **Height** fails and the
answer is the exact one. This needs `2 J (vf − v0) = ±(af² − a0²)` exactly in the numbers given.

**`jumps` names a motion, not a jump.** It says that a listed motion ends between `e` and `D`. It can hold on
the side on which quicker motions get further and `T*` does not jump: the last motion before the gap, read in
the other direction, is listed there too. That `T*` jumps, and by how much, is what **Height** and **Gain**
ask, and they are proved for every nearby answer. Nothing else is proved of `jumps` than that the program
computes it.

So a nearby answer can take **less** time than the least time of the exact target. It is the least time for
`e`. `T` is never above the least time for `D` by more than the accuracy in 1. `ErrorTrajectoryDuration` still
implies `T*(D) > 7e3`, but such an input can also get a nearby row of at most `7e3 s`.

**What the program does** ([`src/check.rt`](../rattle/position_jerk_directional/src/check.rt), `solved`). It
first solves for `D` exactly. A guess in floating point (`guess::aside`) then says whether a motion of at most
two ramps or a crest ends within `2e-15 (|p0| + |pf|)` of the target, and about where. From that word, `place` looks for
two neighbouring words `m` and `x` with `jumps` for `m` and not for `x`, within 128 words and in 8 halvings.
`nearby` solves for both words exactly and takes the row for `m` only if every clause above passes an exact
test, with a gain of `5·2⁻¹²` where the contract asks `2⁻¹⁰`, to cover the accuracy of the two durations.
Otherwise the exact answer stays. **Nothing is claimed of the guess and of `place`**: when they miss, a target
keeps its detour, and no clause depends on them. The cost is two more solves where the guess says yes, and
none elsewhere.

**How it was tested.** [`tests/stress_directional_near.py`](../tests/stress_directional_near.py) has three parts.
`rule` compares `jumps`, ported to exact fractions in the checker, with the table of the next section and with
the least time of the exact reference at every end of a motion with one ramp each way and at every crest of
three ramps: 150 pairs of states each of six kinds (wide and narrow speed limits, slow states, round numbers that
make single ramps and equal states, states built so that a crest lies between them, and states scaled down by a
power of two under limits of 999,999,999), with no difference in whether the least time jumps. Among the states
built around a crest, `jumps` named 81 crests and 73 crests with the peak held, each where the least time jumps.
`cases` puts targets 1, 2, 3, 6, 12 and 20 binary64 numbers beyond each such end and
`check` asks for the short motion wherever the clauses allow it, and for the exact answer elsewhere. On
2026-12-26:

| | Targets | Short motion | Detour | Beyond a crest: short motion | detour |
|---|---:|---:|---:|---:|---:|
| limits per direction of ordinary size | 228 | 169 | 59 | 5 | 1 |
| small moves under limits of 999,999,999 | 240 | 175 | 65 | 49 | 17 |
| states with a crest between them | 390 | 283 | 107 | 262 | 98 |

Every detour of the table is one that the clauses ask for: no target got the detour where they allow the short
motion. Of the 38, 40 and 65 ends of the three rows, the target got the short motion at 1, 2, 3 and 6 numbers
beyond for all, at 12 numbers for 17, 15 and 23, and at 20 numbers for none: **Rounding** is `2⁻⁴⁹ |D|`, 8 numbers
at the bottom of a binade and 16 at its top. The program without the rule fails the test on all 169, 175 and 283
targets of the column *Short motion*, and the program of 2026-12-25, with the rule and without crests, on 5, 49
and 257. Every row also passes the
exact checker, which takes a row shorter than the least time only through its own port of the clauses
(`nearby` in [`tests/check_position_jerk_directional.py`](../tests/check_position_jerk_directional.py)): it
looks for an `e` itself and does not trust the program's. `rule` fails when no jump was among its ends.

Three inputs next to a jump are among the generated cases of the checker. `near_single_ramp`: the number below
`7/6` in the example above, with symmetric limits, where this solver and `position_jerk_general` both answer with
the ramp of 1 s and Ruckig with the detour of 4.60 s. `near_exact_too_long`: the same with `a_min = −0.0002`, so
that the exact target takes more than 7000 s; the row of 1 s is right there, and so would a refusal be.
`near_crest`: the example under [*Crests*](#crests), where all three answer with 3 s. The comparison with the
general solver (`agree`) takes, for each of the two solvers, the exact answer or the one that its own rule allows
next to a jump, and a refusal only where the target itself takes more than 7000 s.

#### Crests

**A crest is the fifth motion of the list since 2026-12-26.** Reasons: the owner's decision of 2026-12-24, that a
rounding error of the target must not cost a detour, holds beyond a crest as beyond the four other motions;
`position_jerk_general` lists crests (`beyond_held` and `beyond_ramp` in its
[`Jump.antt`](../rattle/position_jerk_general/specs/Jump.antt)), so with symmetric limits one input had two
answers; and nothing stood in the way but work. A crest's end is compared exactly, with the root squared away
(`held_top`, `ramp_top` of the model). Of the two acceleration limits only that of the peak enters a crest, whose
trough stays above zero. So the two tests of where the area turns (`sharp_held`, `sharp_ramp`) are the symmetric
solver's own, imported and not copied, and `beyond_held` and `beyond_ramp` of
[`specs/Jump.antt`](../rattle/position_jerk_directional/specs/Jump.antt) read them with the peak's limit of the
side. Reading a side backwards, and the other direction, exchange that limit with the trough's.

**What was written for it:** the two tests in the contract; their program in
[`src/model.rt`](../rattle/position_jerk_directional/src/model.rt), proved to compute them; a floating-point guess
of a crest's end in [`guess::aside`](../rattle/position_jerk_directional/src/guess.rt), in the four readings of
the table below and with the peak held or not, since without a guess the exact tests are never asked; the two kinds
in the refusal proof of the wrong programs (`held_down`, `ramp_down`); and the same in the checker, whose stress
test asks for the short motion beyond a crest. Of the two crest tests no more is proved than of the other four:
the program computes them, and **Height** and **Gain** hold for every nearby answer.

**The example that had two answers.** With `v0 = −3`, `a0 = 0`, `vf = 0.5`, `af = 1`, `|v| ≤ 10`, `|a| ≤ 3`,
`J = 1` a two-ramp motion that is also a crest ends at `−29/6` after 3 s, with one waiting speed zero. For the
binary64 number nearest to `−29/6`, which lies just beyond that end, the least time of that number is 5.32 s.
Until 2026-12-26 this solver answered with it. Now it answers with the 3 s motion, as `position_jerk_general` does,
and Ruckig returns 3 s too. All three are in the generated cases (`near_crest`).

**What the texts said before.** Until 2026-12-25 this text said that a crest's end cannot be compared exactly; a
review showed that this is false. From then until 2026-12-26 crests were a known difference from
`position_jerk_general`, and a stress test expected the detour beyond each crest.

### Where the least time jumps

Fix the two end states and let the target `D` vary. `T*` jumps at `D_X` when a motion `X` ends there that is the
quickest to its own end and the furthest, on one side, of all motions that take a little less or a little more
time. A target just beyond `D_X` on that side needs a detour. Such an `X` is of one of two kinds. **Nothing in
this section is proved.** It is derived by hand and compared with the exact reference of the checker, as said
below the table.

**The waiting speed.** Among the motions of one duration, the one that goes furthest changes its jerk between
`+J` and `−J` at most twice, apart from holds at a limit. Between the two changes lies one ramp. Let it start with
the acceleration `a₁` and the speed `v₁`, end with `a₂` and `v₂`, and take the time `t`, a hold at an acceleration
limit not counted. When a little time is added, the furthest target moves at the rate

    s = v₁ + a₁ t/2 = v₂ − a₂ t/2.

With `s < 0` more time loses ground. The same holds for the motion that goes least far. (The two forms are equal
for any one ramp, since `v₂ − v₁ = (a₁ + a₂) t/2`. They are not about the first and the last ramp of a motion.)

**Motions with one ramp each way.** The acceleration goes from `a0` to an extreme value `e` and from `e` to
`af` at the full jerk, and holds `e` where `e` is `a_max` or `a_min`. With

    G⁺ = (a0² + af²)/2 + J (vf − v0),    G⁻ = (a0² + af²)/2 − J (vf − v0),

`e` is `±√G⁺` where that is at least `a0` and `af`, cut at `a_max`, or `±√G⁻` where that is at most `a0` and
`af`, cut at `a_min`. A little more time makes a motion with three ramps of it, in two ways: a ramp is added at
the start, and the first ramp lies between the two changes of jerk, or one is added at the end, and the last ramp
does. So such a motion has two waiting speeds:

    s₀ = v0 + a0 t₀/2,    s₁ = vf − af t₁/2,    t₀ = |e − a0|/J,    t₁ = |e − af|/J.

A **single ramp** from `a0` to `af` is such a motion with `e = a0` or `e = af`, and its two neighbours are
different. Where the ramp passes zero or starts or ends there (`a0 af ≤ 0`), the ramp is added at both ends at
once, or a dip is put in where the acceleration is zero, and the two waiting speeds are

    s₀ = v0 + a0 T/2,    s₁ = v0 + a0 |a0|/(2J),    T = |af − a0|/J,

the second being the speed where the acceleration is zero. Between equal states at `a0 = af = 0` both are `v0`.
Where the ramp keeps its sign (`a0 af > 0`) it has no neighbour at all: this is the fourth row below.

There is always one such motion, the **direct motion**: the quickest between the two states. There are three
when `a0` and `af` have the same sign and, say both are positive, `0 < G⁻ < min(a0², af²)`:

| | `e` | duration | in the [Method](#method) |
|---|---|---|---|
| the direct motion | `+√G⁺`, or `a_max` held | `(2√G⁺ − a0 − af)/J` without a hold | the first level |
| the last before the gap | `+√G⁻` | `(a0 + af − 2√G⁻)/J` | the lower end of the excluded levels, `z = −√g` |
| the first after the gap | `−√G⁻`, or `a_min` held for `(G⁻ − a_min²)/(\|a_min\| J)` | `(a0 + af + 2√G⁻)/J` without a hold | the upper end, `z = +√g` or the trough held |

`G⁻` is `g` of the Method in units of the jerk. **No motion between the two states has a duration between the
last two**: the durations have a gap of `4√G⁻/J`, or `(2√G⁻ + |a_min| + G⁻/|a_min|)/J` with the trough held.
With `G⁻ = min(a0², af²)` the first two are one motion, a single ramp from `a0` to `af`, or no motion at all for
equal states. With both accelerations negative every sign is changed.

**Crests.** The second kind of `X` has three ramps and a waiting speed of zero: it is the crest of the targets
that such motions reach. It is found in one of four readings of the input: forwards or backwards in time, with
the signs as given or all changed. Backwards, the two states are exchanged and the accelerations change their
signs. Speeds and the target keep theirs. In the reading in which the last ramp rises to `af > 0`, the
acceleration goes up from `a0` to `p`, down to `q` with `0 < q ≤ af`, and up to `af`. With `r = vf − af²/(2J)`
and `c = r − (v0 − a0²/(2J))`,

    without a hold:        3q⁴ + J (8r − c) q² + 4J²r² = 0,    p² = q² + J c ≤ a_max²,    q p = 2 (J r + q²),
    with `p = a_max` held: q² − a_max q/2 + J r = 0,    q > a_max/4,    a hold of (J c + q² − a_max²)/(a_max J) > 0,

and without a hold the waiting speed `r + (q² − q p/2)/J` has to fall as `q` falls. The trough `q` stays above
zero, so this is a row with `z < 0`. `a0` can have either sign. With `q = af` the crest is a two-ramp motion:
one of its waiting speeds is then zero, the other does not have the opposite sign, and the two rows hold together.

| Place | `T*` jumps for a target just above `D_X` | just below `D_X` | Detour: `T*` just beyond, against the duration of `X` |
|---|---|---|---|
| The end of the direct motion, also a single ramp with `a0 af ≤ 0` and equal states at `a0 = af = 0` | `s₀ < 0` and `s₁ < 0` | `s₀ > 0` and `s₁ > 0` | no lower bound; up to 62.7 s more and 384 times on 3,039 jumps |
| The lower end of the excluded levels (the last motion before the gap) | `s₀ > 0` and `s₁ > 0` | `s₀ < 0` and `s₁ < 0` | at least the gap; up to 40.1 s more and 101 times on 173 jumps |
| The upper end of the excluded levels, with the trough held or not (the first motion after the gap) | `s₀ < 0` and `s₁ < 0` | `s₀ > 0` and `s₁ > 0` | no lower bound; up to 34.7 s more and 209 times on 607 jumps |
| A single ramp with `a0 af > 0`, and equal states with `a0 = af ≠ 0`: `G⁻ = min(a0², af²) > 0` | always | always | at least the gap, `4 min(\|a0\|, \|af\|)/J` without a hold; up to 61 s more and 733 times on 773 jumps |
| A crest, with the top held or not | where its reading keeps the signs | where its reading changes them | no lower bound; up to 32.2 s more and 147 times on 216 jumps |

`T*` jumps where a row says so. The speeds `s₀`, `s₁` and the targets have their signs as given, so no direction
has to be chosen to read the first four rows. With waiting speeds of opposite signs there is no jump at a two-ramp
motion. With one of them zero the first three rows say nothing, and the last one decides: the motion is a crest,
or it is not and `T*` only rises like a square root there. Examples with `J = 1`, `|a| ≤ 3`:

| `v0 a0 vf af` | `X` ends at | `s₀`, `s₁` | `T*` there, just below, just above | Row |
|---|---|---|---|---|
| `0 0 0 0` | 0 after 0 s | 0, 0 | 0, `3.2e-5`, `3.2e-5` at `±1e-15` | first: no jump |
| `1 0 1.5 1` | 7/6 after 1 s, a single ramp from zero | 1, 1 | 1, 4.60, 1.000000001 | first: below |
| `5 −1 5 1` | 28/3 after 2 s, a single ramp through zero | 4, 4.5 | 2, 8.81, 2.0000000002 | first: below |
| `−3 0 0.5 1` | −29/6 after 3 s | −3, 0 | 3, 3, 5.32 | last: the crest with `q = af`, above |
| `0.5 1 0.5 1`, with `\|a\| ≤ 1` | 0 after 0 s | | 0, 6, 6 | fourth: both |

`s₁ − s₀` of a motion with two ramps is `e` times half the time of the two ramps plus the hold, so it has the sign
of `e` and one comparison decides each cell: for `e > 0` both are negative when `s₁ < 0`, which is the general
solver's `2 J vf + af² < p af`, and both are positive when `s₀ > 0`. In the third row the trough is held when
`G⁻ > a_min²`. The condition is the same, with `t₀ = (a0 + |a_min|)/J` and `t₁ = (af + |a_min|)/J`. Some lower and
upper ends in the scans were no place: another motion reaches that end sooner.

**The speed limits** move no place. Along each of these motions the speed has its extremes where the
acceleration is zero, and those are the two speeds that a valid input bounds (`v0 + a0|a0|/(2J)` and
`vf − af|af|/(2J)`). They lengthen detours, and the scans with narrow speed limits found no other place.

**How this was compared.** [`tests/stress_directional_jumps.py`](../tests/stress_directional_jumps.py) reads the
rows as they stand above, single ramps and the examples included, and its header says so line by line. It evaluates
`least_time` of the checker, exact in the input and 100 digits in the roots, a part in `1e11` on both sides of the
end of every motion with one ramp each way, and a part in `1e9` on both sides of every crest that the formulas
give. Where the two disagree it looks again at a hundredth of the step, because a square-root rise looks like a
jump at one step: that decided one motion. On 3,800 random pairs of states under random limits per direction
(speeds up to 3, accelerations up to 5, with wide and with narrow speed limits, and a third of them with speeds
below 0.6) and on 2,000 pairs that a random draw never gives (single ramps of one sign, through zero and from zero,
equal states, rest to rest, and two-ramp motions with a waiting speed of exactly zero, all exact in binary64) that
is 7,082 two-ramp motions, 400 of them also a crest, and 216 other crests. At each the least time jumps on the
sides of the table and on no other, and every detour at a lower end is at least the gap. Then the least time was
scanned over a range of targets around these ends for 184 other pairs and every jump of more than 0.15 s between
two of 161 targets was located by bisection: all 115 are at a place of the table. Before crests were in it, two
were not. That scan is coarse. It is no evidence that the table is complete. A review on 2026-12-25 scanned 1,002
further pairs with lopsided and narrow limits and found 573 jumps, all at a place and side that the script gives.

Until a second review on 2026-12-25 the fourth row said "a single ramp, or equal states", which is false from rest to rest and for
a single ramp that passes or touches zero, and the text said that a waiting speed of zero means no jump. The
script had tested its own narrower condition and filed those cases under the direct motion, so its "no
difference" was not about the table as written. That review found both.

**What became of the proposal for one rule.** Until 2026-12-25 this section proposed the rule that
[*Near a jump of the least time*](#near-a-jump-of-the-least-time) now states: the clauses of the general solver,
with **Jump** and **Only these motions** stated on the motion `X` and not on a level of a method, for the first
three rows of the table. The lead decided for it, with the correction of the review that a crest is named in
this text and gets no tolerance, since `jumps` reads strict signs. The proposal gave as the reason for leaving
crests out that their end is a root of a quartic and cannot be compared exactly. That was wrong: the symmetric
solver compares it exactly and lists crests, and the formulas above do not use that the limits differ. So the
crests were a known difference and work that was left. Since 2026-12-26 they are [part of the rule](#crests).

## Method

As in [position-jerk-general-1dof.md](position-jerk-general-1dof.md#method): scale to jerk 1, remove the end
accelerations, and choose the direction and the side of the excluded levels by exact comparisons. One test
decides whether the least duration is at most `t`, for any rational `t`, by comparing integers after squaring
away at most two square roots. A search over binary64 words finds the least word that passes. The row is read
off at that duration.

The test follows [the table of `free`](limits-and-durations.md#the-test-and-the-motion-at-a-given-duration).
In the direction of the search let `a` be the acceleration limit with the direction and `a'` the size of the one
against it, `c = r − l`, `τ` the time of the level alone, `x = τ/2`, `q = aτ − c` and `q' = a'τ + c`. The
profile of the time `τ` has

| Case, the first that holds | Peak | Trough |
|---|---|---|
| `x² + c ≤ 2ax` and `x² − c ≤ 2a'x` | not held | not held |
| not the first inequality, and `q ≤ (a + a')²` | held at `a` | `√q − a` |
| `q' ≤ (a + a')²` | `√q' − a'` | held at `a'` |
| otherwise | held at `a` for `(q' − (a + a')²)/(a + a')` | held at `a'` for `(q − (a + a')²)/(a + a')` |

The third row is the one that symmetric limits do not have. In each case the speed reached and the area are of
the form `u + s√g` with rational `u`, `s`, `g`, so the comparisons with the speed limit and with the
displacement are exact. The excluded levels of a side that starts above its peak end at `√g` for
`g = a0² − c`, or at `g/a'` when that is above `a'`.

**The other direction** is the mirror of
[*Symmetries*](limits-and-durations.md#symmetries): every sign changed, `a` and `a'` exchanged and `v_max`,
`−v_min` exchanged. **Reading a side backwards** exchanges `a` and `a'` and keeps the speed limits.

**Rows.** Switches and holds are rounded down. With no held trough, the hold of the peak takes the time that is
left, as in the general solver. With a held trough, both holds are rounded down and the time that is left is a
cruise at the top speed, of a rounding error in length. Reason: time added to the peak's hold changes the top
speed by the peak acceleration times that time, and with `a` much larger than `a'` this is not a rounding error
of the trough's part of the motion. A cruise changes no speed.

A side that starts above its peak has no profile on the excluded levels, which lie between `−√g` and `+√g`. The
rows at their two ends both start at the peak: `p` is `a0` and the acceleration falls without rising first.

- **The lower end, in the modes 3 to 6.** Where the case of the table would need a peak below `a0`, the switch is
  `z = −√g`: the acceleration falls from `a0` to `+√g` and rises from there. The size of `z` is rounded up, but to
  at most `p` and `af`. The trough is never held in this row, also where the table's case has a held trough
  (the same branch of `row_ramp` and of `row_sunk` in
  [`specs/Solve.antt`](../rattle/position_jerk_directional/specs/Solve.antt)). Reason: the proof of the rows found
  that the row of the table's third case does not exist there, since its peak would be below `a0`; the row first
  written for it was no motion.
- **The upper end, in mode 7 only** (`row_gap`): the switch is `z = +√g`, so the acceleration falls from `a0` to
  `−√g`, or to `−a'` with a hold of `(g − a'²)/a'` when `g > a'²`. This row was in the first version of the page.

**Number of steps.** One search probes binary64 words below the word of `2⁴⁴`: the floating-point guess when it
lies inside the bracket, then steps that grow eightfold from the end the guess lies beyond, then midpoints. That
is at most 85 exact tests, whatever the guess is. A solve makes one search for the least time, two more tests
(at 0 and at 7000 s) and at most five searches for the words of the row: at most 87 tests of a duration and 425
tests of a word, after at most 62 tests in f64 for the guess of the time. The derivation is in the crate's
[notes](../rattle/position_jerk_directional/NOTES.md#number-of-steps). Where the guess says that a listed motion
ends a rounding error from the target, the [rule near a jump](#near-a-jump-of-the-least-time) adds at most ten
tests of `jumps` and two more solves, so a plan is at most three solves.

## Proof status

- **Proved (Rattle, over the reals, no axioms, no unproved module):** `check::fastest` meets `Answer` of
  [`specs/Lib.antt`](../rattle/position_jerk_directional/specs/Lib.antt) for every ten words. A row comes with
  `Inputs`, `Safe` and `Fastest` of [`specs/Contract.antt`](../rattle/position_jerk_directional/specs/Contract.antt),
  which are the guarantees above; `ErrorInvalidInput` comes exactly when the input is not valid;
  `ErrorTrajectoryDuration` comes only for a valid input whose least time, which exists, is above 7000 s. The
  second clause `found` says that the result is the spec function `solve` of the exact input, or of the `e` of
  [*Near a jump of the least time*](#near-a-jump-of-the-least-time), and that the row is a motion to the target
  itself within its tolerances. Every clause of that rule is proved for every nearby row, **Height** and
  **Gain** included (`proofs/Near.antt`, `taken` in `proofs/Lib.antt`).
- **Shared with the general solver:** the crate depends on `position_jerk_general` and imports the definitions of
  its spec that do not depend on which limit is which (the comparisons of `specs/Model.antt`, the words and
  searches of `specs/Solve.antt`) and 16 of its proof modules, instead of holding copies. Reason: a review counted
  two thirds of the proof as copied. The contract did not change by this; the recorded statement
  (`statements/position_jerk_directional.txt`) now lists that dependency and no longer repeats those definitions.
- **Proved on the way:** the exact test (`proofs/Arrive.antt`: `arrive n s t` holds exactly when the least time
  of the mode is at most `t`, in all four cases of the table), that every row is a motion within the four bounds
  (`proofs/Rows.antt`, `Drive.antt`, `Home.antt`), and that the program computes the spec functions.
- **Tested, not proved:** the second, smaller bound on the end and on the speeds, a part of the row's changes of
  speed `R` alone (see *Guarantees*): the proved clauses contain the two end speeds and alone admit a row that
  misses a change of speed below `2⁻⁴¹` of them. Also the text program's parsing and printing. An exact checker
  ([`tests/check_position_jerk_directional.py`](../tests/check_position_jerk_directional.py)) drives every row in
  fractions against the guarantees above and compares its duration with a reference of 100 digits that lists the
  profiles of the closed form on its own. With symmetric limits the rows are compared with those of
  `position_jerk_general` against the exact enclosure of `T*`, and for moderate inputs the durations with
  Ruckig's, through its public interface with a minimum velocity and a minimum acceleration.
- **Wrong programs:** [`tests/attacks/position_jerk_directional`](../tests/attacks/position_jerk_directional/src/lib.rt)
  proves that `optimal` refuses a row that stands still on a move of `2⁻²⁰` under limits of `±2²⁹`, and a row that
  keeps its acceleration and never uses the jerk on a move of `9.8e-13` between two accelerations of 1, which the
  first form of the contract admitted; and that `found` admits one result for each displacement that a row may
  stand for. For the rule near a jump, [`two_ends`](../tests/attacks/position_jerk_directional/src/two_ends.rt)
  answers a move with the row of another displacement and proves, for every input, that both clauses refuse the
  row wherever its test `astray` passes: the row saves `5·2⁻¹²` of the time, and `jumps` fails at two numbers
  that enclose all within `2⁻¹⁰ |D|` of the target, or all within `2⁻⁴⁹ (|p0| + |pf|)`. The proof is that
  `jumps` can only turn from yes to no as `e` moves away from the target
  ([`TwoEnds.antt`](../tests/attacks/position_jerk_directional/proofs/TwoEnds.antt)), at a crest as at the other four motions
  (`held_down`, `ramp_down`). Its tests run that on rows that are really given: the wrong way and no motion at
  all under limits near `1e9`, and the short motion for a target 12 and 18 numbers beyond its end and 12 numbers
  beyond a crest. One number beyond an end, and one beyond that crest, the short motion is not refused, and it is
  the row that the solver gives.
- **By hand, not proved:** the numbers of steps under *Number of steps* (85 tests a search, 87 tests of a duration
  and 425 of a word a solve). The proof says that every search ends, since the function is total, and not after how
  many probes. [`tests/search_probes.py`](../tests/search_probes.py) counts the probes of a model of the search.
- **Not done:** the proof of the smaller bound on the end. Of the rule near a jump: that the table of jumps is
  complete, and that `jumps` holds only where `T*` jumps, are tests and not proofs, and the contract does not
  need them. That the program finds the short motion wherever the clauses allow one is tested, not proved.
- **Nothing is claimed of the floating-point guesses.** The guess of the least time is the exact test in f64,
  bisected; a guess that is off costs exact tests, at most the 85 above, and never changes the answer. The guess
  of a nearby end (`guess::aside`, and `place` after it) decides only whether the short motion is tried: where
  it misses, the exact answer is given. Measured:
  17 µs a case natively on the generated cases, 94 µs with the constant guess 0 that the first version had
  ([notes](../rattle/position_jerk_directional/NOTES.md#number-of-steps)).

In the motion library it answers position control where a limit differs by direction
([library-and-online-loop.md](library-and-online-loop.md#limits-for-each-direction)).
