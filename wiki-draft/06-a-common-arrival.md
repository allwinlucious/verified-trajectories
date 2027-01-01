# 6. A common arrival

**If one slide needs 1 s and another needs 2 s, can both arrive in
2 s?** Let the first travel between the gates. Let a second, identical
slide travel 1 m from rest to rest. Neither has a jerk limit yet.
The second slide's triangle has height 1 and base 2. The first cannot
take 2 s. The earliest common time is **5 s**. For example, give the
second a triangle with base 5 and height $2/5$. Its area is 1 and
the acceleration magnitude is $4/25$.

## Intersect the clocks

Write $\mathcal D_i$ for the possible durations of joint $i$.
The intersection $\bigcap_i\mathcal D_i$ contains the times in
every set at once. In the example the sets are
$\{1\}\cup[5,\infty)$ and $[2,\infty)$. If all the targets are at rest,
each joint can wait after arriving. Then taking the largest individual
minimum works. With moving ends that maximum is still a lower bound.

Try the lower bound. If a joint excludes the whole stretch from there
up to a later time, move to that time and ask **all** the joints
again. No earlier common answer has been lost. The step requires evidence
for the *whole stretch*. A single failed trial proves nothing
about the times on either side.

The default mode `"time"` requests shared arrival. `span` reports
the first and last finishes. A joint already standing at its target
can be left out of the group and finish at time zero.

```python
import motion

gate = motion.Joint((0.5, 1, 0), (2, 2, 0), 3, 1)
short = motion.Joint((0, 0, 0), (1, 0, 0), 3, 1)
pair = motion.plan_joints([gate, short])
print(motion.span(pair), [p.duration for p in pair])
```

## Produce a motion at the chosen time

Return to the 15 m trip with $J=1$. Give the second slide half the
distance. At $T=9$ s the greatest and least possible displacements
between rest states are 15 and $-15$ m. At every instant take three
quarters of the upper velocity and one quarter of the lower one.
The result is half the upper velocity, so its area is $15/2$ m.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figures/mix-dark.svg">
  <img src="figures/mix-light.svg" width="760" alt="Two opposite velocity profiles enclose a third. Three quarters of the top and one quarter of the bottom give half the positive velocity everywhere.">
</picture>

In general first check that the end velocities and accelerations can
be joined in time $T$. Fix the starting position. Let the two extreme
motions cover $L(T)$ and $U(T)$ as in Chapter 4. A fraction $m$ of
the upper motion mixed with $1-m$ of the lower one covers
$L(T)+m(U(T)-L(T))$. Solve for the desired fraction when $U(T)>L(T)$.

$$
L(T)\le D\le U(T),\qquad m=\frac{D-L(T)}{U(T)-L(T)} .
$$

When the extremes agree, only that displacement works and either
motion suffices. Otherwise the inequalities give $0\le m\le1$.
Integration carries the same mixture from acceleration to velocity
and position. Equal endpoint velocities and accelerations stay equal.
Every weighted mean stays between its inputs, including the change
of acceleration over any interval. All the bounds survive. Thus the
inequalities are sufficient as well as necessary.

With a jerk limit build each extreme from the changes, holds and
endpoint corrections of Chapters 3 and 4. Each has at most six
internal switches. Their combined switch times cut the mixture into
at most thirteen pieces. Its jerk can lie strictly between the two
limiting values. The figure is one valid choice. Shared arrival alone
does not prescribe the shape taken by a faster joint.

## How the program uses the two motions

The planner calls the numbers describing one extreme a **row**.
They give the two acceleration peaks, the holds there and the cruise.
In [`gaps.rt`](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/rattle/fast/src/gaps.rt),
`mix` builds the two rows for a fixed time with the same end speeds
used to check the landing. For the half-distance slide the excesses
on the two sides are $15-7.5=7.5$ and $7.5-(-15)=22.5$ m.
The second divided by their sum gives $m=3/4$. Near an extreme the
code can select one row outright, avoiding division by a vanishing
separation. Simultaneous switches make just one cut in the ideal
mixture. The library's more general group representation allows up
to 18 phases and neighbouring phases can have the same jerk.

For a small move beside a long one the planner can first lower the
peak acceleration caps, double the reduced cap once if needed, then
try the full limits. Falling short of the exact target still leaves
a question for the common search. Could an allowed miss suffice?
The program checks the time, the join speeds, the landing and the
limits, including those for each direction.

For one jerk-limited joint, the first **opening** is the first time
the search thinks a motion could count. There the target is usually
at one edge of the interval. After any shortcuts in Chapter 3,
[`one.rt`](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/rattle/fast/src/one.rt)
for equal limits calls `first`, and
[`sided.rt`](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/rattle/fast/src/sided.rt)
for unequal limits calls `first_sided`. Both go to `opening` in
`gaps.rt`. Near a boundary the search lets the end speed move
within an allowance. It forms the same two furthest rows and
shares that a group can use there. The joint tries the row with
the larger share first, then the other if needed. Returning a
single row keeps the jerk at zero or a limit. A group can need an
interior mixture because another joint sets the clock.

On a short ramp with nearly equal nonzero accelerations, subtracting
the two rounded values can lose much of the ramp time. The function
`extreme` can put the time left over into a short hold at a peak.
The landing and time checks apply to that adjusted row.

## How many openings must be considered?

A duration can fail either of two tests. The ends may be
impossible to join regardless of displacement. Even when they join,
the upper motion may fall short, or the reflected one may fall short
in its direction.

To see the first failure, take $v_0=v_f=0$, $a_0=a_f=1$ with
$A=J=1$. In duration $T$ the acceleration is at least
$\max(1-t,1-T+t)$. Its area $T-T^2/4$ is positive for $0<T<4$.
No choice of target position cancels that change in velocity.

For the second failure, follow the greatest displacement as duration
increases. Before a cruise its slope can only decrease in the first part
and can only increase in the second. Either part may be absent.
A horizontal target can therefore leave two stretches below it, one
before a local high point and one around a later low point. The cruise
adds a rising straight line. The proof uses tangent bounds on each
part, so it need not assume a smooth join at the speed limit.

[`Openings.two_pieces` and `blocked_four`](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/lean/Trajectories/Openings.lean)
give at most two excluded intervals per direction, **in addition**
to the test of whether the ends join. The speed range must straddle
zero, both acceleration capacities must be positive, and the endpoints
must fit including the settled velocities, with the target read
backwards. The file sets the jerk limit to one by dividing positions,
velocities and accelerations and their bounds by $J$. Times stay in
seconds. This theorem concerns exact endpoint states. It does not
count attempts by the numerical search.

Why should the search end? Under these assumptions each joint can
brake to rest, make up the remaining distance between rest states,
then follow a reversed braking motion into the target. It can wait
at rest. For finitely many joints, all sufficiently late times
therefore work. Each duration set is closed, meaning that if allowed
times approach a limit, that limit also works. This follows from
the endpoint and displacement tests with their boundaries included.

Thus the first common time exists. At least one joint has a boundary
there. Otherwise each joint would allow a whole interval around
that time. Even the shortest of these intervals, taken with equal
room on each side, would contain an earlier common time. Chapter 4 supplies
a finite list of candidate boundary times for each joint. Pool the
lists and keep the first candidate that passes every test. This is
the search in [`DirectionalSync.tSync_isLeast_search`](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/lean/Trajectories/DirectionalSync.lean#L167).

The executable need not collect polynomial roots.
In [`search.rt`](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/rattle/fast/src/search.rt),
`led` can try the time of a likely slowest joint. If the others fit
and that joint rules out earlier times, the search is over.
Otherwise `meet` can ask a blocked joint for a reason and a guess
at its next opening. For the gates at 2 s the reason is that even
the lower motion goes too far. In exact arithmetic the next opening is 5 s. The factored
inequality of Chapter 5 justifies the whole step. In the program
`shut` checks intervals, allowing for rounding and the misses that
count. For whole cycles only earlier permitted ticks matter. An
unconfirmed guess alone cannot rule out a quicker answer.

Without a jerk limit, `parabola_group.rt` uses the quadratic bounds
of Chapter 5. It can skip a verified blocked interval directly.
For a group like the gate pair, the library can call
`parabola_plan::plan_all`. With jerk bounds `group_all.rt` offers `plan_paced`
and `plan_waiting`. A mixed group can use `mixed::plan_many`.
Joints of both kinds can answer the same questions in `meet`.

## Which clock and which path?

A minimum duration starts the search later. A period $h$ restricts
it to whole multiples of $h$. For the two gates and the short slide,
$h=3/4$ s gives six periods at $9/2$ s, still blocked, and seven at
$21/4$ s, allowed. Use `pair.cycles` when passing `cycle=0.75`.
The shared duration is rounded upwards from the exact product.

`plan_axes` takes lists of starting positions, target positions
and limits $V,A,J$ for rest-to-rest moves. Its stretched phases
can round separately, allowing a share $2^{-40}$ of the duration.
The same exception applies to such a group in `plan_joints` without
a wait or timing request. With a timing request the group has one
stored duration. In `plan_joints` an `"independent"` joint has its
own finish. A joint marked `"off"` continues at its current
acceleration with no limit check.

Setting `line=True` in `plan_axes` imposes another condition. Each displacement must be a fixed
multiple of one reference displacement throughout. Velocities and
accelerations must have matching ratios. Divide each limit by the
magnitude of its ratio, swap directions for a negative ratio, and
take the tightest bounds on the reference. A zero ratio means rest.
For the 15 and 7.5 m trips the second ratio is $1/2$. Its 3 m/s
limit allows the reference 6 m/s, so the first slide's own 3 m/s
wins. The speed and acceleration limits in each direction are
scaled separately and the quotients rounded down. In `plan_joints`
the tightest scaled position tolerance also wins. A zero tolerance
on the line leaves the reference none.

With moving ends, a pair may have incompatible ratios. Python raises
`NoLine` if the line cannot be formed or no motion fits its limits.
Even without a jerk bound, supply the actual initial acceleration
for a line. It can determine the ratio when other readings cannot.

## Exercises

1. Set `min_duration=5.5` and `cycle=0.75` on the gate pair. How many
   periods are needed?
2. Use `motion.plan_axes([0,0], [15,7.5], [3,3], [1,1], [1,1], line=True)`.
   Where are the slides at $9/2$ s?

### Answers

1. Seven periods give $21/4<11/2$. Eight give 6 s, which both can take.
2. The first is halfway at $15/2$ m. The second follows at half scale,
   giving $15/4$ m. Check each `sample(4.5)`.

---

[The missing seconds](05-the-missing-seconds.md) · [Contents](Home.md) · [Back inside the limits](07-back-inside-the-limits.md)
