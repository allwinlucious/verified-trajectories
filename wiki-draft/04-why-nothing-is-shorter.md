# 4. Why nothing is shorter

**Can any clever choice of jerk squeeze the 15 m trip into 8 s?** A rise to 3
m/s and a fall back to rest take 4 s each and cover only 12 m. That rules out
one attempt. Perhaps a lower peak would leave time to cruise. The proof has to
cover this idea and every other velocity graph, even one with hundreds of
turns.

## One inequality for every earlier arrival

Seven areas show that every trip shorter than 9 s falls short of 15 m. The
calculation uses the slide's units, so $A=J=1$ and $V=3$. Call any other motion
from rest to rest with zero end accelerations and the same limits a **rival**.

Mark the seven lengths of the nine-second trip on a ruler. For a rival lasting
$9i$ seconds, where $0<i<1$, shrink **the marks** by the factor $i$. They cut
the rival's clock into strips of lengths

$$
i,\quad 2i,\quad i,\quad i,\quad i,\quad 2i,\quad i.
$$

The rival can change jerk anywhere. The marks only say where to measure its
area, strip by strip.

**First two strips.** The rival starts at rest with zero acceleration, so
$v(t)\le t^2/2$ in the first strip. Its area is at most $i^3/6$, and the
velocity at the first mark is at most $i^2/2$. In the next $2i$ seconds
acceleration is at most 1, so the velocity at the second mark is at most
$B=i^2/2+2i$. The area of this second strip is at most a rectangle plus a
triangle,

$$
(2i)(i^2/2)+(2i)^2/2=i^3+2i^2.
$$

**Third strip.** The velocity is at most $B$ at the near end of this strip and
at most 3 at its far end. Draw a straight chord from $B$ to 3. How far above
the chord can the velocity rise in between?

Measure time $t$ from the start of the strip and add $t(i-t)/2$ to the chord.
This gives a curve with jerk $-1$ that meets the chord at both ends. Subtract
the curve from the rival's velocity. The rival's acceleration can fall by at
most one unit per second, and the curve's falls by exactly that much. So the
slope of the difference cannot decrease. A graph with nondecreasing slope lies
below the line joining its ends. Both ends of the difference are at most zero,
so the whole difference is at most zero. The rival therefore stays on or below
the curve, and the area of the strip is at most

$$
\frac{i(B+3)}2+\int_0^i\frac{t(i-t)}2\,dt
=\frac{i(B+3)}2+\frac{i^3}{12}.
$$

**Last three strips and the centre.** The rival also ends at rest with zero
acceleration. Read its velocity backwards from there, and the same three
estimates hold for the last three strips. The middle strip has length $i$ and
velocity at most 3, so its area is at most $3i$ m. Adding the seven areas gives

$$
\begin{aligned}
D &\le 2\left(\frac{i^3}{6}+i^3+2i^2+
             \frac{i(B+3)}2+\frac{i^3}{12}\right)+3i\\
  &=6i+6i^2+3i^3\le 15i<15 .
\end{aligned}
$$

The last step holds because $i^2$ and $i^3$ are at most $i$. At full size,
$i=1$, every estimate is tight and the sum is 15 m. At *every* smaller size the
slide falls short. The argument never needs the rival's peak or the number of
its turns. The proof checks this scaling of the distance bound, with an extra
term for nonzero end accelerations.

At $i=8/9$ the estimate is about 12.18 m, slightly more than the 12 m of the
first attempt. To get the exact answer at eight seconds, the cuts must depend
on the rival.

## Put a ceiling over every rival

The rival's own greatest velocity gives a sharper bound, exact for 8 s and for
every other duration.

Call the greatest velocity of the rival $M$. It is positive for a positive
displacement. At the instant of greatest velocity the acceleration is zero,
because a nonzero slope would give a still larger velocity just before or just
after. So reaching $M$ is a change between zero accelerations, and so is
leaving it. Each takes at least $\tau(M)$, together at least $2\tau(M)$.

Consider the first $\tau(M)$ seconds. Draw the fastest change from rest to $M$
of Chapter 3. The claim is that no rival with greatest velocity $M$ is ever
above this drawn velocity. The delicate part is the last ramp, where the drawn
acceleration is already coming down. A rival might still be accelerating
harder.

**Before the final ramp** the drawn acceleration is $\min(Jt,A)$. The rival
also starts at zero acceleration, so neither its acceleration nor its velocity
can exceed the drawn one.

**On the final ramp.** Pick an instant $t$ on this ramp. Write $\ell=\tau(M)-t$
for the time left in the change. The ramp lasts at most $A/J$, so
$0\le\ell\le A/J$ and the drawn acceleration is $J\ell$. The drawn velocity
still has the area of a triangle, $J\ell^2/2$, left to gain. Call the rival's
acceleration at this instant $\alpha$. There are two cases.

- If $\alpha\ge J\ell$, compare what each still has to gain.
  The rival's acceleration must return to zero by $T$ and can fall by at most
  $J$ per second. So at least $\alpha/J$ seconds remain, and during that time
  its velocity rises by at least
  $\int_0^{\alpha/J}(\alpha-Js)\,ds=\alpha^2/(2J)\ge J\ell^2/2$.
  The drawn change has exactly $J\ell^2/2$ left before it reaches $M$. Since
  the rival cannot pass $M$, it cannot be ahead now.
- If $\alpha<J\ell$, look backwards. At every earlier $t'$ the rival's
  acceleration is at most $\alpha+J(t-t')<J(\tau(M)-t')$, because it can
  fall by at most $J$ per second. Starting from zero also bounds it by $Jt'$,
  and the limit bounds it by $A$. The smallest of the three,
  $\min(A,Jt',J(\tau(M)-t'))$, is the drawn acceleration.
  Integrating from rest shows again that the rival is not ahead.

The same argument, read backwards from the finish, bounds the last $\tau(M)$
seconds. In the middle the velocity is at most $M$. So the rival's graph lies
below a rectangle of height $M$ with two corners missing. The mean velocity of
a fastest change from rest is $M/2$, so each corner costs $M\tau(M)/2$.
Consequently

$$
T\ge 2\tau(M),\qquad D\le M(T-\tau(M)).
$$

For the slide $\tau(M)=M+1$ when $M\ge1$. In the proposed 8 s trip:

- For $M\le1$ even the whole rectangle gives at most 8 m.
- For $1\le M\le3$ the bound is $M(7-M)$. It increases up to 3 on this
  interval, giving at most 12 m.

In 9 s the rectangle alone gives at most 9 m below 1 m/s. For $1\le M\le3$ the
bound is $M(8-M)$, which reaches 15 only at 3. A shorter time reduces the bound
for every positive $M$. The nine-second construction attains it.

For other limits and durations, $M$ is restricted by $M\le V$ and
$2\tau(M)\le T$. For a fixed $T$, the bound $M(T-\tau(M))$ grows with $M$
within these restrictions. To see it, take its slope, $T-\tau(M)-M\tau'(M)$,
where the prime means rate of change with respect to $M$. The term $M\tau'(M)$
is $\tau(M)/2$ on the square-root branch of $\tau$ and $M/A$ on the other, so
$M\tau'(M)\le\tau(M)$ on both. The slope is therefore at least
$T-2\tau(M)\ge0$. The largest allowed peak gives the largest distance. Either
it is $V$ and the slide cruises there, or the two changes just meet.

## What changes at moving ends?

Trips between the gates have moving ends, so they need their own bound. First
leave the final position open and ask for the greatest displacement in time $T$
with fixed end velocities and accelerations.

Start with zero end accelerations. The preceding argument still bounds the
rising and falling parts, now starting at $v_0$ and ending at $v_f$. If the
peak is at an endpoint, the change on that side has length zero. Next, raising
the peak $w$ cannot reduce the area.

The area is a rectangle of height $w$ less two corners, $(w-v_0)t_1/2$ and
$(w-v_f)t_2/2$. As $w$ rises, the rectangle grows at rate $T$. Each corner has
the form $x\tau(x)/2$, so it grows at rate $(\tau(x)+x\tau'(x))/2$. By the
inequality $x\tau'(x)\le\tau(x)$ above, this is at most $t_1$ for the first
corner and $t_2$ for the second. Since $T\ge t_1+t_2$, the rectangle gains at
least as much as the corners lose.

The two change times grow continuously with a peak above both end velocities.
So start at the direct change and raise the peak until the time is used up, or
cruise if the peak reaches $V$ first. This gives the greatest displacement
$U(T)$. Reflection gives the least, $L(T)$. At the direct change time
$T=\tau(|v_f-v_0|)$ the two agree. For a larger requested displacement, the
shortest time is the first at which $U(T)$ reaches it. Until then every motion
falls short.

An acceleration already present at an end needs care, because it goes on
changing the velocity while it is removed. Even the fastest way to remove a
positive $a_0$ adds the triangular area $a_0^2/(2J)$ to the velocity. For a
negative acceleration the sign reverses. Call the resulting velocity the
**settled velocity**. At the target make the same check backwards in time,
which reverses the sign of the acceleration term. The two settled velocities
are

$$
v_0+\frac{a_0|a_0|}{2J},\qquad v_f-\frac{a_f|a_f|}{2J}.
$$

For example, the slide at 1 s on the smooth trip has $v=1/2,a=1$. Removing that
acceleration takes 1 s and leaves velocity 1. Both the actual and settled
velocities must fit the speed limit for the ordinary position problem treated
here. A very short segment can end before settling. This check is a condition
of the general result.

## Why the best acceleration goes high first

For any fixed end accelerations, zero or not, there is one motion that goes
furthest in time $T$. It gains velocity as early as possible, because velocity
gained early acts for longer.

First draw the largest and smallest accelerations permitted by the two ends and
the jerk limit. The upper graph is $\min(A,a_0+Jt,a_f+J(T-t))$. The lower graph
is $\max(-A,a_0-Jt,a_f-J(T-t))$. The area under the chosen acceleration must be
$v_f-v_0$. This is possible when it lies between the areas of the two graphs
and $|a_f-a_0|\le JT$.

Leave out the velocity limit for the moment. To gain velocity early, follow the
upper graph first, then a line of slope $-J$, then the lower graph. That is a
line of slope $-J$ clipped between the two graphs. Sliding the line upwards
changes the clipped area continuously from the smallest to the largest. Choose
the height that gives the required area.

For the 8 s rest trip the two graphs start and end at zero. Slide the line down
from $5-t$ to $4-t$. Between seconds 3 and 5 the line $4-t$ falls from 1 to
$-1$. Its clipped graph has equal positive and negative areas, so the velocity
change is zero, as required.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figures/line-dark.svg">
  <img src="figures/line-light.svg" width="760" alt="Upper and lower acceleration bounds enclose the clipped falling line. Moving its zero from five seconds to four balances the two areas.">
</picture>

No rival goes further. Subtract the chosen acceleration from the rival's and
follow the sign of the difference.

- While the chosen acceleration follows the upper graph, the difference is
  at most zero.
- On the falling line the rival cannot fall faster than $J$, so the
  difference cannot decrease.
- On the lower graph the difference is at least zero.

So the difference can change sign only once, from negative to positive. Its
integral is the rival's velocity minus the chosen velocity. This integral first
falls and then rises. It starts at zero, and it ends at zero because both
motions gain the same velocity. So it never becomes positive. Integrating once
more shows that the rival's displacement cannot be larger.

For a hand check, take the 8 s motion that covers 12 m as the chosen one. Let
the rival wait 1 s at each end and reach only 2 m/s. Its two changes take 3 s
each and cover 3 m each. Subtract the chosen motion from the delayed one. The
two triangles in the middle panel have equal and opposite areas. The second
triangle can only repay the velocity lost during the first.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figures/comparison-dark.svg">
  <img src="figures/comparison-light.svg" width="760" alt="The delayed acceleration first falls below the upper motion and later exceeds it. Its velocity difference falls from zero to minus one and returns to zero.">
</picture>

Now restore the velocity limit. Could the chosen velocity fall below $-V$? An
interior minimum of velocity requires acceleration to cross from negative to
positive. That happens only on a rising line. On the first rise the minimum is
the forward settled velocity, on the last rise the backward settled velocity.
Both passed the endpoint check.

Could it rise above $V$? A maximum can occur only where acceleration crosses
zero on the falling line. There it can be too large. For example, give the
slide 9 s without enforcing the speed limit. Each half lasts $9/2$ s, so
$\tau(M)=M+1$ gives $M=7/2$. To enforce the limit, recalculate the two sides so
that each meets velocity $V$ at zero acceleration. Cruise for the time left,
here $9-4-4=1$ s.

The comparison with a rival still works. On the first side the rival's velocity
difference ends at or below zero, since the rival cannot pass $V$. It again
falls and then rises, so it is never positive. Read the other side backwards.
During the cruise the speed limit itself bounds the rival.

Nonzero end accelerations can also be traded for zero ones, so that the
formulas of Chapter 3 apply. This works when the first and last ramps are
rising. Extend or cut each of them to the point where its acceleration is zero.
Time, velocity and distance then need a correction for that piece.

Take the line of slope $+J$ from zero acceleration to acceleration $a$ at
velocity $v$. Its signed time is $ae$, backwards if $a<0$. The velocity
correction is the triangular area $a^2e/2$. So the line starts at velocity
$v-a^2e/2$, and its signed displacement is
$(v-a^2e/2)ae+J(ae)^3/6=vae-a^3e^2/3$. Applied to both ends, this gives

$$
\begin{aligned}
v'_0&=v_0-a_0^2e/2,&v'_f&=v_f-a_f^2e/2,\\
T'&=T+(a_0-a_f)e,\\
D'&=D+(v_0a_0-v_fa_f)e-(a_0^3-a_f^3)e^2/3 .
\end{aligned}
$$

At the start add $a_0/J$ seconds, which cuts time away if $a_0<0$. At the
finish subtract $a_f/J$ seconds, which adds time if $a_f<0$. The primed
velocities belong to lines of slope $+J$. They serve a different purpose from
the settled velocities, which check the limits.

For example, cut the first second off the slide's trip. Now $T=8$ and $D=89/6$,
with start $(1/6,1/2,1)$ and finish $(15,0,0)$. The line at the start reaches
*back* to $v'_0=1/2-1/2=0$, whereas settling *forward* gives 1. Adding 1 s and
$1/2-1/3=1/6$ m restores $T'=9,D'=15$.

A computed ramp must still pass through its endpoint acceleration in the right
order. If the falling line stays on one side of zero, it has no point of zero
acceleration at which to cruise. Then use the acceleration construction
directly. For instance, between $t=1/2$ and $t=1$ on the slide's trip,
acceleration rises from $1/2$ to 1. The entire half second is needed for that
rise. A shorter duration fails even before the area is checked.

## Exercises

1. What is the greatest rest-to-rest displacement in 8 s under the
   slide limits? Plan that distance and inspect the cruise.
2. Start the smooth trip at $(1/6,1/2,1)$ instead. Check the duration
   and the state 3 s later with `motion.plan` and `sample`.

### Answers

1. The bound gives 12 m. The peak is 3 and the cruise has zero length.
   The two adjacent seconds of jerk $-1$ form one 2 s phase.
2. The remaining trip takes 8 s. Three seconds in, the state is $(6,3,0)$.
   In Python `1/6` is rounded, so compare to the precision of the call.

## Where this is in the code

[Scaled.held and met](https://github.com/allwinlucious/verified-trajectories/blob/aff5ff2d8e829f92ad79b3a84bd99a2897fc7ce6/rattle/fast/proofs/Scaled.antt) scale the cuts with and without
a strip at the speed limit. [Any ramps](https://github.com/allwinlucious/verified-trajectories/blob/aff5ff2d8e829f92ad79b3a84bd99a2897fc7ce6/docs/math.md) gives the area bound.
[PositionJerk1D.fastest_isLeast](https://github.com/allwinlucious/verified-trajectories/blob/aff5ff2d8e829f92ad79b3a84bd99a2897fc7ce6/lean/Trajectories/PositionJerk1D.lean) covers rest.
[Directional.Upper.greatest](https://github.com/allwinlucious/verified-trajectories/blob/aff5ff2d8e829f92ad79b3a84bd99a2897fc7ce6/lean/Trajectories/DirectionalContact.lean) and
[Directional.closed_isLeast](https://github.com/allwinlucious/verified-trajectories/blob/aff5ff2d8e829f92ad79b3a84bd99a2897fc7ce6/lean/Trajectories/DirectionalClosed.lean) cover moving ends.
[gaps.rt](https://github.com/allwinlucious/verified-trajectories/blob/aff5ff2d8e829f92ad79b3a84bd99a2897fc7ce6/rattle/fast/src/gaps.rt) uses `middle` for short intervals.

---

[One formula for two profiles](03-one-formula-for-two-profiles.md) · [Contents](Home.md) · [The missing seconds](05-the-missing-seconds.md)
