# 3. One formula for two profiles

**How much velocity can the slide gain in its first second if acceleration
has to start at zero?** Let acceleration rise at 1 m/s² each second.
The triangle under it has area $1/2$. The slide gains just $1/2$ m/s.
The same area argument has moved up one row on the graph.

## A change between two steady velocities

Jerk $j$ measures how quickly acceleration changes. Limiting its
magnitude to $J$ means $|a(t)-a(s)|\le J|t-s|$ for every pair of times.
Acceleration can now have corners, but it cannot jump. Write $e=1/J$.
A ramp from zero acceleration to $A$ lasts $Ae$. The return to zero
takes the same time. Their two triangles supply $A^2e$ of velocity
change.

For a change of magnitude $x$ larger than that, hold $A$ for
$(x-A^2e)/A$ between the ramps. For a smaller change let each ramp
last $q$ seconds. Its height is $Jq$ and the two areas sum to $Jq^2=x$.
The shortest time, called $\tau(x)$, follows by adding the lengths.

$$
\tau(x)=
\begin{cases}
x/A+Ae & x\ge A^2e,\\
2\sqrt{xe} & x<A^2e .
\end{cases}
$$

Why shortest? Apply the three lines of Chapter 1 to acceleration, with
height limit $A$ and slope limit $J$. Their largest area in a fixed
time is precisely the velocity change just computed. Negating the graph
gives a decrease. This is also the solution for velocity control with
zero acceleration at both ends.

## Join two changes

On either change the acceleration graph is symmetric in time. The
velocity gained in the first second equals that gained in the last
second, and the same holds for any equal lengths cut from opposite
ends. Velocities at paired times therefore sum to the two end velocities.
The **mean velocity is their average**, even on a curved ramp.

Change to an intermediate velocity $w$, cruise there for $c$ seconds
and change to $v_f$. Call the two change times $t_1=\tau(|w-v_0|)$
and $t_2=\tau(|w-v_f|)$. The complete account is

$$
T=t_1+c+t_2,\qquad
D=\frac{v_0+w}{2}t_1+wc+\frac{w+v_f}{2}t_2 .
$$

For a shortest trip with zero endpoint accelerations try the direct
change first. Compare $D$ with $(v_0+v_f)\tau(|v_f-v_0|)/2$.
Equality gives the direct motion. For a larger displacement seek a peak
above both velocities. Take the first peak that gives the required area
without a cruise. If the limit comes first, cruise there to fill the
shortfall. For a smaller displacement reflect the problem and seek a
trough. Chapter 4 explains why the search can be confined to these shapes.
<!-- check at release: compare peak selection, direct ties and the reflected case with the final single-joint formula. -->

For the slide, $J=1$, so $\tau(3)=3+1=4$ s. Each change covers
$3\cdot4/2=6$ m. Cruise for $(15-12)/3=1$ s. The acceleration
ramps each last 1 s and each acceleration hold lasts $3-1=2$ s.
Read the seven lengths from left to right as $1,2,1,1,1,2,1$ s.
Each phase now has constant jerk. In order the jerks are
$+1,0,-1,0,-1,0,+1$ m/s³. A change right at the threshold
$x=A^2e$ needs no hold, so some profiles have fewer pieces.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figures/phases-dark.svg">
  <img src="figures/phases-light.svg" width="760" alt="Velocity, acceleration and jerk share a clock. The acceleration trapezoids give a 9 second trip. The dashed velocity trapezoid ends at 8 seconds.">
</picture>

Read the first ramp once more, this time for position. Starting at
zero, acceleration is $t$ and velocity is the triangle area $t^2/2$.
The area under that curve is $t^3/6$, since its rate of change is
$t^2/2$ and it starts at zero. Thus at 1 s the slide is only $1/6$ m
along the rail. With starting velocity $v_s$ and jerk $J$ the same
calculation gives displacement $v_s t+Jt^3/6$.

Set **$e=0$** to permit acceleration jumps. The four ramps of
acceleration disappear, leaving the two constant accelerations and
the cruise. Recompute the cruise, since $\tau(3)$ has become 3 s.
The trip again lasts $3+2+3=8$ s. In the interface **omit** `j_max`
to do this. `j_max=0` would require unchanging acceleration.

## Do the algebra once

When both changes reach $A$ in magnitude and $w$ is a peak, insert
the first branch of $\tau$ into the distance equation with $c=0$.
The terms without $e$ give the square from Chapter 2. The two added
times contribute $Ae(v_0+2w+v_f)/2$. Thus

$$
AD=w^2+A^2ew-\frac{v_0^2+v_f^2}{2}+A^2e\frac{v_0+v_f}{2}.
$$

[`OneIdea.way_held` and `way_free`](https://github.com/allwinlucious/verified-trajectories/blob/4b67c06d1d17b22f56e6e54e1a6280f6fcb2165c/lean/Trajectories/OneIdea.lean)
check this identity and its specialization. They do not by themselves
show that the peak fits. Check the threshold for **each** change.
With different positive and negative acceleration capacities, use the
capacity of each change in its own $\tau$. The interface requires finite
positive limit magnitudes including $J$ for unequal directions.

The fifth argument to `plan` is `j_max`. Pass 1 for the smooth trip.

```python
import motion

for v0, vf in [(0, 0), (1, 2)]:
    trip = motion.plan((0, v0, 0), (15, vf, 0), 3, 1, 1)
    print(trip.duration, [(p.length, p.jerk) for p in trip.phases()])
```
<!-- check at release: compare the returned phases for the cruise and the zero-length acceleration hold. -->

## Exercises

1. With the gate velocities and the full 15 m, how long is each change?
2. From rest, ask for a velocity of $1/4$ m/s with zero acceleration.
   Does the acceleration reach 1? Use `control="velocity"` and sample halfway.

### Answers

1. The changes take $\tau(2)=3$ and $\tau(1)=2$ s. They cover 6 and
   5 m. The cruise takes $4/3$ s, giving $19/3$ s in all.
2. Each ramp lasts $\sqrt{1/4}=1/2$ s. Peak acceleration is $1/2$ m/s².
   The change takes 1 s with no hold.

---

[A joint already moving](02-a-joint-already-moving.md) · [Contents](Home.md) · [Why nothing is shorter](04-why-nothing-is-shorter.md)
