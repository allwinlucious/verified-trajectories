# 1. From rest to rest

**Can the slide travel 15 m in 7 s and stop?** At 3 m/s for seven
seconds it would cover 21 m. Starting costs some of those metres. The
first second, even at full acceleration, gives only half a metre. Draw
that first second before deciding whether six metres of slack is enough.

## Read the area

Let $p(t)$ be the position in metres at time $t$ in seconds. Its rate of
change $v(t)$ is velocity, positive towards the fixture. The rate of
change of velocity is acceleration $a(t)$. A velocity of 3 m/s sustained
for 2 s adds 6 m to the position. That product is the area of a rectangle
on a velocity graph. Narrower rectangles follow a changing velocity.
Their limiting sum, the integral, gives the displacement in duration $T$.
Use subscripts $0$ and $f$ for the starting and finishing readings.

$$
D=p_f-p_0=\int_0^T v(t)\,dt .
$$

An area below the axis counts negatively. The bars in $|v|$ give
the magnitude of velocity, or speed. The speed limit $V$ is in m/s
and the acceleration limit $A$ in m/s². For now the slide starts and
ends at rest, $v_0=v_f=0$, with $|v|\le V=3$ and $|a|\le A=1$ in the
units above. The rate of change of acceleration is jerk. In this
chapter acceleration can change abruptly because there is no jerk
limit.

At 1 m/s² the slide needs at least 3 s to gain 3 m/s. Even if the
motor starts braking as late as possible, it needs another 3 s to
lose that speed. In a 7 s trip the two intervals fit side by side
with one second to spare.

Full acceleration for 3 s produces a triangle of area $3\cdot3/2=9/2$ m. Compared with going
at the limit, that triangle also measures the distance lost. Braking
loses another $9/2$ m. In 7 s at most $21-9=12$ m remain.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figures/area-dark.svg">
  <img src="figures/area-light.svg" width="760" alt="Seven seconds give 12 m. One more second of cruise raises that to 15 m. The two missing corners cost 9 m.">
</picture>

The dashed line is the velocity ceiling. In 8 s the available rectangle
has area 24 m. Removing the corners leaves exactly 15 m. The line around
the coloured area is itself a possible velocity. It uses accelerations
$+1,0,-1$ for 3, 2 and 3 s. A **phase** is one such piece with an unchanged
rule. The same three pieces both produce the answer and explain the lost
area.

## What if the corners meet?

Starting from rest gives $v(t)\le 0+At$. Finishing at rest gives
$v(t)\le 0+A(T-t)$, since the slide must be able to brake to zero in
the time left. Each zero comes from a different end of the trip.
For example, 6 s into a proposed 7 s trip, the motor could have
reached 3 m/s long ago. But with just 1 s left, even 2 m/s would
carry it past the deadline still moving. The bound from the finish
is 1 m/s. Taking the lowest of the three bounds at each instant gives

$$
v(t)=\min\{At,V,A(T-t)\}.
$$

Following this graph is possible. Its slopes are $A$, zero or $-A$,
and it joins the two zero velocities. Since every other graph lies
on or below it, integrating it gives the largest possible displacement.
For $T<2V/A$ the two sloping lines meet
below the ceiling. The graph is a triangle of height $AT/2$, so its
area is $AT^2/4$. For longer trips the rectangle loses two corners,
each of area $V^2/(2A)$. At the changeover the area is $V^2/A$.
For the slide the changeover comes at 6 s and 9 m. The 15 m request
therefore uses the trapezoid. Set $15=3T-9$ and solve for $T$ to
recover 8 s. For either direction, measure distance as $|D|$ before
choosing the branch. For $D<0$ turn the velocity graph upside down.
Solve $|D|=AT^2/4$ below the changeover and $|D|=VT-V^2/A$ above it.
The least duration $T_*$ is

$$
T_*=\begin{cases}
2\sqrt{|D|/A} & |D|\le V^2/A,\\
|D|/V+V/A & |D|\ge V^2/A .
\end{cases}
$$

The areas grow with time. Every shorter graph has too little area.
Waiting at rest supplies any extra time.
The proof checks that a trip between rest states exists exactly when
the allowed time is at least this long.

## Ask for a motion

The Python call takes two states in the order (position, velocity,
acceleration), then the limits in the order speed, acceleration and
optionally jerk. Omitting `j_max` permits acceleration jumps. For this
single joint the starting acceleration is ignored and the requested
final acceleration must be zero. `plan` plans a group of one with no
minimum duration or cycle period. It returns a description of the
whole motion, called a trajectory. Its `duration` is in seconds.
`sample` reads a state at a given time. `phases()` lists the pieces
in order, with their lengths and starting states.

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

The three lengths are 3, 2 and 3 s. The first sample is one second
up the ramp, at $(1/2,1,1)$. The second is one second into the
cruise. Add 3 m to the first triangle's $9/2$ m to get $(15/2,3,0)$.
At a switch the acceleration belongs to the piece beginning there.
That also explains why the first phase starts at acceleration 1
although the call supplied 0. Chapter 8 accounts
for small differences between hand calculations and returned numbers.
The limits concern the motion along one coordinate. A position stop,
obstacle or forbidden stretch of rail must be checked separately.

## Exercises

1. Move the fixture to 4 m. What are the peak velocity and duration?
2. Where does the slide reach 3 m/s just once? Check both trips by changing
   the target in `plan` and sampling halfway through.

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
