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

A time is **blocked** here if it lies after the first arrival yet
admits no motion to the requested state. Testing a single time and
then discarding all earlier times on failure would throw away the
one-second answer.

## A jump when a limit is added

Now require zero acceleration at both gates and any finite positive
jerk limit. A one-second transfer would need acceleration 1 almost
everywhere. Starting at zero and rising continuously loses a positive
area. Every such trip also obeys the old acceleration bound, so the
gap survives. The least time is at least 5 s, however large $J$ is.

Try $J=1$. The direct change now takes 2 s and covers 3 m.
For a trough at $w=-q$, with $q\ge0$, both changes reach the
acceleration limit. Chapter 3 gives times $2+q$ and $3+q$.
At that duration the lower graph of Chapter 4 covers

$$
L(5+2q)=\frac{(1-q)(2+q)+(2-q)(3+q)}2=4-q-q^2.
$$

Setting this equal to $3/2$ gives
$q=(\sqrt{11}-1)/2$ and $T=4+\sqrt{11}$ s. Check the root without
rounding it. At $q=1$ the area is 2, at $q=3/2$ it is $1/4$,
and it decreases throughout $0\le q\le3$. The trough fits the speed
limit. To exclude every earlier time, recall that times below 5 s
already failed. At 5 s the lower graph just touches zero velocity
($q=0$). As $q$ grows to the root, $5+2q$ runs through every
remaining earlier time, and even the lower graph goes too far.

## Why the limit is five

There is a way to round any velocity graph without violating its
acceleration bound. Extend it by its two end velocities. Replace
each velocity by the mean over the preceding $\delta$ seconds.
The new acceleration is the difference of the two window-end
velocities divided by $\delta$. Its magnitude is at most $A$, and
its change per second at most $2A/\delta$, since both ends move.
Choose $\delta=2A/J$. The averaged trip starts and ends with zero
acceleration and lasts $\delta$ longer.

To count its area, think of averaging copies delayed by every amount
from zero to $\delta$. A delay of $s$ adds $sv_0$ at the start
and $(\delta-s)v_f$ at the end. The average extra area is
$(v_0+v_f)\delta/2$. Start with a trip shorter **in distance** by
that much. For the gates this means $D=3/2-3/J$. In the preceding
formula for $L(T)$ the later solution is $3+2\sqrt{1+3/J}$ for
$J\ge1$. Add $2/J$ for smoothing. This upper bound tends to 5,
which matches the lower bound. Between rest states the extra area
vanishes, so the least times differ by at most $2A/J$.

[`OneIdea.average`, `least_near_rest`, `alone` and `alone_tends`](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/lean/Trajectories/OneIdea.lean)
formalize these steps. Substituting $e=0$ in a profile and taking a
limit of optimal times are different operations at this jump.

A `Joint` packages a current state, target and limits. `plan_joints`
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

The first three times are approximately 1, 5 and 5 s. In the first
case the direct change lands on the gate. In the second the minimum
excludes that isolated time, so the search has to cross the gap.
The last call gives about 7.316625 s, the trough with limited jerk.
These are tests at particular inputs. Move the gate a rounding step
closer and a direct ramp can still count under Chapter 8's rules.

## Exercises

1. What is the least possible displacement in 3 s? Check the first
   permitted arrival by changing `lower` to 3.
2. On the five-second trip, when is the slide furthest back? Use
   `extrema()` on the motion with a minimum of 5 s.

### Answers

1. The trough is zero, giving $5/2$ m. The gate trip must wait until 5 s.
2. The second zero of velocity occurs at 3 s. The slide then lies
   $1/2$ m behind the first gate, at position 0.

---

[Why nothing is shorter](04-why-nothing-is-shorter.md) · [Contents](Home.md) · [A common arrival](06-a-common-arrival.md)
