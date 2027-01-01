# 3. One formula for two profiles

**How much velocity can the slide gain in its first second if acceleration
has to start at zero?** Let acceleration rise at 1 m/s² each second.
The triangle under it has area $1/2$. The slide gains just $1/2$ m/s.
By contrast, the first second in Chapter 1 bought a full 1 m/s.
The calculation uses two areas. The area under acceleration gives a change
in velocity. The area under that velocity gives displacement.

## A change between two steady velocities

Jerk $j$ measures how quickly acceleration changes. Limiting its
magnitude to $J$ means $|a(t)-a(t')|\le J|t-t'|$ for any instants $t,t'$.
The units of $J$ are m/s³.
Acceleration can now have corners, but it cannot jump. Write $e=1/J$.
A ramp from zero acceleration to $A$ lasts $Ae$. The return to zero
takes the same time. Their two triangles supply $A^2e$ of velocity
change.

For a change of magnitude $x$ larger than that, hold $A$ for
$(x-A^2e)/A$ between the ramps. For a smaller change let each ramp
last $q$ seconds. Its height is $Jq$ and the two areas sum to $Jq^2=x$.
So $q=\sqrt{xe}$. Above the threshold, the two ramps and the hold
take $2Ae+(x-A^2e)/A=x/A+Ae$. Both calculations give $2Ae$ at
the threshold. Write the shortest time as $\tau(x)$.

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

Take the **fastest** change from $v_0$ to $w$ with zero acceleration
at both ends. Let it last $t_1$. Its acceleration triangle or
trapezoid is symmetric about the midpoint. For any $t$ between
0 and $t_1$ the first and last $t$ seconds have equal areas, so

$$
v(t)-v_0=w-v(t_1-t).
$$

On the slide's rise from 0 to 3, the first and last seconds each
add $1/2$ m/s. One second in, the velocity is $1/2$. One second
before the end it is $5/2$. Pair every instant in the first half
with its mirror in the second. Each pair sums to $v_0+w$, so the
**mean velocity is $(v_0+w)/2$** for this change.

A slower change need not have this symmetry. With no jerk limit,
accelerate from 0 to 3 at 1 m/s² for 3 s, then coast for 7 s.
The mean over those ten seconds is $(9/2+21)/10=2.55$ m/s.
The two end readings alone would suggest 1.5 m/s.

Use a fastest change to an intermediate velocity $w$, cruise there for $c$ seconds
and use another fastest change to $v_f$. Call the two change times $t_1=\tau(|w-v_0|)$
and $t_2=\tau(|w-v_f|)$. The complete account is

$$
T=t_1+c+t_2,\qquad
D=\frac{v_0+w}{2}t_1+wc+\frac{w+v_f}{2}t_2 .
$$

For an exact target, zero endpoint accelerations and equal limits in
both directions, try the direct
change first. Compare $D$ with $(v_0+v_f)\tau(|v_f-v_0|)/2$.
Equality gives the direct motion. For a larger displacement seek a peak
above both velocities. Take the first peak that gives the required area
without a cruise. The first matters because raising the peak lengthens
both changes, and extra time at negative velocities can initially
*reduce* the area. If the speed limit comes first, set $w=V$ and
divide the remaining displacement by $V$ to find $c$. For a smaller displacement reflect the problem and seek a
trough. Chapter 4 explains why the search can be confined to these shapes.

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
along the rail. With starting velocity $v_s$, zero initial acceleration and jerk $J$ the same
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

The proof checks this expansion and its reduction to straight ramps
when $e=0$. For the smooth trip from rest, a peak without a cruise
would require $15=w^2+w$. Even $w=3$ gives only 12. The remaining
3 m explain why the slide needs the cruise. Check the threshold for **each** change before
using this equation.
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

```text
9.0 [(1.0, 1.0), (2.0, 0.0), (1.0, -1.0), (1.0, 0.0), (1.0, -1.0), (2.0, 0.0), (1.0, 1.0)]
6.333333333333333 [(1.0, 1.0), (1.0, 0.0), (1.0, -1.0), (1.3333333333333333, 0.0), (1.0, -1.0), (1.0, 1.0)]
```

The first call lists all seven phases. In the second, the last
change loses just 1 m/s. Its two unit ramps supply the whole loss,
so the negative acceleration hold has length zero. `phases()` skips
it. The six lengths are $1,1,1,4/3,1,1$ s. The fourth piece is the
cruise. The second also has zero jerk, but holds acceleration at 1.

## Exercises

1. With the gate velocities and the full 15 m, how long is each change?
2. From rest, ask for a velocity of $1/4$ m/s with zero acceleration.
   Does the acceleration reach 1? Use `control="velocity"` and sample halfway.

### Answers

1. The changes take $\tau(2)=3$ and $\tau(1)=2$ s. They cover 6 and
   5 m. The cruise takes $4/3$ s, giving $19/3$ s in all.
2. Each ramp lasts $\sqrt{1/4}=1/2$ s. Peak acceleration is $1/2$ m/s².
   The change takes 1 s with no hold.

## Where this is in the code

[OneIdea.way_held and way_free](https://github.com/allwinlucious/verified-trajectories/blob/aff5ff2d8e829f92ad79b3a84bd99a2897fc7ce6/lean/Trajectories/OneIdea.lean)
give the distance identities. With equal limits and a jerk bound,
[one.rt](https://github.com/allwinlucious/verified-trajectories/blob/aff5ff2d8e829f92ad79b3a84bd99a2897fc7ce6/rattle/fast/src/one.rt) tries the rest formula for the first call.
For moving ends it can check a quick candidate before using the
search of Chapter 6.

---

[A joint already moving](02-a-joint-already-moving.md) · [Contents](Home.md) · [Why nothing is shorter](04-why-nothing-is-shorter.md)
