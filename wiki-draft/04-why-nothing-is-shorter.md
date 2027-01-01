# 4. Why nothing is shorter

**Can any clever choice of jerk squeeze the 15 m trip into 8 s?**
A rise to 3 m/s and a fall back to rest take 4 s each and cover
only 12 m. That rules out one attempt. Perhaps a lower peak leaves
time to cruise. The proof has to cover this idea and even a velocity
graph with hundreds of turns.

## One inequality for every earlier arrival

Mark the seven lengths of the nine-second trip on a ruler.
For a rival lasting $9i$ seconds, where $0<i<1$, shrink **the marks**
by the factor $i$. They cut the rival's clock into lengths

$$
i,\quad 2i,\quad i,\quad i,\quad i,\quad 2i,\quad i.
$$

The rival can change jerk anywhere. The marks just tell where to
measure its area. Use the slide's units, so $A=J=1$ and $V=3$.

**First two strips.** Starting at rest with zero acceleration,
$v(t)\le t^2/2$ in the first strip. Its area is at most $i^3/6$.
In the next $2i$ seconds acceleration is at most 1, so the velocity
at the second mark is at most $B=i^2/2+2i$. The area of this
second strip is at most a rectangle plus a triangle,

$$
(2i)(i^2/2)+(2i)^2/2=i^3+2i^2.
$$

**Third strip.** The velocity at its far end is at most 3. Draw
a straight chord from $B$ to 3. How far above it can velocity rise?
At time $t$ measured from the start of this strip, add
$t(i-t)/2$ to the chord. The resulting curve has jerk $-1$.
Subtract it from the rival's velocity. The slope of the difference
cannot decrease, since the rival's acceleration can fall by at most
one unit per second. A graph with nondecreasing slope lies below
the line joining its ends. Both ends of the difference are at most
zero, so the whole difference is at most zero. Integrating gives

$$
\frac{i(B+3)}2+\int_0^i\frac{t(i-t)}2\,dt
=\frac{i(B+3)}2+\frac{i^3}{12}.
$$

**Last three strips and the centre.** Read velocity backwards from
rest. The same three estimates hold. The middle strip costs at most
$3i$ m. Add the seven areas,

$$
\begin{aligned}
D &\le 2\left(\frac{i^3}{6}+i^3+2i^2+
             \frac{i(B+3)}2+\frac{i^3}{12}\right)+3i\\
  &=6i+6i^2+3i^3\le 15i<15 .
\end{aligned}
$$

At full size every estimate is tight. At *every* smaller size the
slide falls short. There is no need to guess a rival's peak or
even how many times it turns. The proof checks this scaling of the
distance bound, with an extra term for nonzero end accelerations.

At $i=8/9$ the estimate is about 12.18 m. To get the exact answer
at eight seconds, let the rival itself tell where to cut.

## Put a ceiling over every competitor

Take any trip from rest to rest with zero acceleration at both ends.
Call its greatest velocity $M$. It is positive for a positive displacement.
At an interior maximum the acceleration is zero. A nonzero slope
of velocity would give a still larger velocity on one side. Reaching $M$
and leaving it therefore require at least $2\tau(M)$ in total.

Consider the first $\tau(M)$ seconds. Draw the fastest change to $M$
from Chapter 3. It bounds every competitor's velocity from above.
The delicate part is the last ramp, where the drawn acceleration is
already coming down. A competitor might still be accelerating harder.

Up to the start of that final ramp, the drawn acceleration is
$\min(Jt,A)$. It bounds the rival's acceleration because the rival
also starts at zero acceleration. Now pick $t$ **on the final ramp**.
Write $\ell=\tau(M)-t$ for the time left in the change. The ramp
lasts at most $A/J$, so $0\le\ell\le A/J$ and the drawn acceleration
is $J\ell$. Call the rival's acceleration there $\alpha$.

- If $\alpha\ge J\ell$, even full negative jerk needs $\alpha/J$
  seconds to cancel it. That time is available because the trip ends
  with zero acceleration. Velocity must still rise by at least
  $\alpha^2/(2J)\ge J\ell^2/2$. The drawn change has exactly
  $J\ell^2/2$ left to gain. Since the rival cannot pass $M$, it
  cannot be ahead now.
- If $\alpha<J\ell$, look backwards. At every earlier $t'$ its
  acceleration is at most $\alpha+J(t-t')<J(\tau(M)-t')$.
  Starting from zero also bounds it by $Jt'$. Together with $A$
  these give the drawn ceiling $\min(A,Jt',J(\tau(M)-t'))$.
  Integrating from rest gives the velocity comparison again.

Read the last change backwards for the other end. In the middle use
the ceiling $M$. Relative to a rectangle at $M$ the two missing
corners each cost $M\tau(M)/2$. Consequently

$$
T\ge 2\tau(M),\qquad D\le M(T-\tau(M)).
$$

For the proposed 8 s trip, if $M\le1$ even the rectangle gives at
most 8 m. For $1\le M\le3$ the bound becomes $M(7-M)$.
It increases up to 3 on this interval, giving at most 12 m.
At 9 s the bound is $M(8-M)$ on the same interval and reaches 15
only at 3. Below 1 m/s the rectangle alone gives at most 9 m.
Every shorter time reduces the bound for every positive
$M$. The nine-second construction attains it.

In general restrict $M$ by $M\le V$ and $2\tau(M)\le T$.
For a fixed $T$, increasing $M$ within these restrictions increases
the upper area. To see it, the slope of $M(T-\tau(M))$ is
$T-\tau(M)-M\tau'(M)$, where the prime means rate of change with
respect to $M$. Both branches give $M\tau'(M)\le\tau(M)$.
Indeed $M\tau'(M)$ is $\tau(M)/2$ on the square-root branch
and $M/A$ on the other. The slope is therefore at least
$T-2\tau(M)\ge0$. The largest allowed peak wins. This gives either a cruise at $V$
or two changes that just meet.

## What changes at moving ends?

First leave the final position open. Keep the end velocities and
accelerations fixed. With zero end accelerations the preceding argument
still bounds the rising and falling parts, now starting at $v_0$ and
ending at $v_f$. A peak at an endpoint needs a change of length zero on
that side. The two change times grow continuously with the peak above
both end velocities. In a rectangle of height $w$ the two missing
areas are $(w-v_0)t_1/2$ and $(w-v_f)t_2/2$. By the same inequality
$x\tau'(x)\le\tau(x)$, the first loss grows at a rate at most $t_1$
as $w$ rises, the second at most $t_2$. The rectangle grows at rate
$T\ge t_1+t_2$. So raising the peak cannot hurt.

Start at the direct change, increase the peak
until the time is used up, or cruise if the peak reaches $V$ first.
This gives the greatest displacement $U(T)$. Reflection gives the
least $L(T)$. At the direct change the two answers agree. For a
larger requested displacement the first crossing of $U(T)$ gives
the shortest time. Until then every motion falls short.

An acceleration already present needs care. The fastest way to remove
positive $a_0$ still adds the triangular area $a_0^2/(2J)$ to velocity.
For a negative acceleration the sign reverses. Call the resulting
velocity the **settled velocity**. At the target run the same check
backwards, reversing acceleration. These two values are

$$
v_0+\frac{a_0|a_0|}{2J},\qquad v_f-\frac{a_f|a_f|}{2J}.
$$

For example, the slide at 1 s on the smooth trip has $v=1/2,a=1$.
Removing that acceleration takes 1 s and leaves velocity 1.
Both the actual and settled velocities must fit for the ordinary
position problem treated here. A very short segment can end before
settling. This check is a condition of the general result.

## Why the best acceleration goes high first

With fixed end accelerations, draw the largest and smallest accelerations
permitted by the two ends and the rate bound. The upper one is
$\min(A,a_0+Jt,a_f+J(T-t))$. The lower one is
$\max(-A,a_0-Jt,a_f-J(T-t))$. The required area is $v_f-v_0$.
Check that it lies between their integrals and that
$|a_f-a_0|\le JT$.

Temporarily leave out the velocity limit. Spend the available area
early. Follow the upper graph, a line of slope $-J$, then the lower graph.
Sliding that line upwards and clipping it between the graphs changes
the area continuously from the smallest to the largest. Choose the
height that gives the required area.

For the 8 s rest trip the two graphs start and end at zero.
Slide the line down from $5-t$ to $4-t$. Between seconds 3 and
5 the latter falls from 1 to $-1$. Its clipped graph has equal
positive and negative areas, exactly the zero change required.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figures/line-dark.svg">
  <img src="figures/line-light.svg" width="760" alt="Upper and lower acceleration bounds enclose the clipped falling line. Moving its zero from five seconds to four balances the two areas.">
</picture>

Subtract this acceleration from any rival's. The difference starts
nonpositive. On the falling line the rival's acceleration cannot
fall faster than $J$, so the difference cannot decrease. On the
last part it is nonnegative. It can therefore change sign only
from minus to plus. Its integral starts at zero and ends at zero
because both motions gain the same velocity. It can only fall and
then rise, so it never becomes positive. This integral is the
rival's velocity minus the chosen velocity. Integrate once more
and the rival's displacement cannot be larger.

For a hand check, compare the 8 s motion that covers 12 m with one
that waits 1 s at each end and reaches only 2 m/s. Its two changes
take 3 s each and cover 3 m each. Subtract the first motion from the
delayed one. The two triangles in the middle panel cancel. The second
triangle can only repay the velocity lost during the first.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figures/comparison-dark.svg">
  <img src="figures/comparison-light.svg" width="760" alt="The delayed acceleration first falls below the upper motion and later exceeds it. Its velocity difference falls from zero to minus one and returns to zero.">
</picture>

Could the chosen velocity fall below $-V$? An interior minimum
requires acceleration to cross from negative to positive. That
happens only on a rising line. On the first rise the minimum would
be the forward settled velocity, on the last the backward settled
velocity. Both passed the endpoint check. A maximum above $V$ can occur only
where acceleration crosses zero on the falling line. For
example, give the slide 9 s without enforcing the speed ceiling.
Each half lasts $9/2$ s, so $\tau(M)=M+1$ gives $M=7/2$.
To enforce the ceiling, recalculate the two sides to
meet velocity $V$ at zero acceleration. Cruise for the time left, here $9-4-4=1$ s.
On the first side the rival's velocity difference ends at most zero,
since it cannot pass $V$. The same fall and rise argument still
works. Read the other side backwards. In between, use the speed limit.

For a rising first and last ramp, extending or cutting them to zero
acceleration gives the two steady ends of Chapter 3. The velocity
corrections are triangular areas. Integrating the little curved segments
also corrects the distance. For a ramp from zero acceleration to $a$,
ending at velocity $v$, that distance is
$(v-a^2e/2)ae+J(ae)^3/6=vae-a^3e^2/3$. Thus use

$$
\begin{aligned}
v'_0&=v_0-a_0^2e/2,&v'_f&=v_f-a_f^2e/2,\\
T'&=T+(a_0-a_f)e,\\
D'&=D+(v_0a_0-v_fa_f)e-(a_0^3-a_f^3)e^2/3 .
\end{aligned}
$$

These are signed corrections along lines of slope $+J$. At the
start add $a_0/J$ seconds, cutting time away if $a_0<0$. At the
finish subtract $a_f/J$ seconds, adding time if $a_f<0$. The
primed velocities belong to these lines. They differ in purpose
from the settled velocities used to check the limits.

Cut the first second off the slide's trip. Now $T=8$, $D=89/6$,
with start $(1/6,1/2,1)$ and finish $(15,0,0)$. The starting line reaches back to
$v'_0=1/2-1/2=0$, whereas settling *forward* gives 1. Adding
$1/2-1/3=1/6$ m restores $T'=9,D'=15$.

A computed ramp must still pass through its endpoint acceleration
in the right order. If the falling line stays on one side of zero,
there is no cruise point on it. Use the acceleration construction
directly. For instance, between $t=1/2$ and $t=1$ on the slide
acceleration rises from $1/2$ to 1. The entire half second is needed
for that rise. A shorter duration fails even before checking area.
Shorten the segment to the last quarter second of that ramp.
The end accelerations differ by exactly $1/4$, the full change
$J/4$ available. Each magnitude, $3/4$ and 1, is greater than
$1/4$, so neither end can reach zero within that time. Measure
acceleration relative to the mean $7/8$ instead. The offsets are
$-1/8$ and $1/8$, which keeps the small changes visible.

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
