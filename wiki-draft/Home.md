# How soon can a joint arrive?

A slide carries a part from the loading station at 0 m to a fixture at 15 m.
It must come to rest at the fixture. The motor can change its velocity by
1 m/s each second, up to 3 m/s in either direction. Budget 5 s for the
trip and the slide would have to move at its speed limit the entire time.
How much time must the schedule allow for starting and stopping?

1. [From rest to rest](01-from-rest-to-rest.md) — How much distance fits under a triangle or a trapezoid of velocity?
2. [A joint already moving](02-a-joint-already-moving.md) — The distance and the velocities at both ends decide whether to aim for a peak or a trough.
3. [One formula for two profiles](03-one-formula-for-two-profiles.md) — Two changes of velocity and a cruise give seven phases with limited jerk and three without it.
4. [Why nothing is shorter](04-why-nothing-is-shorter.md) — At a fixed time, the furthest reachable position rules out every quicker competitor.
5. [The missing seconds](05-the-missing-seconds.md) — A small part of the slide's trip takes one second, yet taking two seconds is impossible.
6. [A common arrival](06-a-common-arrival.md) — Two slides can each arrive earlier than the first time they can arrive together.
7. [Back inside the limits](07-back-inside-the-limits.md) — When a limit drops, the first task is to get back into a state that can keep it.
8. [How close is close enough](08-how-close-is-close-enough.md) — A deliberate position allowance and the effects of rounding enter the answer in different ways.
9. [One control cycle at a time](09-one-control-cycle-at-a-time.md) — A controller follows an existing motion until something changes.
10. [Checking the promises](10-checking-the-promises.md) — A calculation, a theorem about real numbers, a contract on code and a test of a binary answer different questions.

## The trip to keep on paper

With abrupt changes of acceleration, the slide takes 3 s to reach its speed
limit, cruises for 2 s and brakes for 3 s. The three distances are
9/2, 6 and 9/2 m. The trip takes **8 s**.

Now allow the acceleration to change by at most 1 m/s² each second.
This limit on the rate of change is the jerk limit. The seven pieces last
1, 2, 1, 1, 1, 2 and 1 s. The two changes of velocity each cover 6 m,
and the cruise covers 3 m. The trip takes **9 s**.
<!-- check at release: compare the two rest profiles with the final single-joint planner. -->

A pair of gates on the first trip stands at 1/2 and 2 m. The slide passes
them at 1 and 2 m/s. Keep those readings for the chapters on moving
endpoints and common arrival. Later, the same slide enters too fast at
4 m/s, the fixture accepts a position error of 3 m for a demonstration,
and the controller reports every 1/2 s. Each change of the question is
explicit. All times here describe ideal motions. Chapter 8 explains the
precision of a returned answer.

## Symbols to look up as they appear

- $t$ is an instant measured from the start, $T$ a duration and $T_*$ the least possible duration. $s$ denotes another time.
- $p,v,a,j$ are position, signed velocity, acceleration and jerk. Subscripts $0$ and $f$ mark start and requested finish. $D=p_f-p_0$ is signed displacement.
- $V,A,J$ are positive limits on the magnitudes of velocity, acceleration and jerk. $e$ is the reciprocal of the jerk limit, zero when jerk is unrestricted.
- $w$ is the intermediate velocity, $c$ the cruise time and $\tau(x)$ the time to change velocity by magnitude $x$ between zero accelerations.
- $T_0,D_0$ describe the time and displacement of a direct change without a jerk limit. $t_1,t_2$ are the times of the changes on either side of the cruise.
- $M$ is the greatest velocity on a proposed trip. $\delta$ is the length of the averaging window.
- $\mathcal D_i$ is the set of possible durations for joint $i$. $n$ counts control periods.
- $L(T),U(T)$ are the smallest and largest displacements in time $T$. $m$ is the weight of the larger one in a mixture.
- $T_r$ is recovery time, $b$ the requested position tolerance, $k$ a velocity allowance and $r$ a position allowance for rounding. $S$ is the largest speed at a join or the target. $u$ is the unit roundoff. $h$ is the control period.

## Checking the arithmetic

From the repository root, run the [fraction calculations](numbers_exact.py) with
`docker compose run --rm -T py python wiki-draft/numbers_exact.py`.
They use rational numbers throughout. The short Python calls in the chapters
use the installed `motion` package. Each block starts afresh. Compare
positions and times with the precision described in Chapter 8. The last
chapter gives the commands for checking the sources at
[the edition used here](https://github.com/allwinlucious/verified-trajectories/tree/4b67c06d1d17b22f56e6e54e1a6280f6fcb2165c).
