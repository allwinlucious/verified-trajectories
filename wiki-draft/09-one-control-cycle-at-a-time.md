# 9. One control cycle at a time

**What should the drive receive on the first half-second tick?** Start the
nine-second trip from rest. During the first ramp the jerk is 1, so at time $t$
the state is $(t^3/6,t^2/2,t)$. With a control period $h=1/2$ s, the first
command is $(1/48,1/8,1/2)$. The second is $(1/6,1/2,1)$. Both follow from the
start of the ramp, so the second calculation needs no rounded copy of $1/48$.

## Keep the clock with the motion

A controller must decide in every cycle whether to follow the plan it has or to
make a new one. It holds the plan, the last command and the time on that plan.
Give it the state just commanded as the next current state. If the request and
its timing stay the same, the controller then recognizes the expected input,
advances the clock and evaluates the held plan. Here “same” means equal
binary64 numbers for the fields compared. There is no tolerance for a nearby
measurement. Passing the returned state back directly preserves those numbers.

A changed target, a changed relevant limit or an unexpected state can require a
new plan. In position control changing `tolerance` also changes the request. In
the program below, the position returned at the second tick is the binary64
value just below $1/6$. It is passed back unchanged, and the third tick still
comes from the original motion at $3/2$ s.

```python
import motion

ctl = motion.Controller(cycle=0.5)
state = (0, 0, 0)
while True:
    out = ctl.update(state, target=(15, 0, 0), v_max=3, a_max=1, j_max=1)
    if out.time in (0.5, 1, 4, 4.5, 5) or out.finished:
        print(out.time, out.state, out.jerk, out.new_calculation, out.finished)
    state = out.state
    if out.finished:
        break
```

```text
0.5 State(p=0.020833333333333332, v=0.125, a=0.5) 1.0 True False
1.0 State(p=0.16666666666666666, v=0.5, a=1.0) 0.0 False False
4.0 State(p=6.0, v=3.0, a=0.0) 0.0 False False
4.5 State(p=7.5, v=3.0, a=0.0) 0.0 False False
5.0 State(p=9.0, v=3.0, a=0.0) -1.0 False False
9.0 State(p=15.0, v=0.0, a=0.0) 0.0 False True
```

This is a simulation. In a drive loop the command is `out.state`. The first
successful update already advances by one period. At tick 8 the ideal time is 4
s and the state is $(6,3,0)$. The next two commands lie at the middle and end
of the cruise. The ideal finish is tick 18, but a program should use `finished`
to decide. At a switch `jerk` describes the phase just beginning. A switch may
fall inside a cycle, so holding this one jerk until the next tick need not
reconstruct the motion.

Count updates from one and call the count $n$. For an unchanged period the
internal time at tick $n$ is the exact product $nh$. After `set_cycle` it is
the exact sum of periods on the motion. The displayed time is rounded to
nearest. Each state component is rounded towards zero. The jerk bound concerns
the underlying acceleration. The difference of two rounded readings, divided by
a small period, can give a different rate.

## What does finished mean?

The end of a motion can fall between ticks, so “finished” needs a definition.
Ordinarily the controller compares the exact clock with the end of the motion.
A target at rest with zero position tolerance stays at its requested position.
If the target is moving, the motion continues. After an extra $\Delta t$
seconds the velocity is $v_f+a_f\Delta t$, and the position has advanced by
$v_f\Delta t+a_f(\Delta t)^2/2$ from the finish selected in Chapter 8. A
nonzero $a_f$ can eventually drive the joint past its speed limit, so send the
next request in time.

There is one exception at the boundary, a recovery that ends exactly on a tick
with no main trip after it. On that tick the rounding step between parts can
still show up. The usual end-state guarantee holds from the next tick.

Pass `whole_cycles=True` when the end must coincide with a tick. Call the
stored duration $T$. It can be rounded upwards, so the exact product $nh$ on
that tick can lie just below it. Let $T^-$ be the largest binary64 number
strictly below $T$. For whole cycles, $T^-<nh\le T$ counts as reaching $T$. For
example, with $T=9.5$ its neighbour is $9.5-2^{-49}$. The left endpoint itself
is too early.

A minimum duration counts from the update that plans. Keep it unchanged while
following, since changing the requested minimum or the whole-cycle flag replans
every joint. Changing the period with `set_cycle` alone keeps the motion, but
can move the finish between ticks.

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

The controller applies timing to every moving joint, treating each independent
one as a separate group of one. Standing and switched-off joints ignore it. In
a direct call to `plan_joints`, only the group uses the timing. The proof
checks that, in whole-cycle mode and on a fixed period, a moving joint with its
command passed back finishes on its planned tick. The corresponding claim for
every member of a synchronized group over the entire loop is tested.

To save work, a following cycle can choose which stored motion to read before
decoding it. For a mixture it can use the same two rows to get both state and
jerk. Near zero, a small velocity can be the difference of two much larger
numbers. A tighter error interval often settles its rounding sooner. If the
interval still straddles a rounding boundary, exact arithmetic can settle the
result. These shortcuts promise no deadline.

## Why keeping the remainder matters

A plan is held because planning again can lose it. A fresh `plan` from a
rounded state near the gates can lose the one-second route of Chapter 5.
Repeating this in every cycle has no arrival guarantee.

For one joint without a controller, `replan` takes a held trajectory, the count
already commanded, a fixed nominal period and the request. Pass the exact
sample returned at the floating-point product `count * cycle`. With the same
request `replan` keeps the remainder of the held motion unless a new plan is
strictly shorter. Reset the count only on replacement. After two half-second
commands the original plan has $9-2(0.5)=8$ s left.

```python
import motion

target = (15, 0, 0)
held = motion.plan((0, 0, 0), target, 3, 1, 1)
state = held.sample(2 * 0.5)
print(state, motion.plan(state, target, 3, 1, 1).duration)
new = motion.replan(held, 2, 0.5, state, target, 3, 1, 1)
print(new is held, new.sample(1.5 if new is held else 0.5))
```

```text
State(p=0.16666666666666666, v=0.5, a=1.0) 8.0
True State(p=0.5416666666666666, v=1.0, a=1.0)
```

The fresh call also reports 8 s. The identity test `new is held` shows that the
original object was kept. Its next sample is at $3/2$ s. From the exact second
command, another half second at acceleration 1 adds $1/4+1/8$ m. The position
is $1/6+3/8=13/24$ m and the velocity is 1 m/s. A replacement would have its
own clock starting at zero, so its first sample would be at $1/2$ s.

Keeping the remainder gives a bound on arrival. Each cycle consumes one period,
and a replacement cannot add time back. So arrival stays within the original
schedule plus one cycle for rounding, including recovery. This requires
successful samples, the same request, the proper count, the last command passed
back and a fixed period. The count bound is $2^{53}$ cycles. A changing
measured state breaks the argument.

## Stop from the last command

A stop is a request without a target position. At tick 8 let the slide stop
instead of cruising. Velocity control to rest requires $\tau(3)=4$ s. The mean
velocity is $3/2$, so the slide covers 6 more metres and stops at 12 m. This
position follows from the braking. No stopping position was requested.

```python
import motion

brake = motion.stop((6, 3, 0), 3, 1, 1)
print(brake.duration, brake.sample(5))
```

```text
4.0 State(p=12.0, v=0.0, a=0.0)
```

The two ramps last $A/J=1$ s each and the hold lasts $(3-A^2/J)/A=2$ s. The
planner must round such a quotient down. To do so it can test a proposed length
directly. Multiply the length and its next larger neighbour by the positive
divisor. The first product must be at most the numerator and the second
strictly greater. If the leading digits give too rough a guess, the remaining
digits can refine it. This finds the same stop faster.

The time of a stop has a general bound. Assume finite positive symmetric limits
and an admissible state, including its settled velocity. Remove the
acceleration first and then brake. Removing the acceleration takes at most
$A/J$. Call the magnitude of the resulting velocity $x$. It is at most $V$. The
time to remove it is at most $x/A+A/J$. This holds even for a triangular
change, since $(\sqrt{x/A}-\sqrt{A/J})^2\ge0$ gives $2\sqrt{x/J}\le x/A+A/J$.
The total is at most $A/J+(V/A+A/J)$. The direct shortest stop can be quicker
than this construction.

Rounding its phase times down leaves small endpoint errors but does not spend
extra time. A stop from within the limits has exact speed and acceleration
bounds. A stop from outside uses velocity control and can exceed the speed
limit.

On the controller call `ctl.stop(3, 1, 1)` between updates. If accepted,
subsequent updates follow the stop regardless of their ordinary inputs until
`ctl.release()`. A refused stop does **nothing**, so handle the error. With
several joints a stop brakes each one separately, including inactive joints,
with no common finish or line constraint. These commands do not check that a
motor obeys them, and they are no certified protection.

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

## Where this is in the code

[Passed.antt](https://github.com/allwinlucious/verified-trajectories/blob/aff5ff2d8e829f92ad79b3a84bd99a2897fc7ce6/rattle/joint_loop/proofs/Passed.antt) proves `one-calculation` and
`from-the-plan`. See [ends-in-its-cycle](https://github.com/allwinlucious/verified-trajectories/blob/aff5ff2d8e829f92ad79b3a84bd99a2897fc7ce6/rattle/joint_loop/proofs/Ends.antt) for timing and
[arrives](https://github.com/allwinlucious/verified-trajectories/blob/aff5ff2d8e829f92ad79b3a84bd99a2897fc7ce6/rattle/outside/proofs/Arrives.antt) for replanning.
[swift.rt](https://github.com/allwinlucious/verified-trajectories/blob/aff5ff2d8e829f92ad79b3a84bd99a2897fc7ce6/rattle/motion/src/swift.rt) checks stop lengths.
[sample.rt](https://github.com/allwinlucious/verified-trajectories/blob/aff5ff2d8e829f92ad79b3a84bd99a2897fc7ce6/rattle/shared_motion/src/sample.rt) and
[quick.rt](https://github.com/allwinlucious/verified-trajectories/blob/aff5ff2d8e829f92ad79b3a84bd99a2897fc7ce6/rattle/shared_motion/src/quick.rt) handle shared samples.

---

[How close is close enough](08-how-close-is-close-enough.md) · [Contents](Home.md) · [Checking the promises](10-checking-the-promises.md)
