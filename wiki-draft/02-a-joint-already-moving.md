# 2. A joint already moving

**How far does the slide travel while its velocity rises from 1 to 2 m/s?**
At full acceleration the change takes 1 s. The velocity graph starts
one unit above the axis. Count the rectangle and the triangle above it.
Their sum is $1+1/2=3/2$ m.

This actually happens on the first trip. At times 1 and 2 s the positions
are $1^2/2=1/2$ and $2^2/2=2$ m. Put a gate at each position. From now on,
a trip between the gates starts a fresh clock at the first gate.

## How much room does the change need?

In **velocity control** the slide has to reach a velocity. It can
finish at any position and the speed limit is ignored. In **position
control** it must reach both the position and the velocity while
respecting the speed limit. Both control modes keep the acceleration limit.

Without a jerk limit the largest possible change of velocity in time
$T$ is $AT$. The shortest time for the requested change is therefore
$T_0=|v_f-v_0|/A$. For a nonzero change, using every instant at full
acceleration in the required direction is the only way to attain it.
During the ramp the velocity starts at $v_0$ and changes by $v_f-v_0$.
Its signed area is a rectangle $v_0 T_0$ plus a triangle
$(v_f-v_0)T_0/2$. This works for braking too, since the triangle then
subtracts area. Combining terms gives

$$
D_0=\frac{v_0+v_f}{2}T_0 .
$$

Position control asks for a particular $D$ too. When $D=D_0$, stop
the calculation here. When $D>D_0$, seek more area by going up to
a higher velocity $w$, then down to $v_f$. When $D<D_0$, seek less
area by going down to a trough $w$ first. This comparison uses signed distances.
Even a gate ahead of a moving slide can require a reversal.

For instance, give the slide 3 s. A peak at 3 gives areas 4 and
$5/2$ m. A trough at zero gives $1/2$ and 2 m. The two routes have
the same end velocities but differ by 4 m in displacement.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figures/routes-dark.svg">
  <img src="figures/routes-light.svg" width="760" alt="From 1 to 2 m/s in three seconds. The upper route rises to 3, the lower falls to 0. Their areas are 6.5 and 2.5 m.">
</picture>

## Keep the gate velocities, move the gates apart

Put the first gate at 0 and the second at 15 m. The slide must enter
at 1 m/s and leave at 2 m/s. Going up to 3 takes 2 s and covers
$(1+3)2/2=4$ m. Coming down takes 1 s and covers $5/2$ m.
The remaining $17/2$ m takes $17/6$ s at the limit. The sum is
$35/6$ s.

Why start by trying the ceiling? A peak $w$ at or above both end
velocities takes $(w-v_0)/A$ seconds to reach and $(w-v_f)/A$ seconds
to leave. Multiply each time by the average of its end velocities.
The difference of squares in each product cancels the middle terms

$$
D_{\rm ramps}=\frac{(v_0+w)(w-v_0)+(w+v_f)(w-v_f)}{2A}
=\frac{w^2-(v_0^2+v_f^2)/2}{A}.
$$

With no cruise the positive square root of $AD+(v_0^2+v_f^2)/2$
gives the peak for $D>D_0$. Here its square is $35/2>9$.
So a pair of ramps meeting at a point would need a speed above 3.
At $w=3$ the formula gives $9-5/2=13/2$ m. Divide the missing
$15-13/2$ m by 3 to recover the cruise time.
For the lower route reverse all three signs $D,v_0,v_f$, solve the
upper problem and turn the velocities back.

For a proposed duration $T\ge T_0$, repeat Chapter 1 with the two
new heights. No velocity can exceed
$\min(V,v_0+At,v_f+A(T-t))$. When $|v_0|,|v_f|\le V$
and $AT\ge|v_f-v_0|$, it connects the ends. At $t=0$ the other
two entries are at least $v_0$, since $V\ge v_0$ and $v_f+AT\ge v_0$.
At $t=T$ they are at least $v_f$ by the same test. Between the endpoints
the minimum stays at or above $-V$. Away from its corners its slope
is $A$, 0 or $-A$. For $T<T_0$
even full acceleration cannot join the velocities.
Before the ceiling intervenes, the two sloping lines meet when
$v_0+At=v_f+A(T-t)$. Add the two equal heights to get twice
the peak, $v_0+v_f+AT$. For the two positive gate velocities its area grows
with $T$, first by the square formula and then at rate $V$. That rules
out every shorter trip to the distant gate.

## Both ends moving backwards

Take $v_0=v_f=-1$, $A=1$, $V=3$ and $D=1$. The direct change
takes no time, so $D_0=0$. Until the peak reaches 3, the highest
possible graph has $w=-1+T/2$ and area $w^2-1$. At times 0, 2 and
4 s the peaks are $-1,0,1$ and the areas are $0,-1,0$ m. At first,
giving the slide more time forces it further backwards.

For 1 m the equation is $w^2=2$. The negative root lies below the
starting velocity and cannot be a peak. The positive root gives
$T=2(1+\sqrt2)$ s. Until then even the highest graph falls short.
Chapter 5 asks what happens when $D=D_0$.

The proof checks both that the calculated time works and that
every motion with the required area and end velocities takes at least
that long. At the distant gate this gives $35/6$ s, including the
claim that the slide can actually do it.

## Try both kinds of control

The first two arguments give the current and target states. The next
two give $V$ and $A$. The `control` argument selects the mode.

```python
import motion

for mode in ("velocity", "position"):
    trip = motion.plan((0, 1, 0), (15, 2, 0), 3, 1, control=mode)
    print(mode, trip.duration, trip.sample(trip.duration))
```

```text
velocity 1.0 State(p=1.5, v=2.0, a=0.0)
position 5.833333333333332 State(p=15.0, v=2.0, a=0.0)
```

Velocity control takes 1 s and ends at $3/2$ m. Position control
takes about $35/6$ s and ends at 15 m. Both finish at 2 m/s.
Sample another second later and each position has increased by 2 m,
since the requested final acceleration is zero.

To look for a turn, `trip.extrema()` gives the lowest and highest
positions and the first time at each. To look for a crossing, use
`trip.first_time_at(position)` or `trip.first_time_at_speed(speed)`.
The latter takes a signed velocity. For extrema and crossings the library
first tries floating-point arithmetic with proved error bounds.
If the bounds leave the answer uncertain, it uses exact comparisons.
These queries stop at the end of the motion. A missing crossing gives `None`. A touch counts, as
does the requested final velocity at the end.

## Exercises

1. Set the second gate to $13/2$ m in this call. How much cruise remains?
2. Start at the origin at 1 m/s and ask to return to the origin at
   $-1$ m/s. Where does the slide turn? Check `trip.extrema()` on the
   position plan.

### Answers

1. The two ramps cover $4+5/2=13/2$ m. They take 3 s with zero cruise
   in exact arithmetic. A computed peak just below 3 can leave a
   tiny cruise. In the example run it lasted about $1.8\times10^{-14}$ s.
2. The direct change takes 2 s and has zero signed area. At 1 s the
   velocity vanishes at $1/2$ m. The second triangle cancels the first.

## Where this is in the code

[PositionState1D.fastest_isLeast](https://github.com/allwinlucious/verified-trajectories/blob/aff5ff2d8e829f92ad79b3a84bd99a2897fc7ce6/lean/Trajectories/PositionState1D.lean)
uses `Moves` for the area and velocity conditions. For any two
instants $t,t'$ the change must satisfy $|v(t)-v(t')|\le A|t-t'|$
even across a switch. `IsLeast` includes both existence and the lower bound.

---

[From rest to rest](01-from-rest-to-rest.md) · [Contents](Home.md) · [One formula for two profiles](03-one-formula-for-two-profiles.md)
