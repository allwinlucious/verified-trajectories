# 1. From rest to rest

**Can the slide travel 15 m in 7 s and stop?** At 3 m/s for seven seconds it
would cover 21 m, six metres more than needed. Starting costs some of those
metres. The first second, even at full acceleration, gives only half a metre.
Draw that first second before deciding whether six metres of slack is enough.

## Read the area

On a graph of velocity, distance is an area, and the area shows what starting
and stopping cost. Let $p(t)$ be the position in metres at time $t$ in seconds.
Its rate of change $v(t)$ is velocity, positive towards the fixture. The rate
of change of velocity is acceleration $a(t)$.

A velocity of 3 m/s sustained for 2 s adds 6 m to the position. That product is
the area of a rectangle on the velocity graph. When the velocity changes,
narrower rectangles follow it. The limit of their sum, the integral, gives the
displacement $D$ in duration $T$. The subscripts $0$ and $f$ mark the starting
and finishing readings.

$$
D=p_f-p_0=\int_0^T v(t)\,dt .
$$

An area below the axis counts negatively. The bars in $|v|$ give the magnitude
of velocity, or speed. The speed limit $V$ is in m/s and the acceleration limit
$A$ in m/s². For now the slide starts and ends at rest, so $v_0=v_f=0$. Its
limits are $|v|\le V=3$ and $|a|\le A=1$ in these units. The rate of change of
acceleration is jerk. This chapter sets no jerk limit, so acceleration can
change abruptly.

At 1 m/s² the slide needs at least 3 s to gain 3 m/s. Even if the
motor starts braking as late as possible, it needs another 3 s to
lose that speed. In a 7 s trip the two intervals fit side by side
with one second to spare.

Full acceleration for 3 s gives a triangle of area $3\cdot3/2=9/2$ m. Moving at
the speed limit would give twice that area, so the triangle also measures the
distance lost by starting. Braking loses another $9/2$ m. In 7 s at most
$21-9=12$ m remain. The 15 m trip does not fit.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figures/area-dark.svg">
  <img src="figures/area-light.svg" width="760" alt="Seven seconds give 12 m. One more second of cruise raises that to 15 m. The two missing corners cost 9 m.">
</picture>

The dashed line is the speed limit. In 8 s the rectangle below it has area 24
m. Removing the two corners leaves exactly 15 m. The line around the coloured
area is itself a possible velocity. It uses accelerations $+1,0,-1$ for 3, 2
and 3 s. Each such piece with an unchanged rule is called a **phase**. The same
three phases give the motion and explain the lost area.

## What if the corners meet?

A short trip has no time to reach the speed limit, so it needs its own formula.
Starting from rest gives $v(t)\le 0+At$. Finishing at rest gives
$v(t)\le 0+A(T-t)$, since the slide must be able to brake to zero in the time
left. The first zero is the starting velocity and the second the final
velocity.

For example, take the instant 6 s into a proposed 7 s trip. The motor could
have reached 3 m/s long ago. But with just 1 s left, a slide at 2 m/s would
still be moving at the deadline. The bound from the finish is 1 m/s there. The
lowest of the three bounds at each instant gives the graph

$$
v(t)=\min\{At,V,A(T-t)\}.
$$

The slide can follow this graph. Its slopes are $A$, zero or $-A$, and it joins
the two zero velocities. Every other permitted graph lies on or below it, so
its area is the largest possible displacement in time $T$.

For $T<2V/A$ the two sloping lines meet below the speed limit. The graph is a
triangle of height $AT/2$, so its area is $AT^2/4$. For longer trips the
rectangle loses two corners, each of area $V^2/(2A)$. At the changeover between
the two cases the area is $V^2/A$. For the slide the changeover comes at 6 s
and 9 m, so the 15 m request uses the trapezoid. Solving $15=3T-9$ for $T$
recovers 8 s.

For $D<0$ turn the velocity graph upside down and measure the distance as
$|D|$. Solve $|D|=AT^2/4$ below the changeover and $|D|=VT-V^2/A$ above it. The
least duration $T_*$ is

$$
T_*=\begin{cases}
2\sqrt{|D|/A} & |D|\le V^2/A,\\
|D|/V+V/A & |D|\ge V^2/A .
\end{cases}
$$

The largest area grows with time, so every shorter trip has too little area. A
longer trip is always possible, because the slide can wait at rest for the
extra time. The proof checks that a trip between rest states exists exactly
when the allowed time is at least $T_*$.

## Ask for a motion

The library can check the hand calculation. The Python call takes two states in
the order (position, velocity, acceleration), then the limits in the order
speed, acceleration and optionally jerk. Omitting `j_max` permits acceleration
jumps. For this single joint the starting acceleration is then ignored, and the
requested final acceleration must be zero. `plan` treats the joint as a group
of one with no minimum duration or cycle period. It returns a description of
the whole motion, called a trajectory. Its `duration` is in seconds, `sample`
reads the state at a given time, and `phases()` lists the phases in order with
their lengths and starting states.

```python
import motion

trip = motion.plan((0, 0, 0), (15, 0, 0), v_max=3, a_max=1)
print(trip.duration, trip.sample(1), trip.sample(4))
for phase in trip.phases():
    print(phase)
```

```text
8.0 State(p=0.5, v=1.0, a=1.0) State(p=7.5, v=3.0, a=0.0)
Phase(start=0.0, length=3.0, jerk=0.0, p=0.0, v=0.0, a=1.0)
Phase(start=3.0, length=2.0, jerk=0.0, p=4.5, v=3.0, a=0.0)
Phase(start=5.0, length=3.0, jerk=0.0, p=10.5, v=3.0, a=-1.0)
```

The three lengths are 3, 2 and 3 s. The first sample is one second up the ramp,
at $(1/2,1,1)$. The second is one second into the cruise. Adding 3 m to the
first triangle's $9/2$ m gives $(15/2,3,0)$. At a switch between phases, the
acceleration belongs to the phase that begins there. This is why the first
phase starts at acceleration 1 although the call supplied 0. Chapter 8 accounts
for small differences between hand calculations and returned numbers.

The limits concern the motion along one coordinate only. A position stop, an
obstacle or a forbidden stretch of rail must be checked separately.

## Exercises

1. Move the fixture to 4 m. What are the peak velocity and duration?
2. For which target does the slide reach 3 m/s at a single instant only?
   Check both exercises by changing the target in `plan` and sampling halfway.

### Answers

1. The triangle has duration $2\sqrt4=4$ s and height 2 m/s.
2. At $D=3^2/1=9$ m the triangle lasts 6 s. Its tip at 3 s is at
   $9/2$ m. A longer trip has a cruise.

## Where this is in the code

[Position1D.exists_moves_iff](https://github.com/allwinlucious/verified-trajectories/blob/aff5ff2d8e829f92ad79b3a84bd99a2897fc7ce6/lean/Trajectories/Position1D.lean) is the theorem
(the statement with its proof) for exact real numbers. The
[contract for plan](https://github.com/allwinlucious/verified-trajectories/blob/aff5ff2d8e829f92ad79b3a84bd99a2897fc7ce6/rattle/motion/src/plan.rt) says what a successful call must
deliver. A search can fail even when a motion exists.

---

[Contents](Home.md) · [A joint already moving](02-a-joint-already-moving.md)
