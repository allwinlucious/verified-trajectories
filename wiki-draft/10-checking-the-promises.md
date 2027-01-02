# 10. Checking the promises

**Does a reading of 15 m at 9 s show that the slide arrived as soon as
possible?** Consider a second program that holds the slide at rest for 9 s and
then sets the displayed position to 15. It gives the same final reading. Its
velocity has zero area, so one arithmetic check already exposes the mistake.
What would exclude *every* such mistake for *every* request?

## Why is there so much between the formula and the program?

The seven lengths in Chapter 3 give **one motion**. They even give the right
answer for a slide going 15 m from rest. But they leave much open. Let the
fixture accept a miss of 3 m. The very same motion still lands, but it loses to
the 13.5 m trip by half a second. The library must show that **no motion ending
close enough to count is faster** by more than the time allowance. That
comparison includes motions whose switches look nothing like the seven phases.
Some formulas come with a proof that settles the question for every input they
accept. Other paths through the program check the proposed motion and exclude
earlier times as they run.

Then the drive asks where to be *now*. One second into the original trip the
exact state is $(1/6,1/2,1)$. The library must be able to evaluate the motion
at any requested time and return each component rounded towards zero. At the
next update it must accept the rounded command back, recognize the unchanged
request and advance the same clock. Otherwise a minute error in position could
send the slide around the five-second detour at the gates. So the comparison,
the sampler and the controller each answer a question that the seven lengths
leave open.

The comparison also depends on what counts as a rival. With zero endpoint
velocities and accelerations, $V=3,A=J=1$, the greatest displacement in 9 s is
15 m. Chapter 4 constructs an example and bounds every rival. Does such a rival
have to satisfy the limits between samples? Does it have to end exactly at the
fixture? Is it allowed to be moving there? If one of these conditions is
missing, a perfectly checked proof can answer the wrong question.

## Read the two proofs separately

A theorem about real numbers can bound the area of every possible velocity
graph. A contract on a function says what its result must satisfy under given
assumptions. For a successful plan the contract has two parts. The stored
phases must obey the limits and land close enough. The time must also stand up
to every rival that counts. The proof checks both parts for the planner under
its stated conditions.

A reported error has a meaning of its own. A contract saying “if successful,
the motion is safe” would let a function refuse every request. That is why
Chapter 8 has a separate promise of progress for a short move.

A proof checker checks only the statement it receives. To judge the statement,
read its definitions. Are the assumptions possible? Do the end conditions
include acceleration? Does the comparison include a rival that reverses
direction? Recording the statements makes a change visible. But a weakened
promise and an updated record can pass the same check together.

## Do the two proofs mean the same thing?

The theorem and the contract describe the change of velocity in different ways,
so it must be shown that they agree. The theorem integrates acceleration. The
contract tests upper bounds. If a straight line lies above the acceleration on
an interval, the change in velocity cannot exceed the area under that line. The
test also applies after multiplying both quantities by a weight. Taking weight
$-1$ gives the lower bound.

An integral passes these tests. Conversely, a change that passes all the tests
must equal the integral. To see this, divide $[0,T]$ into pieces. On piece $i$,
let the length be $\Delta t_i$ and the least and greatest accelerations be
$a_i^-$ and $a_i^+$. Use these as constant bounds. When the changes in velocity
are added, every intermediate reading cancels, which leaves

$$
\sum_i a_i^- \Delta t_i\le v_f-v_0\le\sum_i a_i^+ \Delta t_i.
$$

Let $H$ be the longest piece. The jerk limit gives
$a_i^+-a_i^-\le J\Delta t_i$, so the gap between the sums is

$$
\sum_i(a_i^+-a_i^-)\Delta t_i
\le J\sum_i(\Delta t_i)^2
\le JH\sum_i\Delta t_i=JHT.
$$

For example, with $J=1,T=9$ and 90 equal pieces the gap is at most
0.9 m/s. With 900 it is at most 0.09 m/s. As $H$ tends to zero
both sums approach the integral, trapping the change at that value.
Use $A$ in place of $J$ to pass from velocity to position.
This comparison is a human argument. The two sets of proofs are
checked separately.

## Which instants can a caller use?

A guarantee is useful only at the instants it covers. The jerk-limited planner
bounds a real motion at every instant. The public library states several bounds
at **rational** times, numbers that can be written as an integer divided by a
positive integer. Every finite binary64 time is rational, and so is the exact
sum of any finite number of binary64 periods. So a caller can ask for a sample
between ticks and still use the guarantee.

For an ordinary single joint the acceleration bound starts at time zero. In
position control the speed bound applies through arrival and continues if
$a_f=0$. With a jerk limit the acceleration change is bounded between rational
times before the finish. For a shared motion these guarantees start strictly
after zero. Recovery has its own bounds. The controller also covers each
commanded state.

No binary64 argument asks for exactly $\sqrt2$ seconds. The bound still holds
there, by an argument on paper. Within a continuous phase, a strict violation
at that instant would persist on a small interval, and this interval contains a
rational time, where the bound is known. At a jump, check the two sides and the
convention for the switch itself. Checking a finite list of samples cannot
replace this argument.

## What does the cap rule out?

The library searches only up to a greatest duration, the cap. The search
includes **7000 s**. Keep the slide limits and move the fixture to
$3(7000-4)=20988$ m. The two changes cover 12 m in 8 s. The cruise takes
$(20988-12)/3=6992$ s, so the slide can arrive right at the cap.

The error `TrajectoryDuration` generally says that the input passed the rules
and the search found no acceptable answer within that cap. A search can also
fail on a feasible request. And the exact target can take longer than the cap
even when an allowed miss gives a short answer. The contract allows up to 7001
s for the main motion to leave room for rounding. This bounds the whole
duration when there is no separate recovery. The extra second is not part of
the search.

For an untimed joint starting outside its limits, recovery and the main trip
each get the cap. A timed joint or a group waiting for recovery gets one cap
for both parts together. A minimum duration and a cycle period can leave no
permitted time. With a minimum of 6999 s and a period of 999 s, seven ticks
give 6993 s, too early, and eight give 7992 s, past the cap.

```python
import motion

trip = motion.plan((0, 0, 0), (15, 0, 0), 3, 1, 1)
print(trip.sample(4))
print(motion.plan((0, 0, 0), (20988, 0, 0), 3, 1, 1).duration)
joint = motion.Joint((0, 0, 0), (15, 0, 0), 3, 1, 1)
try:
    motion.plan_joints([joint], min_duration=6999, cycle=999)
except motion.TrajectoryDuration as error:
    print(type(error).__name__)
```

```text
State(p=6.0, v=3.0, a=0.0)
7000.0
TrajectoryDuration
```

In some cases the error says more. For a stop or a jerk-limited change to a
steady velocity from within the limits, it rules out every exact solution
through 7000 s. For the zero-tolerance rest formula of Chapter 8 with three
finite positive symmetric limits and distinct positions of magnitude at most
$2^{996}$ m, it gives a lower bound of $7000(1-2^{-43})$ s. That is about 0.8
ns below the cap.

## Where the promise ends

The proofs rest on tools and conditions that they do not themselves check.

- **The checker for the theorems.** It uses a small kernel to verify completed
  proofs. The project compares recorded statements and dependencies,
  checks for unfinished proofs and extra assumptions and repeats
  the kernel check. A separate checker compares selected theorems
  and their dependencies with independent statements. The definitions
  and the origin of the compiled dependencies still matter.
- **The compiler and the checker for the contracts.** The compiler translates the
  source into the intermediate code considered by the proofs. Both are
  research previews with known holes. The compiler binary and source
  revision are pinned. A matching digest, a short value calculated from
  a file, confirms which file was used. It cannot
  establish that the file is correct. A reused proof also depends on the earlier
  run, the build system's list of inputs and the cache store.
- **The step from proved code to the running library.** The proofs stop before the
  final optimization and linking of the shared library. The source contracts for
  the C entry points assume valid memory. The headers, array lengths and pointers,
  conversion to slices, language wrappers and packaging need separate
  review. The operating system and the available stack and memory matter too. The
  processor is assumed to be an x86-64-v3 processor with fused multiply-add, which
  computes a product plus a third number with only one rounding.
- **The caller's settings.** Use round-to-nearest arithmetic, retain the tiny
  values near zero called subnormals and keep arithmetic exceptions masked
  throughout the call. The sampler's result is rounded towards zero even
  though the underlying arithmetic rounds to nearest. The C interface checks the
  calling thread's settings. It is proved that this check raises no false alarm
  under the model. That it detects changed rounding or flushing is tested.
  Unmasked exceptions can stop the process. Serialize calls on one
  native controller.
- **Claims that are only tested.** These are repeatable bits for general planning,
  no native allocation while following after the first call on a thread, and
  catching an overlapping Python stop. A bound on a reported operation count does
  not show that every operation was counted. Nothing here implies an execution
  deadline, a drive response or collision avoidance.

## Read the result with its conditions

Each result of the book holds only under the conditions beside it.

| Question | Result | Conditions |
|---|---|---|
| How long does a triangle take? | $T_*=2\sqrt{\lvert D\rvert/A}$ | Rest to rest, no jerk limit, $\lvert D\rvert\le V^2/A$ |
| How long with a cruise? | $T_*=\lvert D\rvert/V+\tau(V)$ | Rest to rest, $\lvert D\rvert\ge V\tau(V)$, symmetric limits |
| What happens between the gates? | $T_*=1$ without a jerk limit. For finite $J>0$, $T_*\ge5$ is a lower bound. At $J=1$, $T_*=4+\sqrt{11}$. | Chapter 5, exact endpoints, zero end accelerations for finite jerk |
| Which displacements fit? | $L(T)\le D\le U(T)$ | The ends must join in time $T$ |
| When can all joints arrive? | $T_*=\min\bigcap_i\mathcal D_i$ | Exact duration sets, common arrival |
| How long until speed returns to its limit? | $T_r=\sqrt{2x/J}$ for $x\le A^2/(2J)$, otherwise $T_r=x/A+A/(2J)$ | Excess speed $x>0$, zero start acceleration, symmetric limits, $A^2\le4JV$. Chapter 7 gives $3/2$ s for $x=A=J=1$. |
| How late may a plan be? | $T\le s+2^{-38}s+2^{-40}$ in seconds | Single symmetric jerk-limited position request, counted rival of duration $s$, ordinary units |

## Exercises

1. A program reports 9 s and a final position of 15 m. What single
   intermediate call distinguishes the stationary impostor from the
   calculated trip? What would that call still leave open?
2. Ask `motion.check((0,0,0),(15,4,0),3,1,1)` for a reason. Would a
   longer duration repair the request?

### Answers

1. `sample(4)` should give the state near $(6,3,0)$, while the
   impostor still has zero displacement. Passing that check alone
   leaves all the other times and the comparison with rivals open.
2. Rule 15 says the target velocity exceeds 3 m/s. Even unlimited time cannot make
   a velocity of 4 comply at arrival. A failed search on valid input
   would be a different claim.

## Where this is in the code

Start with the [specification](https://github.com/allwinlucious/verified-trajectories/blob/aff5ff2d8e829f92ad79b3a84bd99a2897fc7ce6/spec/motion.md). Compare the
[Lean statements](https://github.com/allwinlucious/verified-trajectories/blob/aff5ff2d8e829f92ad79b3a84bd99a2897fc7ce6/lean/Promises.lean) with the
[Rattle contracts](https://github.com/allwinlucious/verified-trajectories/blob/aff5ff2d8e829f92ad79b3a84bd99a2897fc7ce6/rattle/motion/src/plan.rt). For the smooth slide,
follow `Planned` through [Smooth](https://github.com/allwinlucious/verified-trajectories/blob/aff5ff2d8e829f92ad79b3a84bd99a2897fc7ce6/rattle/motion/specs/Seen.antt) to
[Right](https://github.com/allwinlucious/verified-trajectories/blob/aff5ff2d8e829f92ad79b3a84bd99a2897fc7ce6/rattle/fast/specs/Clause.antt), which requires `Lands` and `Unbeaten`.
[Primitive](https://github.com/allwinlucious/verified-trajectories/blob/aff5ff2d8e829f92ad79b3a84bd99a2897fc7ce6/rattle/fast/specs/LeastTime/Motion.antt) gives the area test.
Read the [comparison](https://github.com/allwinlucious/verified-trajectories/blob/aff5ff2d8e829f92ad79b3a84bd99a2897fc7ce6/docs/lean-to-antt.md) and [trust assumptions](https://github.com/allwinlucious/verified-trajectories/blob/aff5ff2d8e829f92ad79b3a84bd99a2897fc7ce6/docs/trust.md) alongside it.

For the examples on x86-64 Linux, use [the build instructions](https://github.com/allwinlucious/verified-trajectories/blob/aff5ff2d8e829f92ad79b3a84bd99a2897fc7ce6/docs/reproduce.md#the-rattle-binaries)
with target `//ffi:motion_shared` in `rattle/`. Copy
`bazel-bin/ffi/motion_shared` to `build/libmotion.so` at the repository
root. From that root run `PYTHONPATH=python python3 wiki-draft/check_examples.py`.
A matching run prints `13 examples match their printed output.`
The [reproduction guide](https://github.com/allwinlucious/verified-trajectories/blob/aff5ff2d8e829f92ad79b3a84bd99a2897fc7ce6/docs/reproduce.md) covers the separate proof builds.

[Symbols and units](Symbols.md)

---

[One control cycle at a time](09-one-control-cycle-at-a-time.md) · [Contents](Home.md)
