# 10. Checking the promises

**Does a reading of 15 m at 9 s show that the slide arrived as soon
as possible?** Consider a second program that holds the slide at
rest for 9 s and then sets the displayed position to 15. It gives
the same final reading. Its velocity has zero area. One arithmetic
check already exposes the mistake. What would exclude *every*
such mistake for *every* request?

## Why is there so much between the formula and the program?

The seven lengths in Chapter 3 give **one motion**. They even give
the right answer for a slide going 15 m from rest. Now let the fixture
accept a miss of 3 m. The very same motion still lands, but it loses
to the 13.5 m trip by half a second. The library must show that
**no motion ending close enough to count is faster** by more than
the time allowance. That comparison includes motions whose switches
look nothing like the seven pieces. Some formulas come with a proof
that settles the question for every input they accept. Other paths
check the proposed motion and exclude earlier times as they run.

Then the drive asks where to be *now*. One second into the original
trip the exact state is $(1/6,1/2,1)$. The library must be able to
evaluate the motion at any requested time and return each component
rounded toward zero. At the next update it must accept the rounded
command back, recognize the unchanged request and advance the same
clock. Otherwise a minute error in position could send the slide
around the five-second detour at the gates. The comparison, the
sampler and the controller each answer a question the seven lengths
alone leave open.

With zero endpoint velocities and
accelerations, $V=3,A=J=1$, the greatest displacement in 9 s
is 15 m. Chapter 4 constructs an example and bounds every rival.
Now ask what should count as a rival. Does it have to satisfy limits
between samples? Does it have to end exactly at the fixture? Is it
allowed to be moving? A perfectly checked proof can answer the wrong
question if one of these conditions is missing.

Start at [the specification](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/spec/motion.md). Follow its
named statements into the [mathematical promises](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/lean/Promises.lean)
and the [contract records](https://github.com/allwinlucious/verified-trajectories/tree/d943cbbd522b08fd096bc3db6335d39048dbbe6e/statements).
The records make changes visible. A weaker statement and a matching
new record can pass together. Someone must read both the statement
and its definitions, check the assumptions are possible and compare
them with the intended request.

## Read the two proofs separately

Lean checks real-number mathematics. Its **kernel** is the part that
checks a completed proof against the rules of the logic. Mathlib
is the library of mathematics used to state and prove the results.
A digest is a short value computed from a file to detect changes.
[The statement record](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/lean/statements.txt) also fixes the
definitions on which public theorems depend. The project checks
dependencies and compiled package digests before building, checks
for unfinished proofs and extra assumptions, and submits its
compiled declarations to the same kernel again. The admitted
foundational principles are `propext`, `Classical.choice` and
`Quot.sound`. They allow equivalent propositions to be identified,
a witness to be selected when one exists, and equivalent elements
to represent the same class. A separate kernel also checks the selected main
theorems and their dependencies against `Promises.lean`. The
comparison program, the meaning of the Mathlib definitions and
the origins of the pinned compiled files still matter.

Rattle is the language of the implementation. A **crate** is a
buildable unit. In it `src/` holds functions and their contracts,
`specs/` defines the terms, and `proofs/` contains proofs written
in a logic called AnTT. A contract says what follows from an input
and the returned result. For example, [`motion::plan::plan`](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/rattle/motion/src/plan.rt#L180)
contains these lines.

```text
ensures planned { Planned input.now result }
ensures safe { Safe input.now result }
```

Read `input.now` as the input at the call and `result` as the
returned value, including the possibility of an error. Open the
[answer definitions](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/rattle/motion/specs/Answer.antt) next.
For the ordinary equal-limit position request, follow `Planned`
through `Sought`, `Planned-even` and `Searched`. On success `Found-at`
selects `Smooth` with a jerk bound or `Plainly` without it. `Safe`
describes what the caller can rely on along the returned trajectory.
On an error, `Safe` alone says nothing.

Follow `Smooth` in [`Seen.antt`](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/rattle/motion/specs/Seen.antt).
It relates the library's units and stored phases to a planner request
and answer. `Smooth-by` uses `Planned-found` in
[`Near.antt`](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/rattle/fast/specs/Near.antt).
This allows the retries of Chapter 8. For the limits actually used,
the planner's own `Planned` requires `Answers`, which pairs the
request with [`Right`](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/rattle/fast/specs/Clause.antt),
which requires both `Lands` and `Unbeaten`. The former follows the actual
phases. The latter limits duration and calls `NoLater`. Read its
arrows as “given any rival motion, if its miss counts, then the
answer satisfies the time bound.” Chapter 8 supplied the bound.

Without a jerk bound, [`Bow-Told`](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/rattle/fast/specs/ParabolaPlan.antt)
pairs `Bow-Lands` with `Bow-Least` and adds `Bow-Words` for the
rounded phase times. For a group,
[`mixed::plan_many`](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/rattle/fast/src/mixed.rt)
promises `Mixed-Answers-on` on success. Follow `Mixed-on` to
[`Together-on`](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/rattle/fast/specs/Paced.antt).
It requires a motion for each joint in the time left to it and
`NoLater-on` for the group. In the gate pair the two landing checks
say that 5 s works. The common comparison explains why the search
could pass over 2, 3 and 4 s and all the times between them.

## Do the two proofs mean the same thing?

Lean integrates
acceleration to get velocity. AnTT's
[`Primitive`](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/rattle/fast/specs/LeastTime/Motion.antt)
asks that any straight upper bound on a weighted acceleration
bound the corresponding weighted change in velocity by its area,
on every subinterval. An ordinary integral satisfies that test.
Conversely, divide the time interval into pieces. On each use
weights $1$ and $-1$ with the tightest constant upper bounds on
acceleration and its negative. Summing traps the change between lower and
upper sums. Over a piece of length $s$ the jerk bound makes the
gap in acceleration at most $Js$, so the area gap is at most
$Js^2$. Over the entire trip the gap is at most $JT$ times the
longest piece. Shrinking it forces the integral. The same argument
works from velocity to position with $A$ in place of $J$.

That is a [human comparison](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/docs/lean-to-antt.md).
No program checks the correspondence. The AnTT proof develops
the comparison it needs again. No Lean proof is imported into it.

## Where the promise ends

Read [the trust account](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/docs/trust.md) alongside the code.

- The jerk-limited planner bounds the motion at every real instant. For a
  normal single-joint `plan` the library states acceleration bounds
  at rational times, speed bounds in position control through the
  finish and beyond it if $a_f=0$, and the jerk bound between
  rational times before the finish. For a shared motion the bounds
  start strictly after zero. Recovery has separate conditions. A
  continuity argument inside a phase helps explain the intervening
  times. It does not expand the checked statement.
- An answer and a refusal have different meanings. `InvalidInput`
  identifies a broken rule. `TrajectoryDuration` generally means
  no acceptable answer was found within the 7000 s search horizon.
  `LimitRange` can mean a missing or zero limit led outside the
  numerical range. Neither generally proves impossibility.
  `NoMotion` for a zero limit is a different decision. How often
  a search misses an existing answer is tested.
- The Rattle front end translates the program to the intermediate
  code considered by the proofs. The compiler and checker are
  research previews with known holes. The compiler binary and source
  revision are pinned. Matching a digest confirms which file was used. It cannot
  establish its correctness. A reused proof also depends on the earlier run,
  the build system's list of inputs and the cache store.
- The optimized join that produces `libmotion.so` checks no theorem
  about that machine code. The source contracts for the C entry
  points assume valid memory. The headers, array lengths and pointers,
  conversion to slices, language wrappers and packaging need separate
  review. The operating system, available stack and memory and an
  x86-64-v3 processor with fused multiply-add matter. The processor
  capability is assumed. A fused multiply-add computes a product
  plus a third number with only one rounding.
- Use round-to-nearest arithmetic, retain the tiny values near zero
  called subnormals and keep arithmetic exceptions masked throughout
  the call. The sampler's specified result rounds towards zero even
  though the underlying arithmetic uses nearest rounding. The C interface checks the
  calling thread's settings. Absence of a false alarm under the
  model is proved. Detecting changed rounding or flushing is tested.
  Unmasked exceptions can stop the process. Serialize calls on one
  native controller.
- Repeatable bits for general planning, no native allocation while following
  after the first call on a thread, and catching an overlapping Python
  stop are test results. A bound on a reported operation count is
  distinct from showing that every operation was counted. No execution
  deadline, drive response or collision avoidance follows.

## Check the edition

Run these commands from the repository root with Docker Compose.
The first two commands check the arithmetic and the recorded Rattle
statements. The loop regenerates both figure themes inside the draft.

```sh
docker compose run --rm -T py python wiki-draft/numbers_exact.py
docker compose run --rm -T py python tools/statements.py check
for plot in area phases comparison blocked mix
do
  docker compose run --rm -T py python "wiki-draft/figures/$plot.py"
done
```

For the mathematical proofs, check the downloaded packages before
loading them. The parentheses keep the directory change local.

```sh
(
  set -e
  cd lean
  docker compose run --rm lean lake exe cache get
  docker compose run --rm lean scripts/check_packages.sh
  docker compose run --rm lean lake build
  docker compose run --rm lean lake env lean scripts/CheckAxioms.lean
  docker compose run --rm lean lake env lean scripts/Statements.lean
  docker compose run --rm lean scripts/replay.sh
  docker compose run --rm --no-deps comparator
)
```

For the examples on x86-64 Linux, fetch the pinned compiler and
sources, then build just the shared library. The
[`motion_shared` target](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/rattle/ffi/BUILD.bazel)
joins the code without a proof build. Use the resulting binary for
tests. To run a chapter example, replace the quoted argument to
`python3 -c` with its Python block in single quotes.

```sh
tools/fetch_rattle.sh
docker compose run --rm -T rattle sh -c 'cd rattle && bazel --host_jvm_args=-Xmx3g build --local_resources=memory=5000 //ffi:motion_shared && install -D -m 755 bazel-bin/ffi/motion_shared ../build/libmotion.so'
docker compose run --rm -T -e PYTHONPATH=python rattle python3 -c 'import motion; print(motion.plan((0,0,0),(15,0,0),3,1,1).sample(4))'
docker compose run --rm -T -e MOTION_LIBRARY=/work/build/libmotion.so py python tests/checks/check_library_limits.py
```

The expected sample is $(6,3,0)$. To check the crate list, build
the proof targets and check their theorems and verdicts separately,
run the following command after fetching the toolchain.

```sh
docker compose run --rm -T rattle .github/rattle_proofs.sh
```

For package replay, negative tests and cache assumptions see
[the reproduction guide](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/docs/reproduce.md).

## From a promise to its evidence

The last column names the Python call or field for an example,
or the Rattle function for a planner contract. Lean names omit the
common `Trajectories` prefix.

| Promise | Formula | Theorem or contract | Function |
|---|---|---|---|
| A short rest trip forms a triangle. | $T_*=2\sqrt{D/A}$ | [`Position1D.fastest_isLeast`](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/lean/Trajectories/Position1D.lean#L206) | `plan` |
| Moving ends can meet on one ramp. | $D_0=(v_0+v_f)T_0/2$ | [`PositionState1D.fastest_isLeast`](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/lean/Trajectories/PositionState1D.lean#L277) | `plan` |
| The full rest profile with cruise is fastest. | $T_*=D/V+\tau(V)$ | [`PositionJerk1D.fastest_isLeast`](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/lean/Trajectories/PositionJerk1D.lean#L956) | `plan` |
| The gate tie disappears for finite jerk. | $T\ge5$ | [`OneIdea.alone`](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/lean/Trajectories/OneIdea.lean) | `plan` |
| Joined ends allow a range of displacements. | $L(T)\le D\le U(T)$ | [`Directional.feasible_iff`](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/lean/Trajectories/DirectionalClosed.lean#L136) | `plan_joints` |
| All joints need the same allowed time. | $T_*=\min\bigcap_i\mathcal D_i$ for duration sets $\mathcal D_i$ | [`DirectionalSync.tSync_isLeast_search`](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/lean/Trajectories/DirectionalSync.lean#L167) | `plan_joints` |
| Recovery minimizes its first part under the stated restrictions. | $T_r=3/2$ in Chapter 7 | [`Recovery.recoveryTime_isLeast`](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/lean/Trajectories/RecoveryCases.lean#L703) | `plan`, `recovery` |
| One jerk-limited joint with equal limits meets the time bound. | $T\le s+2^{-38}s+2^{-40}$ | [`NoLater` contract](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/rattle/fast/specs/Clause.antt) | [`one::plan`](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/rattle/fast/src/one.rt#L136) |
| The row respects each direction. | $v_{\min}\le v\le v_{\max}$ up to speed slack | [`Sided-Answered` contract](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/rattle/fast/specs/Sided.antt) | [`sided::plan`](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/rattle/fast/src/sided.rt#L245) |
| A common rival limits lateness. | $T\le s+2^{-38}s+2^{-40}$ in seconds | [`Together-on` contract](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/rattle/fast/specs/Paced.antt) | [`mixed::plan_many`](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/rattle/fast/src/mixed.rt#L177) |
| Without a jerk limit the comparison uses exact final velocity. | $v(s)=v_f$ | [`Bow-Least` contract](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/rattle/fast/specs/Parabola.antt) | [`parabola_plan::plan`](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/rattle/fast/src/parabola_plan.rt#L214) |
| A sample rounds towards zero. | $p=t^3/6$ on the first ramp | [`sample: exact` contract](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/rattle/motion/src/sample.rt#L1124) | `sample` |
| Unchanged input keeps the plan. | $t=nh$ for constant period | [`from-the-plan`](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/rattle/joint_loop/proofs/Passed.antt) | `Controller.update` |
| Braking from a steady velocity reaches rest. | $T_*=\tau(3)$ in Chapter 9 | [`Brake.optimal_stop`](https://github.com/allwinlucious/verified-trajectories/blob/d943cbbd522b08fd096bc3db6335d39048dbbe6e/lean/Trajectories/Brake.lean#L259) | `stop` |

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

---

[One control cycle at a time](09-one-control-cycle-at-a-time.md) · [Contents](Home.md)
