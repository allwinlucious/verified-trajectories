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

Full acceleration for 3 s produces a triangle of area $3\cdot3/2=9/2$ m. Compared with going
at the limit, that triangle also measures the distance lost. Braking
loses another $9/2$ m. In 7 s at most $21-9=12$ m remain.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figures/area-dark.svg">
  <img src="figures/area-light.svg" width="760" alt="In eight seconds the slide covers two triangles of 9/2 m and a rectangle of 6 m. The two missing corners cost 9 m.">
</picture>

The dashed line is the velocity ceiling. In 8 s the available rectangle
has area 24 m. Removing the corners leaves exactly 15 m. The line around
the coloured area is itself a possible velocity. It uses accelerations
$+1,0,-1$ for 3, 2 and 3 s. A **phase** is one such piece with an unchanged
rule. The same three pieces both produce the answer and explain the lost
area.

## What if the corners meet?

At any instant the slide can have gained at most $At$ since the start.
It must still be able to lose its velocity in the remaining $T-t$.
These two restrictions and the ceiling hold for every proposed motion.
The highest possible graph is therefore

$$
v(t)=\min\{At,V,A(T-t)\}.
$$

It obeys the bounds itself. For $T<2V/A$ the two sloping lines meet
below the ceiling. The graph is a triangle of height $AT/2$, so its
area is $AT^2/4$. For longer trips the rectangle loses two corners,
each of area $V^2/(2A)$. At the changeover the area is $V^2/A$.
Solving each area equation gives the least duration, written $T_*$,
for a nonnegative displacement.

$$
T_*=\begin{cases}
2\sqrt{D/A} & D\le V^2/A,\\
D/V+V/A & D\ge V^2/A .
\end{cases}
$$

The areas grow with time. Every shorter graph has too little area.
Waiting at rest supplies any extra time. For a trip in the opposite
direction use $|D|$ and turn the velocity graph upside down.

## Ask for a motion

The Python call takes two states in the order (position, velocity,
acceleration). Omitting `j_max` permits acceleration jumps. For this
single joint the starting acceleration is ignored and the requested
final acceleration must be zero. `plan` returns a description of a
whole motion, called a trajectory. Its `duration` is in seconds.
`sample` reads a state at a given time. `phases()` lists the pieces
in order, with their lengths and starting states.

```python
import motion

trip = motion.plan((0, 0, 0), (15, 0, 0), v_max=3, a_max=1)
print(trip.duration, trip.sample(1), trip.sample(4))
print(trip.phases())
```

Look for 8 s, then positions $1/2$ and $15/2$ m. At a switch the
acceleration belongs to the piece beginning there. Chapter 8 accounts
for small differences between hand calculations and returned numbers.
The limits concern the motion along one coordinate. A position stop,
obstacle or forbidden stretch of rail must be checked separately.

A **theorem** is a statement with a proof. Lean is a language in which
a checker can verify each step. The result about possible times above is
called [`Position1D.exists_moves_iff`](https://github.com/allwinlucious/verified-trajectories/blob/4b67c06d1d17b22f56e6e54e1a6280f6fcb2165c/lean/Trajectories/Position1D.lean).
It concerns exact real numbers. A separate [contract on the code](https://github.com/allwinlucious/verified-trajectories/blob/4b67c06d1d17b22f56e6e54e1a6280f6fcb2165c/rattle/motion/src/plan.rt)
states what a successful call must deliver. An unsuccessful search need
not mean an impossible trip.

## Exercises

1. Move the fixture to 4 m. What are the peak velocity and duration?
2. Where does the slide reach 3 m/s just once? Check both trips by changing
   the target in `plan` and sampling halfway through.

### Answers

1. The triangle has duration $2\sqrt4=4$ s and height 2 m/s.
2. At $D=3^2/1=9$ m the triangle lasts 6 s. Its tip at 3 s is at
   $9/2$ m. A longer trip has a cruise.

---

[Contents](Home.md) · [A joint already moving](02-a-joint-already-moving.md)
