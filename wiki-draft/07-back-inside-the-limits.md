# 7. Back inside the limits

**How soon can an overspeed slide return to its limits?**
The slide enters at 4 m/s just as the speed limit drops to 3 m/s.
Without a jerk limit, braking at 1 m/s²
takes 1 s. The slide is already $7/2$ m along the rail when the
ordinary planning problem begins. Erasing the excess velocity from
the input would erase that distance too.

## A ramp before the main trip

Keep the target at 15 m, with zero final velocity and acceleration.
Now take $J=1$ and start with zero acceleration. Velocity must fall
by 1 m/s. In the first second acceleration can fall only to $-1$.
That triangle removes $1/2$ m/s. Holding $-1$ for another half
second removes the rest. The recovery time is $T_r=3/2$ s.
The state there has $v=3,a=-1$. Its settled velocity is $3-1/2=5/2$,
so the main motion really can start there.

Account for the distance as well. Constant jerk gives a straight
acceleration, a quadratic velocity and a cubic position. Integrating
successively over an interval of length $s$ from a state $(p,v,a)$ gives

$$
\begin{aligned}
a_{\rm end}&=a+js,\\
v_{\rm end}&=v+as+js^2/2,\\
p_{\rm end}&=p+vs+as^2/2+js^3/6 .
\end{aligned}
$$

The first second covers $4-1/6=23/6$ m. The hold covers
$(7/2+3)(1/2)/2=13/8$ m. Add them to get $131/24$ m,
leaving $229/24$ m. The main trip starts with **negative
acceleration**, so use the endpoint construction in Chapter 4.

Use `check` to ask which limit is exceeded. The `recovery` field of
a successful trajectory tells how much time was spent getting back.

```python
import motion

args = ((0, 4, 0), (15, 0, 0), 3, 1, 1)
print(motion.check(*args))
trip = motion.plan(*args)
print(trip.recovery, trip.sample(trip.recovery), trip.duration)
```

Here `check` reports rule 17, the excess velocity.
[`outside/src/plan.rt`](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/rattle/outside/src/plan.rt)
rounds the recovered state and brings any component still past its
limit back to the boundary. It passes that state to the ordinary
planner. At 1.5 s the sample is approximately $(5.45833,3,-1)$.
Replacing the $-1$ by zero would allow the slide to coast at once,
which the jerk bound forbids. The whole trip takes about 6.94011 s,
including recovery. A state can also need recovery through its settled
velocity alone. A target must already fit when read backwards.

## What exactly is minimized?

In this example every allowed acceleration is at least
$\max(-t,-1)$. Integrating that lower bound shows that no rival
has shed more velocity at any earlier instant. The constructed
recovery attains the bound. A smaller excess can be removed entirely
on the ramp. For an excess $x>0$ from zero acceleration, the ramp
sheds $Jt^2/2$ before it reaches $-A$. Solve for the time, adding a
hold if necessary.

$$
T_r=\begin{cases}
\sqrt{2x/J} & x\le A^2/(2J),\\
A/J+(x-A^2/(2J))/A & x>A^2/(2J).
\end{cases}
$$

This calculation assumes symmetric positive limits and enough room
to remove braking acceleration without crossing the opposite speed
limit. A ramp from $-A$ to zero loses $A^2/(2J)$, while the full
speed range has width $2V$. In a narrower range the library uses
a reduced recovery cap based on $2\sqrt{JV}$, rounded down.
Read [the recovery rules](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/spec/motion.md#4-starting-outside-the-limits)
before using the formula outside the example.

In position control with a jerk bound, a competing recovery must
remove any acceleration excess at full jerk and respect the
acceleration limit thereafter. Its speed can stray only as far as
the starting velocity and the unavoidable change while removing
the initial acceleration allow. Here $a_0=0$, so a rival that
speeds up beyond 4 m/s first does not count. Position is free. The ordinary limits do
not hold throughout recovery. The contract bounds the excursion
and allows a small step where the rounded end state is brought
inside. `recovery` rounds the time upwards, so sampling there reaches
the main part. `duration` also rounds up for this kind of trip.
`phases`, `extrema` and both first-time queries refuse it.

[`Recovery.recoveryTime_isLeast`](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/lean/Trajectories/RecoveryCases.lean#L703)
covers the explicit construction with its range condition.
[`recovery`](https://github.com/allwinlucious/verified-trajectories/tree/d943cbbd522b08fd096bc3db6335d39048dbbe6e/rattle/recovery/src/) and
[`outside`](https://github.com/allwinlucious/verified-trajectories/tree/d943cbbd522b08fd096bc3db6335d39048dbbe6e/rattle/outside/src/) separate the way back from the
main plan. Minimizing each in order need not minimize the sum. A
slower return could finish nearer the fixture.

## How much of the common clock remains?

Pair the overspeed slide with one making the original 9 s trip from
rest. At a proposed common time $T$, joint $i$ has $T-T_{r,i}$ for
its main trip. At 9 s that leaves the first slide $15/2$ s and the
second all 9 s. With a half-second period they both finish on tick 18.
The second slide was already moving while the first was braking.

The group search treats each recovery as time already spent.
Minimum durations and cycle counts include it. If the subtraction
is inexact, `Left-for` in `Paced.antt` takes the largest binary64
number no greater than the time left. Each main trip can thus end
up to one rounding step early. All report the same group duration.
The planner neither stretches recovery nor raises limits to avoid
a detour in a group waiting for recovery. On a line the leader sets both recovery phase
times and the other joints scale its rate. Staying on the line at
every instant during recovery is tested.

A very large excess can be refused if rounding would make the step
too large. With genuinely different directional limits a start
outside the small rounding allowance is refused. No recovery is
available with a zero limit.

## Exercises

1. Set the entry velocity to $25/8$ m/s, keeping zero acceleration.
   What does `trip.recovery` report?
2. Keep the 4 m/s entry and omit `j_max`. How long does the whole
   trip take? Check `trip.duration` and the sample at 1 s.

### Answers

1. The excess is $1/8$ m/s. The ramp lasts $1/2$ s and leaves
   acceleration $-1/2$ m/s².
2. After 1 s the slide is at $7/2$ m. Reserve $9/2$ m for braking.
   The remaining 7 m at 3 m/s take $7/3$ s. The total is $19/3$ s.

---

[A common arrival](06-a-common-arrival.md) · [Contents](Home.md) · [How close is close enough](08-how-close-is-close-enough.md)
