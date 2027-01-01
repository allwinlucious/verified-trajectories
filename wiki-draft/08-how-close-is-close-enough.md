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
to zero. A positive value requires a finite jerk limit. It adds no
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
<!-- check at release: confirm the single-joint endpoint allowances and the effective limits in the final contracts. -->

Without a jerk limit take $b=0$ and use the nominal $k=2^{-48}V$.
The detailed position row adds phase rounding $8uST$ to $kT+r$,
where $S$ is the greatest velocity magnitude at phase joins and
the target. The velocity miss is bounded by $8uS$. For the shifted
gate even $k/2=3/2^{49}$ times one second covers the single step.
Use [the full table](https://github.com/allwinlucious/verified-trajectories/blob/4b67c06d1d17b22f56e6e54e1a6280f6fcb2165c/spec/motion.md#11-all-tolerances) for the
rounding of the coefficients themselves, underflow, changed time
units, missing limits, directional limits and groups. Substituting
zero for a missing bound can give a false guarantee.

In particular, for a trip shorter than 7 ms with a moving end the
ordinary values of $r$ and $k$ are only tested. The contract allows
a change of time units. Also a tolerance below $10^{-60}$ in planner
units can count as zero. Check the [input rules](https://github.com/allwinlucious/verified-trajectories/blob/4b67c06d1d17b22f56e6e54e1a6280f6fcb2165c/spec/motion.md#what-is-too-small-to-count)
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

Between rest states with $b=0$ only exact arrivals count. For **every**
counted rival the answer satisfies

$$
T\le s+2^{-38}s+2^{-40}\ {\rm s}.
$$

With $s=9$ s this permits $37/2^{40}$ s extra. With $b=3$ m a
13.5 m rest-to-rest trip in $17/2$ s counts, since it misses by
$3/2$ m. The 12 m solution uses the whole 3 m allowance. It is an
eligible endpoint, yet the comparison does not require the planner
to beat that particular solution. Hence the opening calculation
alone cannot predict the returned duration.
<!-- check at release: compare Within, Or-exact and NoLater for positive tolerance, both alone and on the group clock. -->

Without a jerk limit a comparison trip must have the exact target
velocity and $|x|\le(ks+r)/2$. The time allowance changes too.
[`Bow-Least`](https://github.com/allwinlucious/verified-trajectories/blob/4b67c06d1d17b22f56e6e54e1a6280f6fcb2165c/rattle/fast/specs/Parabola.antt) bounds the
planned time before phase rounding by
$(1-2^{-39})AT\le As+k/2$ in the symmetric case. In a group the
comparison uses common times representable in binary64, restricted
by any timing request. Each joint has its own acceptance test.
For jerk-limited group position moves with nonzero limits the
displacement used for comparison is rounded once.

A small starting excess, up to a share $10^{-12}$ for the symmetric
case, can count as inside with the effective limit raised. There
is also a separate option near a jump between moving states. The
planner may increase eligible limits by at most a share $2^{-42}$
if this saves a factor of at least $1+2^{-10}$ or it found no
ordinary answer. The planner records which case applied. The public
library does not expose that distinction. Finding every useful
shortcut and accepting every rounded state again are tested.
[The exact exceptions](https://github.com/allwinlucious/verified-trajectories/blob/4b67c06d1d17b22f56e6e54e1a6280f6fcb2165c/spec/motion.md#promise-a-start-next-to-a-jump)
matter for a group or for different limits in each direction.
<!-- check at release: verify the raised-limit retry conditions and group exceptions after migration. -->

## Read the motion once

`sample` evaluates the returned trajectory at the supplied time and
rounds each component once towards zero. For example $1/6$ becomes
$\lfloor 2^{55}/6\rfloor/2^{55}$ since the spacing there is
$2^{-55}$. The floor means the greatest integer no larger than its
argument. [The sampler](https://github.com/allwinlucious/verified-trajectories/blob/4b67c06d1d17b22f56e6e54e1a6280f6fcb2165c/rattle/motion/src/sample.rt) can use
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

for b in (0, 3):
    trip = motion.plan((0, 0, 0), (15, 0, 0), 3, 1, 1, tolerance=b)
    print(trip.duration, trip.sample(10), trip.first_time_at(15))
print(motion.plan((0.5, 1, 0), (2-2**-52, 2, 0), 3, 1).duration)
```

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
