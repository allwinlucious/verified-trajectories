# 5. The missing seconds

**Can the slide spend 2 s between the gates?** Recall the first gate
at $1/2$ m and the second at 2 m. The required velocities are 1 and
2 m/s. Without a jerk limit, braking for half a second and accelerating
for the remaining $3/2$ s gives the smallest possible displacement.
Its two areas are $3/8$ and $15/8$ m. Even this trip covers $9/4$ m,
too far for gates only $3/2$ m apart.

## Find the whole gap

To keep the area small, stay as low as the endpoints allow. In the
slide's units the velocity can fall no lower than $1-t$ from the
start, or $2-(T-t)$ looking back from the end. Take the higher of
these lines and the lower speed limit $-3$. For $1\le T\le9$ the two
lines meet at or above that limit. Their meeting velocity is
$w=(3-T)/2$. The durations on either side are $1-w$ and $2-w$.
For $T=2$ this gives $w=1/2$. Multiply the average velocities
$3/4$ and $5/4$ by the times $1/2$ and $3/2$ to recover the
two areas above. For general $T$ the same products give

$$
L(T)=\frac{1-w^2}{2}+\frac{4-w^2}{2}
=\frac52-\frac{(3-T)^2}{4}.
$$

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figures/blocked-dark.svg">
  <img src="figures/blocked-light.svg" width="760" alt="The minimum displacement exceeds the gate spacing strictly between one and five seconds. At both ends it equals the spacing.">
</picture>

Subtract $3/2$. The excess is $(T-1)(5-T)/4$, strictly positive
between 1 and 5. At 1 s the direct ramp works. At 5 s the velocity
falls to $-1$ in 2 s and rises to 2 in 3 s. The first leg has zero
signed area. The second covers $3/2$ m. During this manoeuvre the
slide actually travels backwards. It passes through zero velocity,
so it can wait there for any extra time. Less than 1 s cannot supply
the velocity change. The exact set of durations is therefore
$\{1\}\cup[5,\infty)$. Read this as “one second or any time from
five seconds onwards.”

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figures/gates-dark.svg">
  <img src="figures/gates-light.svg" width="760" alt="One second gives the requested area. The least area in two seconds is too large. A five-second route cancels part of its area by reversing.">
</picture>

A time is **blocked** here if it lies after the first arrival yet
admits no motion to the requested state. Testing a single time and
then discarding all earlier times on failure would throw away the
one-second answer.

## A jump when a limit is added

Now require zero acceleration at both gates and any finite positive
jerk limit. During the first $\epsilon=\min(1,1/(2J))$
seconds, acceleration is at most $Jt\le1/2$. Even allowing full
acceleration for the rest of the second gives

$$
v(1)-v(0)=\int_0^1 a(t)\,dt\le\epsilon/2+1-\epsilon<1.
$$

This rules out the isolated second. Every such trip also obeys the old acceleration bound, so the
gap survives. The least time is at least 5 s, however large $J$ is.

Try $J=1$. The direct change now takes 2 s and covers 3 m.
For a trough at $w=-z$, with $z\ge0$, both changes reach the
acceleration limit. Chapter 3 gives times $2+z$ and $3+z$.
At that duration the lower graph of Chapter 4 covers

$$
L(5+2z)=\frac{(1-z)(2+z)+(2-z)(3+z)}2=4-z-z^2.
$$

Setting this equal to $3/2$ gives
$z=(\sqrt{11}-1)/2$ and $T=4+\sqrt{11}$ s. Check the root without
rounding it. At $z=1$ the area is 2, at $z=3/2$ it is $1/4$,
and it decreases throughout $0\le z\le3$. The trough fits the speed
limit. To exclude every earlier time, recall that times below 5 s
already failed. At 5 s this smooth lower graph just touches zero velocity
($z=0$) and covers 4 m. The five-second gate trip above reaches
$-1$ m/s and covers $3/2$ m. It needs acceleration jumps. As $z$ grows to the root, $5+2z$ runs through every
remaining earlier time, and even the lower graph goes too far.

## Why the limit is five

There is a way to round any velocity graph without violating its
acceleration bound. Extend it by its two end velocities. Replace
each velocity by the mean over the preceding $\delta$ seconds.
The new acceleration is the difference of the two window-end
velocities divided by $\delta$. Its magnitude is at most $A$, and
its change per second at most $2A/\delta$, since both ends move.
Choose $\delta=2A/J$. Start the new clock at the original first gate,
$p(0)=1/2$ m. At $t=0$ the whole window $[-\delta,0]$ reads
$v_0=1$, so the mean is 1 and its derivative is zero. At $T+\delta$
the window reads $v_f=2$ throughout. Integrate the mean velocity
from that starting position to get the new path.

To count its area, think of averaging copies delayed by every amount
from zero to $\delta$. A delay of $d$ adds $dv_0$ at the start
and $(\delta-d)v_f$ at the end. The average extra area is
$(v_0+v_f)\delta/2$. Start with a trip shorter **in signed displacement**
by that much. For the gates this means $D=3/2-3/J$. Solve
$5/2-w^2=3/2-3/J$ on the later branch. Its trough
$w=-\sqrt{1+3/J}$ must stay above or at $-3$. This requires
$1+3/J\le9$, or **$J\ge3/8$** in these units. At $J=1/2$ the
trough is $-\sqrt7$, still inside. The unsmoothed trip lasts
$3+2\sqrt{1+3/J}$ s. Add $2/J$ for smoothing. This upper bound
tends to 5, matching the lower bound. Between rest states the extra area
vanishes, so the least times differ by at most $2A/J$.

The proof checks that the fastest times approach five seconds even
though removing the jerk limit outright gives one second.

A `Joint` takes the current and target states, then the speed,
acceleration and optional jerk limits. Each state lists position,
velocity and acceleration. The remaining fields in order are control
(position or velocity), mode (how to coordinate joints), lower velocity
and acceleration limits and position tolerance. `plan_joints`
takes a list of these requests and returns motions in the same order.
Index `[0]` selects the first. Even with one joint, `min_duration`
sets a lower bound. The answer can come later.

```python
import motion

gate = motion.Joint((0.5, 1, 0), (2, 2, 0), 3, 1)
for lower in (1, 2, 5):
    print(lower, motion.plan_joints([gate], min_duration=lower)[0].duration)
print(motion.plan(gate.current, gate.target, 3, 1, 1).duration)
```

```text
1 1.0000000000000007
2 5.0
5 5.0
7.3166247903554
```

The first three times are approximately 1, 5 and 5 s. In the first
case the direct change lands on the gate. In the second the minimum
excludes that isolated time, so the search has to cross the gap.
The last call gives about 7.316625 s, the trough with limited jerk.
These are tests at particular inputs. Move the gate a rounding step
closer and a direct ramp can still count under Chapter 8's rules.

## Exercises

1. What is the least possible displacement in 3 s? Check the first
   permitted arrival by changing `lower` to 3.
2. On the five-second trip without a jerk limit, when is the slide furthest back? Use
   `extrema()` on the motion with a minimum of 5 s.

### Answers

1. The trough is zero, giving $5/2$ m. The gate trip must wait until 5 s.
2. The second zero of velocity occurs at 3 s. The slide then lies
   $1/2$ m behind the first gate, at position 0.

## Where this is in the code

[OneIdea.lean](https://github.com/allwinlucious/verified-trajectories/blob/aff5ff2d8e829f92ad79b3a84bd99a2897fc7ce6/lean/Trajectories/OneIdea.lean) gives the averaging construction
(`average`), its rest bound (`least_near_rest`) and the gate lower
bound and limit (`alone`, `alone_tends`). The limit only needs an
upper bound for sufficiently large jerk.

---

[Why nothing is shorter](04-why-nothing-is-shorter.md) · [Contents](Home.md) · [A common arrival](06-a-common-arrival.md)
