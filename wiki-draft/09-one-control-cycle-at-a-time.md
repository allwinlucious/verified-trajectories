# 9. One control cycle at a time

**What should the drive receive on the first half-second tick?**
Start the nine-second trip from rest. During the first ramp the jerk
is 1, so at time $t$ the state is $(t^3/6,t^2/2,t)$. With a control
period $h=1/2$ s, the first command is $(1/48,1/8,1/2)$.
The second is $(1/6,1/2,1)$. Compute both from the start of the ramp.
The second calculation needs no rounded copy of $1/48$.

## Keep the clock with the motion

A controller holds the plan, the last command and the time on that
plan. Give it the state just commanded as the next current state.
If the request and its timing stay the same, this lets the controller
recognize the expected input. It advances the clock and evaluates
the held plan. A changed target, relevant limit or unexpected state
can require a new plan. In position control changing `tolerance`
also changes the request. At the second tick the returned position is
the binary64 value just below $1/6$. Pass it back unchanged. The
third tick still comes from the original motion at $3/2$ s.

```python
import motion

ctl = motion.Controller(cycle=0.5)
state = (0, 0, 0)
while True:
    out = ctl.update(state, target=(15, 0, 0), v_max=3, a_max=1, j_max=1)
    print(out.time, out.state, out.jerk, out.new_calculation, out.finished)
    state = out.state
    if out.finished:
        break
```

This is a simulation. In a drive loop the command is `out.state`.
The first successful update already advances by one period.
At tick 8 the ideal time is 4 s and the state is $(6,3,0)$.
The next two commands lie at the middle and end of the cruise.
The ideal finish is tick 18. Use `finished` for the actual decision.
At a switch `jerk` describes the piece just beginning. A switch may
fall inside a cycle, so holding this one jerk until the next tick
need not reconstruct the motion.

For an unchanged period the internal time at tick $n$ is the exact
product $nh$. After `set_cycle` it is the exact sum of periods on
the motion. The displayed time is rounded to nearest. Each state
component is rounded towards zero. The jerk bound concerns the
underlying acceleration. Subtracting two rounded readings and
dividing by a small period can give a different rate.

## What does finished mean?

Ordinarily the controller compares the exact clock with the end of
the motion. A target at rest with zero position tolerance stays at
its requested position. If the target is moving, after an extra
$s$ seconds the velocity is $v_f+a_fs$ and the position advances
by $v_fs+a_fs^2/2$ from the finish selected in Chapter 8. A nonzero
$a_f$ can eventually drive the joint past its speed limit. Send the
next request in time. A recovery ending exactly on a tick with no
main motion has a [boundary exception](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/spec/motion.md#promise-finished-means-arrived).
On that tick the rounding step between parts can still show up.
The usual end-state guarantee holds from the next tick.

Pass `whole_cycles=True` when the end must coincide with a tick.
The stored duration can round upwards, so the exact product on
that tick can lie just below the stored duration. In this mode a
time strictly above its preceding representable neighbour counts
as reaching the end. Changing the period later can move the finish
between ticks. A minimum duration counts from the update that plans.
Keep it unchanged while following. Changing the requested minimum
or the whole-cycle flag replans every joint. Changing the period
with `set_cycle` alone keeps the motion.

For instance, add `min_duration=9.25, whole_cycles=True` to the
update above. A timed moving joint is planned as a group of one.
Tick 18 is too early and tick 19 gives 9.5 s. The slide can take
that long because both ends are at rest. With the moving gates,
asking for at least 2 s instead gives 5 s, the first time across
the gap. If recovery alone brings a joint to rest at its target,
it can finish even before the minimum.

For several joints use `JointController` and return each command to
the corresponding joint. With half-second ticks and whole cycles,
the synchronized gate pair of Chapter 6 finishes together on tick 10.
Changing either request replans the group. An unchanged independent
joint keeps its motion and clock if timing and list length stay fixed.

The controller applies timing to every moving joint, treating each
independent one as a separate group of one. Standing and switched-off
joints ignore it. In a direct call to `plan_joints`, only the group
uses the timing. The controller's [`plan_joints_each`](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/rattle/outside_joints/src/timing.rt)
makes this distinction. The theorem [`ends-in-its-cycle`](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/rattle/joint_loop/proofs/Ends.antt)
covers one moving joint over the loop with a fixed period and the
command passed back. For every motion of a synchronized group the
corresponding claim over the entire loop is tested.

## Why keeping the remainder matters

A fresh `plan` from a rounded state near the gates can lose the
one-second route of Chapter 5. Repeating this in every cycle has
no arrival guarantee. For one joint without a controller, `replan`
takes a held trajectory, the count already commanded, a fixed nominal
period and the request. Pass the exact sample returned at the
floating-point product `count * cycle`. With the same request it
keeps the remainder unless a new plan is strictly shorter. Reset the
count only on replacement. In Python `new is followed` tells you
that `motion.replan` returned the held object. For example, after
two half-second commands the original plan has 8 s left. If a
replacement is accepted, the next sample is half a second into that
replacement. Otherwise sample the original at $3/2$ s.

The time left is then a quantity that decreases. One cycle consumes
a period and replacement cannot add time back. The
[`arrives` theorem](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/rattle/outside/proofs/Arrives.antt) counts
recovery too. Its loop assumes successful samples, the same request,
the proper count, the last command passed back and a fixed period.
Within the count bound of $2^{53}$ cycles it gives arrival by the
original schedule allowing one cycle for rounding. A changing measured
state breaks the argument. For a controller following unchanged inputs,
[`one-calculation` and `from-the-plan`](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/rattle/joint_loop/proofs/Passed.antt)
are the results to read.

## Stop from the last command

At tick 8 try stopping instead of cruising. Velocity control to rest
requires $\tau(3)=4$ s. The mean velocity is $3/2$, so the slide
covers 6 more metres and stops at 12 m. This position is a consequence
of braking. No stopping position was requested.

```python
import motion

brake = motion.stop((6, 3, 0), 3, 1, 1)
print(brake.duration, brake.sample(5))
```

For finite positive symmetric limits and an admissible state including
its settled velocity, first removing acceleration and then braking
gives a time bound. Removing the acceleration takes at most $A/J$.
Call the magnitude of the resulting velocity $x$. It is at most $V$.
The time to remove it is at most $x/A+A/J$, even for a triangular
change, since $(\sqrt{x/A}-\sqrt{A/J})^2\ge0$ gives
$2\sqrt{x/J}\le x/A+A/J$. The total is at most $A/J+(V/A+A/J)$.
The direct shortest stop can improve on that construction.
Rounding its phase times down leaves small endpoint errors but
does not spend extra time. The in-limit stop has exact speed and
acceleration bounds. A stop from outside uses velocity control and
can exceed the speed limit.

On the controller call `ctl.stop(3, 1, 1)` between updates. If accepted,
subsequent updates follow the stop regardless of their ordinary inputs
until `ctl.release()`. A refused stop does **nothing**. Handle the error.
With several joints a stop brakes each separately, including inactive
joints, with no common finish or line constraint. These commands do
not check that a motor obeys them or provide certified protection.

## Exercises

1. After two updates change the period to $1/4$ s. What time will the
   next command represent? Check `out.new_calculation`.
2. With the original period, request a stop immediately after tick 8.
   Which ideal tick completes it? Compare with the general bound.

### Answers

1. The clock reads $2(1/2)+1/4=5/4$ s. `ctl.set_cycle(0.25)` alone
   leaves `new_calculation` false on the next unchanged request.
2. Eight more ticks give tick 16. The stop has its own clock,
   so `out.time` reads 4 s at that tick. The general bound is $3+2=5$ s,
   one second longer than this stop.

---

[How close is close enough](08-how-close-is-close-enough.md) · [Contents](Home.md) · [Checking the promises](10-checking-the-promises.md)
