# 7. Back inside the limits

**How soon can an overspeed slide return to its limits?** The slide enters at 4
m/s just as the speed limit drops to 3 m/s. Without a jerk limit, braking at 1
m/s² takes 1 s. By then the slide is already $7/2$ m along the rail, and only
there does the ordinary planning problem begin. Simply correcting the excess
velocity in the input would lose that distance.

## A ramp before the main trip

The motion now has two parts, a **recovery** that returns the slide to its
limits and a main trip from there to the target. Keep the target at 15 m, with
zero final velocity and acceleration. Take $J=1$ and start with zero
acceleration. Velocity must fall by 1 m/s. In the first second acceleration can
fall only to $-1$. That triangle removes $1/2$ m/s. Holding $-1$ for another
half second removes the rest. The recovery time is $T_r=3/2$ s. The state there
has $v=3,a=-1$. Its settled velocity is $3-1/2=5/2$, so the main trip really
can start there.

The recovery also covers distance. Constant jerk gives a linear acceleration, a
quadratic velocity and a cubic position. Integrating successively over a phase
of length $\Delta t$ from $(p,v,a)$ gives

$$
\begin{aligned}
a_{\rm end}&=a+j\Delta t,\\
v_{\rm end}&=v+a\Delta t+j(\Delta t)^2/2,\\
p_{\rm end}&=p+v\Delta t+a(\Delta t)^2/2+j(\Delta t)^3/6 .
\end{aligned}
$$

The first second covers $4-1/6=23/6$ m. The hold covers $(7/2+3)(1/2)/2=13/8$
m. Together they cover $131/24$ m, leaving $229/24$ m. The main trip starts
with **negative acceleration**, so use the endpoint construction in Chapter 4.

Raise acceleration from $-1$ to zero in 1 s. This costs another
$1/2$ m/s and covers $3-1/2+1/6=8/3$ m. At $t=5/2$ the slide
has $55/8$ m left and velocity $5/2$. Try a short rise followed by braking to rest.
Let each ramp of the rise last $t_b$ seconds. The acceleration
triangle has area $t_b^2$, so the peak velocity is $w=5/2+t_b^2$.
Braking takes $w+1$ seconds. The distance
equation from Chapter 3 becomes

$$
(5/2+w)t_b+w(w+1)/2=55/8.
$$

The left side increases throughout. It is 6.86803 at $t_b=0.392$ and 6.87597 at
$0.393$, so the solution lies between. Halving that interval repeatedly gives
$t_b\approx0.392878$ and $w\approx2.65435$, below the speed limit. The rise is
short enough to need no hold. The time from entry is
$5/2+2t_b+w+1\approx6.94011$ s.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figures/recovery-dark.svg">
  <img src="figures/recovery-light.svg" width="760" alt="Speed drops to the limit at 1.5 s. Acceleration is still negative until 2.5 s. A small rise in speed precedes the final stop.">
</picture>

The library reports both the broken limit and the recovery time. It numbers its
input checks. Rule 17 tests the current velocity, 18 the current acceleration
and 19 the settled velocity. `check` shows which one failed. The `recovery`
field of a successful trajectory gives the time spent getting back.

```python
import motion

args = ((0, 4, 0), (15, 0, 0), 3, 1, 1)
print(motion.check(*args))
trip = motion.plan(*args)
print(trip.recovery, trip.sample(trip.recovery), trip.duration)
```

```text
Reason(rule=17, joint=0, value=4.0, text='the current velocity is past the speed limit')
1.5 State(p=5.458333333333333, v=3.0, a=-1.0) 6.940107804605894
```

The library rounds the recovered state and brings any component still past its
limit back to the boundary. It passes that state to the ordinary planner. At
1.5 s the sample is approximately $(5.45833,3,-1)$. Replacing the $-1$ by zero
would let the slide coast at once, which the jerk bound forbids.

A start can need recovery although its velocity and acceleration are both
within the limits. The state $(0,11/4,1)$ passes the first two checks, but its
settled velocity is $11/4+1/2=13/4>3$. Rule 19 alone calls for recovery. Even
full negative jerk takes the slide through the speed limit before acceleration
reaches zero. The target gets no recovery. It must already fit when read
backwards.

## What exactly is minimized?

The library minimizes the recovery time on its own, apart from the main trip.
In the example every allowed acceleration is at least $\max(-t,-1)$.
Integrating that lower bound shows that no rival has shed more velocity at any
earlier instant. The proof checks that the constructed recovery is the quickest
allowed return under these conditions.

A smaller excess can be removed entirely on the ramp. Take an excess $x>0$ and
zero acceleration. In time $t$ the ramp sheds $Jt^2/2$ until the acceleration
reaches $-A$. After that a hold removes the rest. Solving for the time gives

$$
T_r=\begin{cases}
\sqrt{2x/J} & x\le A^2/(2J),\\
A/J+(x-A^2/(2J))/A & x>A^2/(2J).
\end{cases}
$$

This calculation assumes symmetric positive limits and enough room to remove
braking acceleration without crossing the opposite speed limit. If the braking
acceleration has magnitude $C$ at re-entry, releasing it costs $C^2/(2J)$ in
velocity. From $+V$ down to $-V$ there is room for $2V$, so

$$
C^2/(2J)\le 2V\quad\Longrightarrow\quad C\le 2\sqrt{JV}.
$$

This bound is an **acceleration**, in m/s². When $A$ is larger the library can
cap the recovery acceleration at this smaller value, rounded down.

“Quickest” also depends on which recoveries count as rivals. In position
control with a jerk bound, a rival must remove any acceleration excess at full
jerk and respect the acceleration limit thereafter. Its speed can stray only as
far as the starting velocity and the unavoidable change while removing the
initial acceleration allow. Here $a_0=0$, so a rival that first speeds up
beyond 4 m/s does not count. Position is free.

The ordinary limits do not hold throughout recovery. The contract bounds how
far the velocity can stray outside them and allows a small step where the
rounded end state is brought inside. `recovery` rounds the time upwards, so
sampling there reaches the main trip. `duration` also rounds up for this kind
of trip. `phases`, `extrema` and both first-time queries refuse it.

Minimizing recovery time first and then the main trip need not
minimize their sum. A slower return could finish nearer the fixture.

## How much of the common clock remains?

Recovery uses up part of a common time. Pair the overspeed slide with one
making the original 9 s trip from rest. At a proposed common time $T$, joint
$i$ has $T-T_{r,i}$ for its main trip. At 9 s that leaves the first slide
$15/2$ s and the second all 9 s. With a half-second period they both finish on
tick 18. The second slide is already moving while the first is still braking.

The group search treats each recovery as time already spent. Minimum durations
and cycle counts include it. If the subtraction is inexact, the planner takes
the largest representable number no greater than the time left. Each main trip
can thus end up to one rounding step early. All report the same group duration.
In a group waiting for recovery, the planner neither stretches a recovery nor
raises limits to avoid a detour. On a line, the leading joint sets both
recovery phase times and the other joints scale its rate. Staying on the line
at every instant during recovery is tested.

A very large excess can be refused if rounding would make the step
too large. No recovery is available with a zero limit.

## What if the limits differ by direction?

With unequal limits the cap on the braking acceleration changes. In position
control the room to release the acceleration is now $v_{\max}-v_{\min}$. For
the recovery alone, cap each acceleration limit in magnitude at
$\sqrt{2j_{\max}(v_{\max}-v_{\min})}$, rounded down to binary64. A narrow range
alone therefore never rules out recovery.

Take velocities in $[-0.5,1.5]$ m/s, accelerations in $[-3,1]$ m/s²
and jerk limit 1 m/s³. The cap is $\sqrt{2\cdot1\cdot2}=2$ m/s²,
so the braking limit becomes $-2$ and the upper limit stays at 1.
From 4.5 m/s with zero acceleration, ramp to $-2$ in 2 s to lose
2 m/s. Hold for another half second to lose 1 m/s. At 2.5 s the
slide is back at 1.5 m/s. Releasing the brake at full jerk now costs
$2^2/(2\cdot1)=2$ m/s, just enough to reach the opposite limit.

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

## Where this is in the code

[Recovery.recoveryTime_isLeast](https://github.com/allwinlucious/verified-trajectories/blob/aff5ff2d8e829f92ad79b3a84bd99a2897fc7ce6/lean/Trajectories/RecoveryCases.lean) gives the minimum with
its range condition. The [recovery rules](https://github.com/allwinlucious/verified-trajectories/blob/aff5ff2d8e829f92ad79b3a84bd99a2897fc7ce6/spec/motion.md#4-starting-outside-the-limits) describe
the rivals. [outside/src/plan.rt](https://github.com/allwinlucious/verified-trajectories/blob/aff5ff2d8e829f92ad79b3a84bd99a2897fc7ce6/rattle/outside/src/plan.rt) joins the parts and
[Left-for](https://github.com/allwinlucious/verified-trajectories/blob/aff5ff2d8e829f92ad79b3a84bd99a2897fc7ce6/rattle/fast/specs/Paced.antt) accounts for time left in a group.

---

[A common arrival](06-a-common-arrival.md) · [Contents](Home.md) · [How close is close enough](08-how-close-is-close-enough.md)
