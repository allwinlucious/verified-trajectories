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
respecting the speed limit. Both modes keep the acceleration limit.

Without a jerk limit the largest possible change of velocity in time
$T$ is $AT$. The shortest time for the requested change is therefore
$T_0=|v_f-v_0|/A$. For a nonzero change, using every instant at full
acceleration in the required direction is the only way to attain it.
The area of that straight ramp is

$$
D_0=\frac{v_0+v_f}{2}T_0 .
$$

Position control asks for a particular $D$ too. When $D=D_0$, stop
the calculation here. When $D>D_0$, seek more area by going up to
a higher velocity $w$, then down to $v_f$. When $D<D_0$, seek less
area by going down first. This comparison uses signed distances.
Even a gate ahead of a moving slide can require a reversal.

## Keep the gate velocities, move the gates apart

Put the first gate at 0 and the second at 15 m. The slide must enter
at 1 m/s and leave at 2 m/s. Going up to 3 takes 2 s and covers
$(1+3)2/2=4$ m. Coming down takes 1 s and covers $5/2$ m.
The remaining $17/2$ m takes $17/6$ s at the limit. The sum is
$35/6$ s.

Why start by trying the ceiling? For a peak $w$ above both end velocities,
the two ramps alone cover

$$
D_{\rm ramps}=\frac{(v_0+w)(w-v_0)+(w+v_f)(w-v_f)}{2A}
=\frac{w^2-(v_0^2+v_f^2)/2}{A}.
$$

With no cruise the positive square root of $AD+(v_0^2+v_f^2)/2$
gives the peak for $D>D_0$. Here its square is $35/2>9$.
The ceiling cuts the peak off, leaving the cruise just calculated.
For the lower route reverse all three signs $D,v_0,v_f$, solve the
upper problem and turn the velocities back.

For a proposed duration $T\ge T_0$, repeat Chapter 1 with the two
new heights. No velocity can exceed
$\min(V,v_0+At,v_f+A(T-t))$. This graph itself connects the ends.
Until its top reaches the ceiling, its peak is
$(v_0+v_f+AT)/2$. For the two positive gate velocities its area grows
with $T$, first by the square formula and then at rate $V$. That rules
out every shorter trip to the distant gate. With two negative velocities
the square can initially shrink. Its area then falls below $D_0$.
To reach any $D>D_0$ the peak must first pass zero, which explains
the positive root even in this case. Chapter 5 asks what happens
if the requested area is exactly $D_0$.

## Read one statement

The general result says that the calculated time belongs to the set of
durations that work and is no larger than any member of that set. Here
is the statement from [`PositionState1D`](https://github.com/allwinlucious/verified-trajectories/blob/4b67c06d1d17b22f56e6e54e1a6280f6fcb2165c/lean/Trajectories/PositionState1D.lean).

```lean
theorem fastest_isLeast (hv : 0 < vMax) (ha : 0 < aMax) (hv0 : |v0| ≤ vMax) (hvf : |vf| ≤ vMax) :
    IsLeast {T | ∃ v, Moves D v0 vf vMax aMax T v} (tStar D v0 vf vMax aMax)
```

Read each parenthesis before the final colon as a named assumption.
`vMax` and `aMax` are $V$ and $A$. The braces collect all times for
which **there exists** (`∃`) a velocity function `v` satisfying `Moves`.
That definition includes the signed area and the change bound
$|v(t)-v(s)|\le A|t-s|$ even across switches. `IsLeast` gives both
claims about `tStar`. It would be insufficient to exhibit a good graph
without comparing it with the others.

## Try both kinds of control

```python
import motion

for mode in ("velocity", "position"):
    trip = motion.plan((0, 1, 0), (15, 2, 0), 3, 1, control=mode)
    print(mode, trip.duration, trip.sample(trip.duration))
```

Velocity control takes 1 s and ends at $3/2$ m. Position control uses both. A nonzero
target velocity carries the slide on past the gate after arrival.

To look for a turn, `trip.extrema()` gives the lowest and highest
positions and the first time at each. To look for a crossing, use
`trip.first_time_at(position)` or `trip.first_time_at_speed(speed)`.
The latter takes a signed velocity. A missing crossing gives `None`.

## Exercises

1. Set the second gate to $13/2$ m in this call. How much cruise remains?
2. Start at the origin at 1 m/s and ask to return to the origin at
   $-1$ m/s. Where does the slide turn? Check `trip.extrema()` on the
   position plan.

### Answers

1. The two ramps cover $4+5/2=13/2$ m. They take 3 s with zero cruise.
2. The direct change takes 2 s and has zero signed area. At 1 s the
   velocity vanishes at $1/2$ m. The second triangle cancels the first.

---

[From rest to rest](01-from-rest-to-rest.md) · [Contents](Home.md) · [One formula for two profiles](03-one-formula-for-two-profiles.md)
