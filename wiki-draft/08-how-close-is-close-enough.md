# 8. How close is close enough

**Would a fixture that accepts a stop 3 m short save a second?**
The slide can cover 12 m in 8 s with the jerk limit. The new
acceptable interval is $[12,18]$ m. Chapter 4 excluded even 12 m in
less than 8 s, so the earliest ideal stop in that interval really is
one second earlier. This deliberately large tolerance makes two
different kinds of error easy to see.

## Which numbers go in?

The number format called **binary64** stores finite numbers as signed
integers times powers of two, with up to 53 significant binary digits.
Thus $1/2$ is exact and $1/6$ is not. Between 1 and 2 adjacent values
are $2^{-52}$ apart. A calculation rounded to the nearest value loses
at most half a step. Write $u=2^{-53}$ for the usual relative bound
away from underflow, where numbers approach the smallest nonzero
magnitude $2^{-1074}$.

The stored inputs are the exact starting point of the contract.
Move the second gate from 2 to $2-2^{-52}$, the preceding value.
The old one-second ramp now goes too far by $2^{-52}$ m. For the
exact new displacement the lower curve of Chapter 5 excludes every
duration through 5 s. A tiny position error can therefore buy seconds.
The small allowance for lateness below cannot serve as a two-sided
error bound on duration.

## What may a returned motion miss?

Consider a single position request with the slide's finite, symmetric
limits, starting inside, in ordinary seconds. Denote the caller's
extra position allowance by $b$ (`tolerance`). It ranges from zero to $10^9$ inclusive and defaults
to zero. It applies with or without a jerk limit, to each joint in
position control. Velocity control ignores it. The distance adds no
velocity or acceleration allowance.
The factors $2^{-43},2^{-48},2^{-49}$ are chosen error budgets.
In units of $u$ they are 1024, 32 and 16. The mechanics of the slide
do not determine them. Let $r$ be zero between rest states and
$2^{-49}(|p_0|+|p_f|)$ otherwise. This accounts for the scale of
both positions, even if their difference is tiny.

First distinguish the limits along the trip from the accuracy at
its end. From a start within the given limits, the bounds along the
trip allow speed and acceleration to exceed $V$ and $A$ by a fraction
of at most $10^{-12}$. The jerk limit holds exactly except for the
small increase near a jump described below.

With a jerk limit put $k=2^{-43}V$. Immediately at the end of the
phases, the position miss is at most $b+kT+r$, the velocity miss
at most $k$, and acceleration is the requested value. For the
nine-second trip with $b=0$, evaluating the budget at $T=9$
gives $27/2^{43}$ m. A slower motion still uses the velocity **limit**
in this calculation.

Without a jerk limit keep $b$ and use the nominal $k=2^{-48}V$.
The position bound adds phase rounding $8uV_cT$ to $b+kT+r$,
where $V_c$ is the greatest velocity magnitude at phase joins and
the target. The velocity miss is bounded by $8uV_c$. For the shifted
gate even $k/2=3/2^{49}$ times one second covers the single step.
The exact rules also account for rounding the coefficients,
underflow and missing limits. A missing limit cannot be replaced by zero.

For a trip shorter than 7 ms with a moving end, the ordinary values
of $r$ and $k$ are only tested. If planning in seconds fails, the
contract allows a retry with a time unit of at most $2^{-20}$ s.
Even 7000 units of $2^{-20}$ s give about 6.676 ms, hence the round
cutoff of 7 ms. Positions can then be measured from the start.
A tolerance below $10^{-60}$ in planner units can count as zero.

## Can a short move disappear?

Take the slide from rest at 0 to rest at $2^{-20}$ m with $b=0$
and limits $(V,A,J)=(2^{29},1,1)$. Four equal ramps of length
$2^{-7}$ s give peak velocity $2^{-14}$ and total time $2^{-5}$ s.
The ordinary allowance $kT=2^{-19}$ m covers twice the distance.
Yet the direct rest formula must move towards the target. Halfway
the slide has gone $2^{-21}$ m.

For one such joint with finite positive equal limits in both directions,
the checked miss **before** switching to the requested position is
at most $2^{-46}|D|$. This holds for distinct positions of magnitude
at most $2^{996}$ m when an exact trip takes less than
$7000(1-2^{-43})$ s. Even a distance smaller than the smallest
normal binary64 number counts. A rounded sample can still equal
the start. Without a jerk limit the direct rest formula gives
$2^{-38}|D|$, but the search can take over.

For a rest group planned by `plan_axes` the bound is $2^{-47}|D|$
per joint for $|D|\ge2^{-985}$ m. For a searched motion, including
a general group, compare the **full** miss budget with $|D|$.
A smaller budget guarantees progress. A larger one can cover a whole
small move beside a slower joint.

## What must a competing motion achieve?

Compare a successful jerk-limited answer of duration $T$ with a
rival of duration $s$ starting at the same state, obeying the
limits throughout and ending with the prescribed acceleration.
Let $x,y$ be the rival's signed position and velocity
errors. Its end must pass the backward settled-velocity check. The
ordinary comparison uses a smaller allowance so the calculation has
room for rounding.

$$
|x|+s|y|\le (b+ks+r)/2,\qquad |y|\le k/2 .
$$

The $s|y|$ term converts a velocity error into a distance. A rival
using its whole velocity allowance of $k/2$ has only $(b+r)/2$
left for position.

**There is a separate exactness test.** At least one of the
following must hold.

- A requested endpoint has nonzero velocity or acceleration.
- The combined distance allowance $b+r$ is positive.
- Both $x$ and $y$ vanish.

For a rest request with $b=0$ only the last choice remains. For
example, at $s=9$ the pair $x=27/2^{44},y=0$ passes both inequalities,
yet fails this test. It is the extra condition that excludes it.
With $b>0$ the second choice already holds.

The proof checks the landing against the full budget and the time
against **every** rival that passes the stricter tests. For each such
rival the returned duration must satisfy

$$
T\le s+2^{-38}s+2^{-40}\ {\rm s}.
$$

With $s=9$ s this permits $37/2^{40}$ s extra. With $b=3$ m a
13.5 m rest-to-rest trip in $17/2$ s counts, since it misses by
$3/2$ m. The 12 m solution uses the whole 3 m allowance. It is an
eligible endpoint, yet the comparison does not require the planner
to beat that particular solution. The planner can choose a landing within
the full 3 m allowance that beats the counted rivals within the time
slack. The earliest ideal trip to 12 m fixes neither the landing
nor the returned duration.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figures/interval-dark.svg">
  <img src="figures/interval-light.svg" width="760" alt="For zero velocity error the caller accepts 12 to 18 m. Rivals count from about 13.5 to 16.5 m. The untimed jerk-limited call returns about 12.469 m.">
</picture>

The point marks the untimed call at the end of the chapter.
The tiny rounding allowances are invisible at this scale. A landing
inside the outer interval still has to pass the time test.

Without a jerk limit a comparison trip must have the exact target
velocity. Every such admissible trip with $|x|\le(b+ks+r)/2$ counts.
The planner rounds the combined distance down for the landing and
allows for this in the comparison. For $b=3$ the 13.5 m trip now
takes $13.5/3+3=7.5$ s and counts. The 12 m trip takes 7 s and
again uses the full allowance.
Before rounding the phases the symmetric time bound is
$(1-2^{-39})AT\le As+k/2$. A slide at rest already within $b$ of its rest target can
stay there. For moving ends the planner can try a peak or cruise
directly before working through blocked times.

## Which times count together?

For a group of one with no timing request the single-joint comparison
above applies. With a timing request or several joints, the common
clock gets $2^{-38}s+2^{-40}$ seconds of slack.
A competing time must be representable in binary64, meet the timing
request and leave each joint a counted motion after its recovery.
Each uses its own $b$. With equal limits and a jerk bound, the same
rival tests apply as for one joint. For these position moves with
nonzero limits the group rounds displacement once. Without a jerk
bound the displacement is exact and the rival needs the requested
velocity. The shared motion also ends at that velocity exactly.
For its phase rounding term use the greatest speed over the motion.

Put the 15 m request with $b=3$ on a half-second clock. The
13.5 m rival gives an upper bound of 17 ticks with the jerk limit
and 15 without it. The time allowance is far smaller than a tick.
Try the same joint as a group of one.

```python
import motion

for jerk in (1, float("inf")):
    joint = motion.Joint((0, 0, 0), (15, 0, 0), 3, 1, jerk, tolerance=3)
    group = motion.plan_joints([joint], cycle=0.5)
    print(group.cycles, group[0].sample(10))
```

```text
17 State(p=13.500000000001025, v=0.0, a=0.0)
15 State(p=13.5, v=0.0, a=0.0)
```

The example run used 17 and 15 ticks respectively. Both slides held
a position near 13.5 m. The untimed calls below can finish between
ticks.

For unequal directions, use the larger speed limit for $V$.
The rival must also fit the directional limits, including its
backward settled velocity. Write $V_s$ for the smaller speed limit
in magnitude. Two extra tests apply, alone and in a group. With $g=(3/4)2^{-39}V_s$,
require $|y|\le g$ and $|x|\le (b+r)/2+gs$. This matters when
one direction is much slower than the other.

For example, set the positive speed limit to 3 and the negative
one to $-1/16$ m/s, keeping $A=J=1$. Then $k/2=3/2^{44}$ and
$g=3/2^{45}$ m/s. At $s=9$, with $b=3$ and $x=0$, a velocity
error $y=5/2^{45}$ passes the ordinary half-budget tests but fails
$|y|\le g$. In a call, supply the lower bound as `v_min=-1/16`.

## When can the limits change?

A small starting excess, up to a fraction $10^{-12}$ for the symmetric
case, can count as inside with the effective limit raised to cover
the starting velocity, acceleration or settled velocity. Use the
limits that count in the formulas above. The target gets no such
allowance.

Near a jump between moving states the
planner may increase eligible limits by at most a fraction $2^{-42}$
if this saves a factor of at least $1+2^{-10}$ or it found no
ordinary answer. A finite limit moves up 1024 binary64 steps, capped
at the last number below $10^9$. A missing limit stays missing.
The start including its settled velocity must fit. A zero limit,
unequal directions or a finite position-control speed limit above
999999999 excludes the increase.

Move the second gate back by $2^{-43}$ m, or 512 steps below 2.
Without jerk limits the direct ramp at $A=1$ overshoots by that
amount, more than the ordinary landing budget. Raising $A$ by
1024 steps above 1 gives $A'=1+2^{-42}$. The direct ramp then
covers $1.5/A'$ m, slightly **less** than the requested distance.
A tiny extra piece can fill the gap. The first phase reveals the
raised acceleration.

```python
import motion

trip = motion.plan((0.5, 1, 0), (2-2**-43, 2, 0), 3, 1)
print(trip.duration, trip.phases()[0].a)
```

```text
0.9999999999998862 1.0000000000002274
```

The gates have motion at both ends, as the retry requires. Nonzero
velocity counts, as does nonzero acceleration with a jerk bound.
In a group different joints can supply the moving start and finish.
The saving is measured on the common clock. All eligible members can
get the increase, even one at rest at both ends. A group waiting for
recovery gets no retry.

Only the planner records whether it found an ordinary answer, so the
saving test is a planner guarantee. Finding every useful shortcut
and accepting every rounded state again are tested.

## Read the motion once

`sample` evaluates the returned trajectory at the supplied time and
rounds each component once towards zero. For example $1/6$ becomes
$\lfloor 2^{55}/6\rfloor/2^{55}$ since the spacing there is
$2^{-55}$. The floor means the greatest integer no larger than its
argument. The sampler bounds the exact component in an interval.
If both ends round towards zero to the same binary64 value, it
returns that value. Otherwise it falls back to exact arithmetic.
Repeatedly adding the previous rounded sample would solve a different problem.

After arrival, the target velocity and acceleration take effect.
With zero tolerance in position control the position starts this
continuation at $p_f$. With positive tolerance it starts where the
phases ended. Thus `first_time_at(15)` may find nothing. Ask for the
same absolute target each time to avoid accumulating offsets.
A duration without recovery rounds towards zero and can land just
before the end. Sample later to inspect a stationary finish.

```python
import motion

for jerk in (1, float("inf")):
    for b in (0, 3):
        trip = motion.plan((0, 0, 0), (15, 0, 0), 3, 1, jerk, tolerance=b)
        print(jerk, b, trip.duration, trip.sample(10), trip.first_time_at(15))
print(motion.plan((0.5, 1, 0), (2-2**-52, 2, 0), 3, 1).duration)
```

```text
1 0 9.0 State(p=15.0, v=0.0, a=0.0) 9.0
1 3 8.156249999998517 State(p=12.468749999996623, v=0.0, a=0.0) None
inf 0 8.0 State(p=15.0, v=0.0, a=0.0) 8.0
inf 3 7.264999999999981 State(p=12.794999999999943, v=0.0, a=0.0) None
1.0000000000000004
```

In the example run with $b=3$, the smooth trip stopped near 12.469 m
after about 8.156 s. Without the jerk bound it stopped near 12.795 m
after about 7.265 s. Both calls returned `None` for the crossing.
Each beat the 13.5 m rival without having to reach the near edge
of the interval as early as possible. The shifted gate in the last
call took about 1 s.

## Exercises

1. What velocity allowance goes with the 9 s calculation? Does
   changing `tolerance` change it?
2. Keep the 15 m target and set `tolerance=3`. Does a trip to 14 m
   in $26/3$ s count if it comes to rest? Check the rival with a
   separate zero-tolerance call.

### Answers

1. It is $3/2^{43}$ m/s in both cases.
2. Yes. The cruise covers 2 m and takes $2/3$ s after the two changes
   are budgeted. The miss is 1 m, below $3/2$ m even before rounding.

## Where this is in the code

[Clause.antt](https://github.com/allwinlucious/verified-trajectories/blob/aff5ff2d8e829f92ad79b3a84bd99a2897fc7ce6/rattle/fast/specs/Clause.antt) combines `Keeps-at`, `Counts-by` and
`Or-exact` in `Within`. `NoLater` compares times. See
[Slight](https://github.com/allwinlucious/verified-trajectories/blob/aff5ff2d8e829f92ad79b3a84bd99a2897fc7ce6/rattle/fast/specs/Sided.antt) for directions,
[Bow-Least](https://github.com/allwinlucious/verified-trajectories/blob/aff5ff2d8e829f92ad79b3a84bd99a2897fc7ce6/rattle/fast/specs/Parabola.antt) for jumps in acceleration and
[NoLater-on](https://github.com/allwinlucious/verified-trajectories/blob/aff5ff2d8e829f92ad79b3a84bd99a2897fc7ce6/rattle/fast/specs/Paced.antt) for groups.
The specification gives the [full budgets](https://github.com/allwinlucious/verified-trajectories/blob/aff5ff2d8e829f92ad79b3a84bd99a2897fc7ce6/spec/motion.md#11-all-tolerances),
[short moves](https://github.com/allwinlucious/verified-trajectories/blob/aff5ff2d8e829f92ad79b3a84bd99a2897fc7ce6/spec/motion.md#promise-a-short-move-is-made) and
[raised limits](https://github.com/allwinlucious/verified-trajectories/blob/aff5ff2d8e829f92ad79b3a84bd99a2897fc7ce6/spec/motion.md#promise-a-start-next-to-a-jump).

---

[Back inside the limits](07-back-inside-the-limits.md) · [Contents](Home.md) · [One control cycle at a time](09-one-control-cycle-at-a-time.md)
