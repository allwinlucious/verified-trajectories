# 10. Checking the promises

**Does a reading of 15 m at 9 s show that the slide arrived as soon
as possible?** Consider a second program that holds the slide at
rest for 9 s and then sets the displayed position to 15. It gives
the same final reading. Its velocity has zero area. One arithmetic
check already exposes the mistake. What would exclude *every*
such mistake for *every* request?

## Start with the sentence

Choose a narrow claim first. With zero endpoint velocities and
accelerations, $V=3,A=J=1$, the greatest displacement in 9 s
is 15 m. Chapter 4 constructs an example and bounds every rival.
Now ask what should count as a rival. Does it have to satisfy limits
between samples? Does it have to end exactly at the fixture? Is it
allowed to be moving? A perfectly checked proof can answer the wrong
question if one of these conditions is missing.

Start at [the specification](https://github.com/allwinlucious/verified-trajectories/blob/4b67c06d1d17b22f56e6e54e1a6280f6fcb2165c/spec/motion.md). Follow its
named statements into the [mathematical promises](https://github.com/allwinlucious/verified-trajectories/blob/4b67c06d1d17b22f56e6e54e1a6280f6fcb2165c/lean/Promises.lean)
and the [contract records](https://github.com/allwinlucious/verified-trajectories/tree/4b67c06d1d17b22f56e6e54e1a6280f6fcb2165c/statements).
The records make changes visible. A weaker statement and a matching
new record can pass together. Someone must read both the statement
and its definitions, check the assumptions are possible and compare
them with the intended request.

## Read the two proofs separately

Lean checks real-number mathematics. Its **kernel** is the part that
checks a completed proof against the rules of the logic. Mathlib
is the library of mathematics used to state and prove the results.
A digest is a short value computed from a file to detect changes.
[The statement record](https://github.com/allwinlucious/verified-trajectories/blob/4b67c06d1d17b22f56e6e54e1a6280f6fcb2165c/lean/statements.txt) also fixes the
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
and the returned result. For example, [`motion::plan`](https://github.com/allwinlucious/verified-trajectories/blob/4b67c06d1d17b22f56e6e54e1a6280f6fcb2165c/rattle/motion/src/plan.rt#L180)
contains these lines.

```text
ensures planned { Planned input.now result }
ensures safe { Safe input.now result }
```

Read `input.now` as the input at the call and `result` as the
returned value, including the possibility of an error. Open the
[answer definitions](https://github.com/allwinlucious/verified-trajectories/blob/4b67c06d1d17b22f56e6e54e1a6280f6fcb2165c/rattle/motion/specs/Answer.antt) next.
For the jerk-limited planner, [`Right`](https://github.com/allwinlucious/verified-trajectories/blob/4b67c06d1d17b22f56e6e54e1a6280f6fcb2165c/rattle/fast/specs/Clause.antt)
requires both `Lands` and `Unbeaten`. The former follows the actual
phases. The latter limits duration and calls `NoLater`. Read its
arrows as “given any rival motion, if its miss counts, then the
answer satisfies the time bound.” Chapter 8 supplied the bound.
<!-- check at release: follow the rebuilt one-joint entry point to both the landing and comparison clauses. -->

For an example of a definition worth inspecting, Lean integrates
acceleration to get velocity. AnTT's
[`Primitive`](https://github.com/allwinlucious/verified-trajectories/blob/4b67c06d1d17b22f56e6e54e1a6280f6fcb2165c/rattle/fast/specs/LeastTime/Motion.antt)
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

That is a [human comparison](https://github.com/allwinlucious/verified-trajectories/blob/4b67c06d1d17b22f56e6e54e1a6280f6fcb2165c/docs/lean-to-antt.md).
No program checks the correspondence. The AnTT proof develops
the comparison it needs again. No Lean proof is imported into it.

## Where the promise ends

Read [the trust account](https://github.com/allwinlucious/verified-trajectories/blob/4b67c06d1d17b22f56e6e54e1a6280f6fcb2165c/docs/trust.md) alongside the code.

- The planner's limit statement concerns every real instant. For a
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
- Repeatable bits for general planning, no allocation while following
  after the first call on a thread, and catching an overlapping Python
  stop are test results. A bound on a reported operation count is
  distinct from showing that every operation was counted. No execution
  deadline, drive response or collision avoidance follows.

## Check the edition

Run these commands from the repository root with Docker Compose.
The first group checks the examples and the recorded Rattle statements.
The figure commands regenerate both themes inside the draft.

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

For the program use x86-64 Linux. The first command fetches the
pinned sources and compiler. The proof script checks the crate list,
builds the proof targets and checks the verdicts. The next command
makes the shared library available to the Python binding. To run
a chapter example, replace the text after `python3 -c` in the sample
command with its Python block in single quotes. The last
two calls exercise that binary.

```sh
tools/fetch_rattle.sh
docker compose run --rm -T rattle .github/rattle_proofs.sh
docker compose run --rm -T rattle sh -c 'cd rattle && bazel --host_jvm_args=-Xmx3g build --local_resources=memory=5000 //motion //ffi:motion_ffi //ffi:motion_shared && install -D -m 755 bazel-bin/ffi/motion_shared ../build/libmotion.so'
docker compose run --rm -T -e PYTHONPATH=python rattle python3 -c 'import motion; print(motion.plan((0,0,0),(15,0,0),3,1,1).sample(4))'
docker compose run --rm -T -e MOTION_LIBRARY=/work/build/libmotion.so py python tests/checks/check_library_limits.py
```

The expected ideal sample is $(6,3,0)$. A successful sample tests one
case. For package replay, negative tests and cache assumptions see
[the reproduction guide](https://github.com/allwinlucious/verified-trajectories/blob/4b67c06d1d17b22f56e6e54e1a6280f6fcb2165c/docs/reproduce.md).

## From a promise to its evidence

The theorem column names a mathematical result or an explicitly
labelled program contract. A mathematical result alone does not
certify the function in the last column.
<!-- check at release: compare the jerk-limited single and group entries with the final contracts and function names. -->

| Promise | Formula | Theorem or contract | Function |
|---|---|---|---|
| A short rest trip forms a triangle. | $T_*=2\sqrt{D/A}$ | [`Position1D.fastest_isLeast`](https://github.com/allwinlucious/verified-trajectories/blob/4b67c06d1d17b22f56e6e54e1a6280f6fcb2165c/lean/Trajectories/Position1D.lean#L206) | `plan` |
| Moving ends can meet on one ramp. | $D_0=(v_0+v_f)T_0/2$ | [`PositionState1D.fastest_isLeast`](https://github.com/allwinlucious/verified-trajectories/blob/4b67c06d1d17b22f56e6e54e1a6280f6fcb2165c/lean/Trajectories/PositionState1D.lean#L277) | `plan` |
| The full rest profile with cruise is fastest. | $T_*=D/V+\tau(V)$ | [`PositionJerk1D.fastest_isLeast`](https://github.com/allwinlucious/verified-trajectories/blob/4b67c06d1d17b22f56e6e54e1a6280f6fcb2165c/lean/Trajectories/PositionJerk1D.lean#L956) | `plan` |
| The gate tie disappears for finite jerk. | $T\ge5$ | [`OneIdea.alone`](https://github.com/allwinlucious/verified-trajectories/blob/4b67c06d1d17b22f56e6e54e1a6280f6fcb2165c/lean/Trajectories/OneIdea.lean) | `plan` |
| Joined ends allow a range of displacements. | $L(T)\le D\le U(T)$ | [`Directional.feasible_iff`](https://github.com/allwinlucious/verified-trajectories/blob/4b67c06d1d17b22f56e6e54e1a6280f6fcb2165c/lean/Trajectories/DirectionalClosed.lean#L136) | `plan_joints` |
| All joints need the same allowed time. | $T_*=\min\bigcap_i\mathcal D_i$ for duration sets $\mathcal D_i$ | [`DirectionalSync.tSync_isLeast_search`](https://github.com/allwinlucious/verified-trajectories/blob/4b67c06d1d17b22f56e6e54e1a6280f6fcb2165c/lean/Trajectories/DirectionalSync.lean#L167) | `plan_joints` |
| Recovery minimizes its first part under the stated restrictions. | $T_r=3/2$ in Chapter 7 | [`Recovery.recoveryTime_isLeast`](https://github.com/allwinlucious/verified-trajectories/blob/4b67c06d1d17b22f56e6e54e1a6280f6fcb2165c/lean/Trajectories/RecoveryCases.lean#L703) | `plan`, `recovery` |
| A counted rival limits lateness. | $T\le s+2^{-38}s+2^{-40}$ | [`NoLater` contract](https://github.com/allwinlucious/verified-trajectories/blob/4b67c06d1d17b22f56e6e54e1a6280f6fcb2165c/rattle/fast/specs/Clause.antt) | `plan` |
| A sample rounds towards zero. | $p=t^3/6$ on the first ramp | [`sample: exact` contract](https://github.com/allwinlucious/verified-trajectories/blob/4b67c06d1d17b22f56e6e54e1a6280f6fcb2165c/rattle/motion/src/sample.rt#L1124) | `sample` |
| Unchanged input keeps the plan. | $t=nh$ for constant period | [`from-the-plan`](https://github.com/allwinlucious/verified-trajectories/blob/4b67c06d1d17b22f56e6e54e1a6280f6fcb2165c/rattle/joint_loop/proofs/Passed.antt) | `Controller.update` |
| Braking from a steady velocity reaches rest. | $T_*=\tau(3)$ in Chapter 9 | [`Brake.optimal_stop`](https://github.com/allwinlucious/verified-trajectories/blob/4b67c06d1d17b22f56e6e54e1a6280f6fcb2165c/lean/Trajectories/Brake.lean#L259) | `stop` |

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
2. The target velocity exceeds 3 m/s. Even unlimited time cannot make
   a velocity of 4 comply at arrival. A failed search on valid input
   would be a different claim.

---

[One control cycle at a time](09-one-control-cycle-at-a-time.md) · [Contents](Home.md)
