# 2. A joint already moving

**How far does the slide travel while its velocity rises from 1 to 2 m/s?** At
full acceleration the change takes 1 s. The velocity graph starts one unit
above the axis. The area below it is a rectangle with a triangle on top,
$1+1/2=3/2$ m.

This change occurs on the 8 s trip of Chapter 1. At times 1 and 2 s the
positions are $1^2/2=1/2$ and $2^2/2=2$ m. Put a gate at each position. From
now on, a trip between the gates starts a fresh clock at the first gate.

## How much room does the change need?

A change of velocity covers some distance of its own. Whether that is too much
or too little decides the rest of the trip.

In **velocity control** the slide has to reach a velocity. It can finish at any
position, and the speed limit is ignored. In **position control** it must reach
both the position and the velocity while respecting the speed limit. Both modes
keep the acceleration limit.

Without a jerk limit the largest possible change of velocity in time $T$ is
$AT$. The shortest time for the requested change is therefore
$T_0=|v_f-v_0|/A$. Only full acceleration in the required direction at every
instant achieves it. During this direct change the velocity starts at $v_0$ and
changes by $v_f-v_0$. Its signed area is a rectangle $v_0 T_0$ plus a triangle
$(v_f-v_0)T_0/2$. This holds for braking too, since the triangle then subtracts
area. Combining terms gives

$$
D_0=\frac{v_0+v_f}{2}T_0 .
$$

Position control also asks for a particular $D$. If $D=D_0$, the direct change
is already the answer. If $D>D_0$, more area is needed, so the slide goes up to
a higher velocity $w$ and then down to $v_f$. If $D<D_0$, less area is needed,
so it first goes down to a trough $w$. The comparison uses signed distances.
Even a gate ahead of a moving slide can require a reversal.

For instance, give the slide 3 s between velocities 1 and 2. A peak at 3 gives
areas 4 and $5/2$ m. A trough at zero gives $1/2$ and 2 m. The two routes have
the same end velocities but differ by 4 m in displacement.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figures/routes-dark.svg">
  <img src="figures/routes-light.svg" width="760" alt="From 1 to 2 m/s in three seconds. The upper route rises to 3, the lower falls to 0. Their areas are 6.5 and 2.5 m.">
</picture>

## Keep the gate velocities, move the gates apart

When the distance exceeds $D_0$, the slide needs a peak, perhaps with a cruise.
Put the first gate at 0 and the second at 15 m. The slide must enter at 1 m/s
and leave at 2 m/s. Going up to 3 takes 2 s and covers $(1+3)2/2=4$ m. Coming
down takes 1 s and covers $5/2$ m. The remaining $17/2$ m takes $17/6$ s at the
speed limit. The sum is $35/6$ s.

Does the slide reach the speed limit? A peak $w$ at or above both end
velocities takes $(w-v_0)/A$ seconds to reach and $(w-v_f)/A$ seconds to leave.
Multiply each time by the average velocity during it. Each product is a
difference of squares, so the middle terms cancel

$$
D_{\rm ramps}=\frac{(v_0+w)(w-v_0)+(w+v_f)(w-v_f)}{2A}
=\frac{w^2-(v_0^2+v_f^2)/2}{A}.
$$

With no cruise, $D_{\rm ramps}=D$. For $D>D_0$ the peak is then the positive
square root of $AD+(v_0^2+v_f^2)/2$. Here its square is $35/2>9$. So two ramps
meeting at a point would need a speed above 3, and the slide must cruise at 3
instead. At $w=3$ the formula gives $9-5/2=13/2$ m. Dividing the missing
$15-13/2$ m by 3 recovers the cruise time. For a trough, reverse all three
signs $D,v_0,v_f$, solve the peak problem and turn the velocities back.

To see that no trip is shorter, repeat the argument of Chapter 1 with the two
new end velocities. For $T<T_0$ even full acceleration cannot join them. For a
proposed duration $T\ge T_0$, no velocity can exceed
$\min(V,v_0+At,v_f+A(T-t))$. This graph is itself a possible motion when
$|v_0|,|v_f|\le V$ and $AT\ge|v_f-v_0|$:

- It starts at $v_0$. At $t=0$ the other two entries are at least $v_0$,
  since $V\ge v_0$ and $v_f+AT\ge v_0$.
- It ends at $v_f$. At $t=T$ the other two entries are at least $v_f$ by the
  same test.
- It keeps the limits. Between the endpoints the minimum stays at or above
  $-V$. Away from its corners its slope is $A$, 0 or $-A$.

Its area is therefore the greatest displacement in time $T$. As long as the
peak is below the speed limit, the two sloping lines meet when
$v_0+At=v_f+A(T-t)$. Adding the two equal heights gives twice the peak,
$v_0+v_f+AT$. For the two positive gate velocities the area grows with $T$,
first by the square formula and then at rate $V$. So every shorter trip falls
short of the distant gate.

## Both ends moving backwards

With negative end velocities the equation for the peak has two roots, and only
one fits. Take $v_0=v_f=-1$, $A=1$, $V=3$ and $D=1$. The direct change takes no
time, so $D_0=0$. Until the peak reaches 3, the highest possible graph has
$w=-1+T/2$ and area $w^2-1$. At times 0, 2 and 4 s the peaks are $-1,0,1$ and
the areas are $0,-1,0$ m. At first, more time forces the slide further
backwards.

For 1 m the equation is $w^2=2$. The negative root lies below the starting
velocity and cannot be a peak. The positive root gives $T=2(1+\sqrt2)$ s. Until
then even the highest graph falls short. Chapter 5 treats a case where $D=D_0$.

The proof checks both that the calculated time works and that
every motion with the required area and end velocities takes at least
that long. At the distant gate this gives $35/6$ s, including the
claim that the slide can actually do it.

## Try both kinds of control

One request shows the difference between the modes. The first two arguments
give the current and target states, the next two give $V$ and $A$, and
`control` selects the mode.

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

Velocity control takes 1 s and ends at $3/2$ m. Position control takes about
$35/6$ s and ends at 15 m. Both finish at 2 m/s. A sample taken one second
after the end shows each position increased by 2 m, since the requested final
acceleration is zero.

`trip.extrema()` gives the lowest and highest positions and the first time at
each. `trip.first_time_at(position)` and `trip.first_time_at_speed(speed)` give
the first crossing. The latter takes a signed velocity. These queries stop at
the end of the motion, and a missing crossing gives `None`. A touch counts, as
does the requested final velocity at the end. To answer them the library first
tries floating-point arithmetic with proved error bounds. If the bounds leave
the answer uncertain, it uses exact comparisons.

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
instants $t,t'$ the change must satisfy $|v(t)-v(t')|\le A|t-t'|$,
even across a switch. `IsLeast` states both that the time is possible and
that nothing is shorter.

---

[From rest to rest](01-from-rest-to-rest.md) · [Contents](Home.md) · [One formula for two profiles](03-one-formula-for-two-profiles.md)
