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
extra position allowance by $b$ (`tolerance`, called `w` in the
specification). It ranges from zero to $10^9$ inclusive and defaults
to zero. It applies with or without a jerk limit, to each joint in
position control. Velocity control ignores it. The distance adds no
velocity or acceleration allowance.
Let $r$ be zero between rest states and
$2^{-49}(|p_0|+|p_f|)$ otherwise. This accounts for the scale of
both positions, even if their difference is tiny.

First distinguish the limits along the trip from the accuracy at
its end. From a start within the given limits, the bounds along the
trip allow speed and acceleration to exceed $V$ and $A$ by a share
of at most $10^{-12}$. The jerk limit holds exactly except for the
small increase near a jump described below.

With a jerk limit put $k=2^{-43}V$. Immediately at the end of the
phases, the position miss is at most $b+kT+r$, the velocity miss
at most $k$, and acceleration is the requested value. For the
nine-second trip with $b=0$, evaluating the budget at $T=9$
gives $27/2^{43}$ m. A slower motion still uses the velocity **limit**
in this calculation.

Without a jerk limit keep $b$ and use the nominal $k=2^{-48}V$.
The detailed position row adds phase rounding $8uST$ to $b+kT+r$,
where $S$ is the greatest velocity magnitude at phase joins and
the target. The velocity miss is bounded by $8uS$. For the shifted
gate even $k/2=3/2^{49}$ times one second covers the single step.
Use [the full table](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/spec/motion.md#11-all-tolerances) for the
rounding of the coefficients themselves, underflow, changed time
units, missing limits, directional limits and groups. Substituting
zero for a missing bound can give a false guarantee.

In particular, for a trip shorter than 7 ms with a moving end the
ordinary values of $r$ and $k$ are only tested. The contract allows
a change of time units. Also a tolerance below $10^{-60}$ in planner
units can count as zero. Check the [input rules](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/spec/motion.md#what-is-too-small-to-count)
when the scales differ greatly.

## What must a competing motion achieve?

Compare a successful jerk-limited answer of duration $T$ with an
admissible rival of duration $s$ ending with the prescribed
acceleration. Let $x,y$ be the rival's signed position and velocity
errors. Its end must pass the backward settled-velocity check. The
ordinary comparison uses a smaller allowance so the calculation has
room for rounding.

$$
|x|+s|y|\le (b+ks+r)/2,\qquad |y|\le k/2 .
$$

The $s|y|$ term converts a velocity error into a distance. A rival
using its whole velocity allowance of $k/2$ has only $(b+r)/2$
left for position.

In [`Clause.antt`](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/rattle/fast/specs/Clause.antt),
`Within` combines the settled check (`Keeps-at`), these inequalities
(`Counts-by`) and one more condition (`Or-exact`). The field `q.r`
contains **both** $b$ and $r$. If neither end is moving and this
sum is zero, both errors must vanish. With positive $b$, even a
rest-to-rest rival can use the inequalities. `NoLater` applies
the following time bound to every rival that passes.

$$
T\le s+2^{-38}s+2^{-40}\ {\rm s}.
$$

With $s=9$ s this permits $37/2^{40}$ s extra. With $b=3$ m a
13.5 m rest-to-rest trip in $17/2$ s counts, since it misses by
$3/2$ m. The 12 m solution uses the whole 3 m allowance. It is an
eligible endpoint, yet the comparison does not require the planner
to beat that particular solution. Hence the opening calculation
alone cannot predict the returned duration.

Without a jerk limit a comparison trip must have the exact target
velocity. Every such admissible trip with $|x|\le(b+ks+r)/2$ counts.
The planner rounds the combined distance down for the landing and
allows for this in the comparison. For $b=3$ the 13.5 m trip now
takes $13.5/3+3=7.5$ s and counts. The 12 m trip takes 7 s and
again uses the full allowance.
[`Bow-Least`](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/rattle/fast/specs/Parabola.antt) bounds the
planned time before phase rounding by
$(1-2^{-39})AT\le As+k/2$ in the symmetric case. The rest
formula in `parabola_plan.rt` calls `parabola.rt` with that distance
and rate. A slide at rest already within $b$ of its rest target can
stay there. For moving ends the planner can try a peak or cruise
directly before working through blocked times.

## Which times count together?

For a group, [`NoLater-on`](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/rattle/fast/specs/Paced.antt)
uses the $2^{-38}s+2^{-40}$ seconds of slack for the common clock.
A competing time must be representable in binary64, meet the timing
request and leave each joint a counted motion after its recovery.
Each uses its own $b$. With equal limits and a jerk bound, `Reaches` in `Group.antt`
uses the same `Within` as one joint. For these position moves with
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

The example run used 17 and 15 ticks respectively. Both slides held
a position near 13.5 m. The untimed calls below can finish between
ticks.

For unequal directions, use the larger speed limit for $V$.
The rival must also fit the directional limits, including its
backward settled velocity. Write $V_s$ for the smaller speed limit
in magnitude. [`Slight`](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/rattle/fast/specs/Sided.antt)
adds two tests, alone and in a group. With $g=(3/4)2^{-39}V_s$,
require $|y|\le g$ and $|x|\le (b+r)/2+gs$. This matters when
one direction is much slower than the other.

## When can the limits change?

A small starting excess, up to a share $10^{-12}$ for the symmetric
case, can count as inside with the effective limit raised to cover
the starting velocity, acceleration or settled velocity. Use the
limits that count in the formulas above. The target gets no such
allowance.

Near a jump between moving states the
planner may increase eligible limits by at most a share $2^{-42}$
if this saves a factor of at least $1+2^{-10}$ or it found no
ordinary answer. A finite limit moves up 1024 binary64 steps, capped
at the last number below $10^9$. A missing limit stays missing.
The start including its settled velocity must fit. A zero limit,
unequal directions or a finite position-control speed limit above
999999999 excludes the increase.

Alone, both ends must be moving. Velocity counts, and acceleration
counts only with a jerk bound. In a group one joint can supply the
moving start and another the moving finish. The saving is measured
on the common clock. All eligible members can then get the increase,
even a member at rest at both ends. Excluded members keep their
limits. A group waiting for recovery gets no such retry.
The planner records whether there was an ordinary answer. The public
library does not expose that distinction, so the saving test is a
planner guarantee. Finding every useful shortcut and accepting every
rounded state again are tested. [The exact exceptions](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/spec/motion.md#promise-a-start-next-to-a-jump)
matter for a group or for different limits in each direction.

## Read the motion once

`sample` evaluates the returned trajectory at the supplied time and
rounds each component once towards zero. For example $1/6$ becomes
$\lfloor 2^{55}/6\rfloor/2^{55}$ since the spacing there is
$2^{-55}$. The floor means the greatest integer no larger than its
argument. [The sampler](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/rattle/motion/src/sample.rt) can use
a pair of floating-point numbers and a bound on the remaining
error. If the entire interval rounds to one value, that answer is
settled. Otherwise it can fall back to exact arithmetic. Repeatedly
adding the previous rounded sample would solve a different problem.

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

---

[Back inside the limits](07-back-inside-the-limits.md) · [Contents](Home.md) · [One control cycle at a time](09-one-control-cycle-at-a-time.md)
