# Spec: one library with an online control loop

A program drives a joint by asking, once per control cycle, where the joint should be next. This spec covers
ROADMAP: control-loop library. One library that validates the input, plans a motion, samples it at any time, replans when the
input changes, and reports errors instead of returning a wrong motion. It is stated for one axis. Many axes are
[many-axes-modes.md](many-axes-modes.md) and, online, [many-axes-loop.md](many-axes-loop.md); limits that differ by direction, states outside the limits and duration
settings are [limits-and-durations.md](limits-and-durations.md).

**Status:** a first version is built: planning, sampling and the duration, for one joint, and several joints from
rest to rest ([`rattle/motion`](../rattle/motion/); *The first version* below), the reason of a refusal, the jerk at a
time and each joint's own shortest time (*Reasons, jerk and own times* below), and the controller with a protective stop, for one joint
([`rattle/controller`](../rattle/controller/); *The controller* below). Position extrema and the first time at a position are
part of the library for a motion of one joint and for a joint among several, as are the first time at a speed and the phases
([`rattle/queries`](../rattle/queries/); *Questions about a planned motion* and the sections after it). The rest of this spec
(`validate_input`) is not built. One joint and joints that arrive together have limits per direction ([*Limits for each direction*](#limits-for-each-direction)). Joints also start outside their limits: [start-outside.md](start-outside.md) has the rules (`rattle/outside`, `rattle/outside_joints`). **The first version differs from this spec** (details under *Known
differences*): jerk-limited position control refuses some inputs that have a motion; a state within `τ` past a limit
raises that limit on both sides; the controller replans from the numbers it is given, not from an exact stored state;
and `sample(duration)` can be the state a moment before the end. That
the sampled motion stays within the limits and ends on the target is proved (*What is proved* below). *Proof
obligations* lists what must be proved, *Open questions* what is not decided. Statements about the existing solvers
refer to their own specs.

## The first version

`plan(input)` returns a trajectory or an error, `sample(trajectory, t)` a state, `duration(trajectory)` the
motion's time. `plan_axes` plans several joints from rest to rest (*Several joints* below). From Rust they are in the crate `motion`, from C in [`include/motion.h`](../include/motion.h), from
Python in [`python/motion`](../python/motion/).

**Which solver answers.** `plan` takes the first row that applies. The rows marked * need `pf − p0` to be a
binary64 number; otherwise the input goes to the next row that applies.

| Control | `j_max` | Input | Solver |
|---|---|---|---|
| velocity | `+∞` | any | `velocity` |
| velocity | finite | `a0 = af = 0` | `position`, between two velocities |
| velocity | finite | any | `velocity_state` |
| position | `+∞` | `v0 = vf = af = 0`, and `pf = p0` or `\|pf − p0\| ≥ 2⁻⁷⁴` * | `position` |
| position | `+∞` | any | `velocity_state`, over the displacement |
| position | finite | `v0 = a0 = vf = af = 0` * | `position_jerk` |
| position | finite | any | `position_jerk_general` |

Until 2026-12-26 a solver of its own, `position_jerk_state`, answered a move under a jerk limit with `a0 = af = 0`, a speed at an end and `pf − p0` a binary64
number. `position_jerk_general` covers those moves and is faster on them: 3.7 µs a call against 7.8 on 20,046 generated cases, end to end on
one x86-64 machine. So that solver was removed ([what changed](position-jerk-state-1dof.md#who-answers-it)). For these moves the promised end error grew from
`2⁻⁴⁹` to `2⁻⁴³` of the speed limit times the duration, and the allowed excess over the speed limit from a relative `2⁻⁵¹` to `2⁻⁴³`. In return the acceleration keeps
to its limit exactly, and a move is no longer refused for a least time just below `7000 s`. These hold for the limits that the solver is given. The time is the least one within the same relative `2⁻⁵²`;
the absolute part of that bound went from `4·2⁻¹⁰⁷⁴ s` to `2⁻¹⁰⁷⁴ / j_max`, which is larger for `j_max` below 1/4 and still below `5·10⁻³¹⁸ s`.

**What is proved** (the contracts in [`rattle/motion/specs`](../rattle/motion/specs/Lib.antt)):

- `plan` answers as the solver of its row does, under that solver's own contract: the trajectory holds that
  solver's phases, and an error is that solver's error or a broken input rule. No input makes it panic or hang.
  An error is tied to the input that the row covers, so that refusing a valid move is not an answer the contract
  allows (rules added 2026-12-24, each closing a way to satisfy the contract with a refusal):
  - The rows marked * are stated over a move `m` with `pf − p0 = ±m` exactly. `m` is a **finite** binary64 number,
    and for the two rest-to-rest rows it is the **size** of the move, with a clear sign bit. Without that, the
    negative size with the other direction was also "the move", and so was the word of `∞` for the move between
    `−2¹⁰²³` and `2¹⁰²³` (the exact arithmetic reads it as `2¹⁰²⁴`); a solver refuses both.
  - An error of the row between two velocities holds only for an input with `a0 = af = 0`, and its duration error only from a
    finite `p0`. Without that, that solver's refusal, which does not look at the accelerations, also stood for inputs
    of the `velocity_state` row.
  - The `position` row states that its profile takes the least time over the real motions, within `position`'s
    accuracy, and `0 s` over no distance ([position-1dof.md](position-1dof.md), `Between`). Without that, a profile of
    any duration up to `7000 s` was an answer.
  - The `position` row leaves out moves between 0 and `2⁻⁷⁴` (`5.3e-23`). `velocity_state` answers them, whose time is within a relative `2⁻⁵²` of the
    least one; `position` promises `8·2⁻⁵²`, and for `6.753187794523055e-182` under `a_max = 17.455372927162628` it misses by `1.43·2⁻⁵²`. Its answer to a request of its
    program (`run_case`) could also leave out all of such a move. Until 2026-12-24 `plan` asked `position` for them too, so it had to
    allow an end `2⁻⁶⁴` off the target for every move, and a wrong `plan` that did not begin a move of `2⁻⁶⁵` met the
    contract ([`tests/attacks/routes`](../tests/attacks/routes/src/lib.rt)).
- `sample` returns the exact state of the trajectory's phases at `t`, each value rounded toward zero, or an error
  only for a `t` that is negative or not finite, words that are not a trajectory, or a value too large for
  binary64. `duration` returns the exact sum of the phase lengths, rounded toward zero, or an error for words that
  are not a trajectory or a sum too large for binary64. Words are **not a trajectory** when one of the thirteen is
  `∞` or NaN, the row is not one of the seven, `flip` is not 0 or 1, the jerk `j` is not positive, or a phase takes a
  negative time (`specs.Proper`, `specs.Scale`). `jerk` and every other function that reads a trajectory refuses the same words.
  A negative phase is refused because the questions about a motion have no answer for one, and its duration could be negative.
  Every trajectory that `plan` returns is one (part of `specs.Safe`). Since 2026-12-24 `specs.Safe` also says that no phase
  of it takes a negative time and that it takes at most `7001 s`: other crates need both, and only the proofs had them. Until 2026-12-24 only the jerk was checked:
  the exact arithmetic reads the word of `∞` as `2¹⁰²⁴` and a NaN as more, and a row past 6 as row 6, so forged
  words got made-up finite answers, for example a duration of `1.0` for `j = w1 = ∞`.
  How it is computed (2026-12-24, for speed; the contract is unchanged): `sample` first computes with 128-bit
  enclosures and looks for each rounded value from a floating-point guess. Where a comparison between enclosures is
  not known, it computes with the exact numbers as before. Both ways are proved to return the one state above
  (`specs.Sampled`), so which of them answered, and how good the guess was, changes the time and never the answer.
  The recorded statement of `motion` names the new functions; no `requires`, `ensures` or spec of the others changed.
  Since 2026-12-25 `duration`, `sample_cycle` and `ended` compute the same way, enclosures first, and the exact
  numbers of all four are in buffers of fixed size, so none of them asks for memory. Again no published clause
  changed, and the answers are the same bit for bit on every case of the tests
  ([what is proved and measured](determinism-and-running-time.md#a-following-cycle)).

- **The motion itself** (`ensures safe` on `plan`, `specs.Safe`). For every trajectory that `plan` returns:

  | What | Bound | Where it holds |
  |---|---|---|
  | `|a|` | `≤ a_max (1 + 2·10⁻¹²)` | every `t ≥ 0`, exact state and samples |
  | `|v|`, position control | `≤ v_max (1 + 2·10⁻¹²)` | every `t` up to the end, and every `t` if `af = 0`; exact state and samples |
  | change of `a`, finite `j_max` | `|a(t) − a(s)| ≤ j_max (1 + 10⁻¹²) (t − s)`, and without the `10⁻¹²` where [no limit was raised](#a-start-that-misses-a-limit-by-its-rounding) | exact state, `s ≤ t <` end |
  | state where the phases end | within the solver's tolerance of the target (table below) | the end |
  | state after the end, at `τ` past it | `a = af`, `v = vf + af τ`; in position control `p = pf + vf τ + af τ²/2` | `t > 0`, exact state |
  | samples after the end | `a = af`; if `af = 0`, `v = vf`; if also `vf = 0`, in position control, `p = pf` | `t > 0` |

  A sample is the exact state rounded toward zero, so it keeps every bound on a magnitude as it is. Each solver's own
  guarantee is carried over to motion's reading of its phases, so that for its row the sharper figure also holds
  (`specs.Keeps`). `V` and `A` are the velocity and acceleration limits that the solver was given: the input's, or
  settled or relaxed ones at most `1.2·10⁻¹²` above; `T` is the duration.

  | Solver | `|a|`, `|v|` | at the end: `a`, `v`, `p` off the target by at most |
  |---|---|---|
  | `velocity` | `a_max` | `a`: see below; `v`: `2⁻⁵¹ |vf − v0| + 2⁻¹⁰⁷⁴ a_max` |
  | `position`, between two velocities | `a_max (1 + 2⁻⁵⁰)` | `a`: 0; `v`: `2⁻⁴⁹ |vf − v0|` |
  | `velocity_state`, over the velocity change | `A (1 + 2⁻⁵¹)` | `a`: `2⁻⁵¹ A`; `v`: `4·2⁻⁵² A T + 8·2⁻¹⁰⁷⁴ max(1, A)` |
  | `position` | `a_max`, `v_max (1 + 10·2⁻⁵³)` | `v`: 0; `p`: under `12·2⁻⁵³ |pf − p0|`, and 0 for `pf = p0` |
  | `velocity_state`, over the displacement | `a_max`, `V (1 + 2⁻⁵¹)` | `v`: `2⁻⁵¹ V`; `p`: `4·2⁻⁵² V T + 8·2⁻¹⁰⁷⁴ max(1, V)` |
  | `position_jerk` | `a_max (1 + 5·2⁻⁵³)`, `v_max (1 + 5·2⁻⁵³)` | `a`, `v`: 0; `p`: `8·2⁻⁵³ |pf − p0|` |
  | `position_jerk_general` | `A`, `V (1 + 2⁻⁴³)` | `a`: 0; `v`: `2⁻⁴³ V`; `p`: `2⁻⁴³ V (T + 2⁻¹⁰²² / j_max)` |

  Three of these bounds are relative to a limit, so for a small move they alone would also permit a motion that never
  begins. The same rows are therefore bounded by the motion's own size as well. `s` is any number that `|a|`
  (for `velocity_state` over the velocity change) or `|v|` (for the others) does not pass where two phases meet, nor at the target; `η = 2⁻¹⁰⁷⁴`.

  | Solver | at the end, next to the motion's own size |
  |---|---|
  | `velocity_state`, over the velocity change | `a`: `2·2⁻⁵² s + η j_max`; `v`: `8·2⁻⁵² s T + 8η (s + j_max (T + 1))` |
  | `velocity_state`, over the displacement | `v`: `2·2⁻⁵² s + η a_max`; `p`: `8·2⁻⁵² s T + 8η (s + a_max (T + 1))` |
  | `position_jerk_general` | `v`: `2⁻⁴³ q`; `p`: `2⁻⁴³ q (T + 2⁻¹⁰²² / j_max)`, with `q` the sum of the speeds of its row (`own-pace`), from rest to rest twice the top speed |

  The solvers of these three rows may answer for the displacement of the direct motion, `e` (`position_jerk_general` also of the last motion before a pause, the first one after it, and the furthest of its duration),
  instead of the asked one, `d`, where the
  least time jumps between the two ([position-state-1dof.md](position-state-1dof.md#near-a-jump-of-t)). The two tables say
  what that means for the end. The first holds for the asked target in every case: `e` lies within its tolerance. The
  second is measured from the start plus the displacement that counts (for `velocity_state` the change of velocity),
  which is `d`, or `e` across such a jump, at most `2⁻⁴⁹ (|p0| + |pf|)` and at most `2⁻¹⁰ |d|` from `d` (`Counts`). So the
  own size still bounds the end of a small move, and a motion that does not begin is refused at a jump too. `Planned`
  hands on all of what makes `e` count, from each solver's `WordsAt`: there the words themselves, the least time and the
  end are all those for one displacement. The bound was first stated for the asked target alone (#85). There it is false at
  a jump: the end is a rounding error of the two positions away, however small the motion's own speeds are.

  With `j_max = +∞` the acceleration is not part of the state that the motion ends in: `af` must be `0`, and it is
  what is held from the end on.

**Several joints that move.** Rust's and C's `plan_axes` stay what they are, a small fast function between two points at rest, and the function for any other states is `plan_joints`
([many-axes-modes.md](many-axes-modes.md#the-first-version)). Python's `plan_axes` takes a state in the place of a position. With one or more of them it is a call of `plan_joints`, with all joints `Time` or all `Line`, so there is nothing new
to prove and no second C function for the same answer.

**Several joints** (`plan_axes`, in [`rattle/motion/src/axes.rt`](../rattle/motion/src/axes.rt); any
number of joints). Each joint has a start and a target, rests at both, and has a finite `j_max`. Its distance `d` is the IEEE 754
difference `target − start` in binary64, and it is used only if an exact comparison shows it within `2⁻⁵¹ |d|` of the
exact difference. The profiles are those of [multi-axis-rest.md](multi-axis-rest.md) for these distances: each joint its
own way, or all on a straight line. Each profile is returned as the trajectory of one joint, for the same `sample` and
`duration`. Errors are those of that spec, and `ErrorInvalidInput` for a position that is not finite or a distance that
fails the comparison. Proved (`specs.Axes.Planned`): the answer is the one for these distances, and for every joint and
every `t ≥ 0`, exact state and samples, `|a| ≤ a_max (1 + 5·2⁻⁵³)` and `|v| ≤ v_max (1 + 5·2⁻⁵³)`; `|a(t) − a(s)| ≤
j_max (t − s)` before the end; the phases end at rest, under `1.2·10⁻⁸ + 2⁻⁴⁷ D` from the target, where `D` is the
longest `|d|`, and under `24·2⁻⁵³ |d| + 2⁻¹⁰³⁴` from it for its own `d`, so that no joint is left standing however short
its move is; a joint takes 0 s only if its `|d|` is at most `2⁻¹⁰³³`, where the least jerk of a long move can round to 0
(its profile in [multi-axis-rest.md](multi-axis-rest.md) then still has phases, with jerk 0); and after the end the
samples are the target, at rest. `sample` and `duration` accept the words of every returned trajectory. The least time
is proved for the rounded distances, not for the exact ones. The C function takes the joints and the place for the answer as arrays with their lengths. It refuses lengths that differ and a
`line` other than 0 and 1; otherwise it gives this answer, one trajectory for each joint (`AxesCall`, in [`rattle/ffi/specs`](../rattle/ffi/specs/Axes.antt)).

**What is not proved yet:**

- Guarantee 1 asks each solver to add only about `10⁻¹⁵` past the limit it was given. The allowances are those of the
  table: `position_jerk_general`'s `2⁻⁴³` (about `10⁻¹³`) is wider. For all rows together the relaxed limit and the
  room `τ` are stated as `2·10⁻¹²`. Nothing bounds the position: there are no position limits.
- Guarantee 2: that position and velocity are continuous before the end has no theorem of its own. The exact state is
  the integral of the phases, which is how the specs define it.
- Guarantee 6: a sample is stated as the exact state rounded toward zero, not as a figure `β`. So two samples can
  differ by more than `j_max` times their distance in time, by the rounding of each.
- The tests ([`tests/check_library.py`](../tests/check_library.py)) still sample each planned motion at 97 times and
  check the limits, continuity, the end state and the duration.

**Known differences** from the rules below, in this version:

- **Refusals in jerk-limited position control.** A state or target whose settled speed is past the limit (after the
  `τ` tolerance for the current state) is `ErrorInvalidInput`, also for displacements where a motion exists. The
  rows' solvers accept only states from which every displacement can be reached.
- **Effective limits.** The solvers take one bound per quantity, so a state within `τ` past a limit raises it on
  both sides, not only its own. The raised speed limit is the settled speed rounded **up** to binary64.
- **Top of the range.** The raised limit, the settled speed included, must itself be below `1e9`. So a limit within
  `τ` of `1e9`, with a state that raises it to `1e9` or more, is `ErrorInvalidInput`, although the rules below accept it.
- **Target tolerance at a jump of `T*`.** Where the exact displacement or velocity change `d` lies past the direct ramp and so
  needs a detour, the three moving-state solvers may answer for the ramp's own displacement `e`, rounded to a binary64 number. Then `|e − d|` is at most the
  solver's end tolerance (table above), at most `2⁻⁴⁹ (|p0| + |pf|)` (velocity control: of the velocities), a rounding error of the two ends, and
  at most `2⁻¹⁰ |d|`, and the least time jumps there by at least `2⁻¹⁰` of the duration. The motion is never slower than the exact answer:
  *Near a jump* in their specs. Everywhere else the answer is the one for `d`.
- **No stored state.** `plan` reads the numbers as given. Passing a rounded sample back as the new state can plan a
  different motion, and doing so in every cycle may never reach a moving target. The controller below avoids that while the
  input is unchanged, by not planning. A caller without it that plans again in every cycle calls `replan`
  ([Planning again in every cycle](#planning-again-in-every-cycle)), which keeps the rest of the motion it has.
- **Not there:** `validate_input`,
  `t_min`, discretization, and a common duration of several axes that already move, have to arrive moving or are
  controlled by velocity. The modes of several axes that are there are in
  [many-axes-modes.md](many-axes-modes.md#the-first-version). The error of `plan` itself says only which of the two kinds it
  is; `check` gives the reason (*Reasons, jerk and own times* below). `extrema` and the first time at a position are in
  `rattle/queries` only (*Questions about a planned motion*).
- **Time after `T`:** `duration` is rounded toward zero, so `sample(duration)` can be the state a moment before `T`.

## Reasons, jerk and own times

Three small functions beside `plan`, `sample` and `plan_axes`. They change none of the others and no C struct.

**The reason of a refusal.** `check(input)` answers nothing where `plan` accepts the input, and otherwise the first rule
of this table that the input breaks, with the value concerned. `check_axes(axes)` does the same for `plan_axes`: the
first joint that breaks a rule, and the first rule that it breaks. The numbers are those of the C interface.

| | Rule | `plan` | `plan_axes`, for each joint |
|---|---|---|---|
| 1 | control | (C only) `control` is 0 or 1 | |
| 2 | line | | (C only) `line` is 0 or 1 |
| 3 | joints | | there is at least one joint |
| 4 | speed limit | position control: `v_max` in `[1e-6, 1e9)`, or 0 or `+∞` | `v_max` in `[1e-6, 1e9)` |
| 5 | acceleration limit | `a_max` in `[1e-6, 1e9)`, or 0 or `+∞` | `a_max` in `[1e-6, 1e9)` |
| 6 | jerk limit | `j_max` in `[1e-6, 1e9)`, or 0 or `+∞` | `j_max` in `[1e-6, 1e9)` |
| 7 | current position | `p0` finite | `start` finite |
| 8 | current velocity | `v0` finite | |
| 9 | current acceleration | finite `j_max`: `a0` finite | |
| 10 | target position | position control: `pf` finite | `target` finite |
| 11 | target velocity | `vf` finite | |
| 12 | target acceleration | `af` finite | |
| 13 | distance | | `target − start` in binary64 is within `2⁻⁵¹` of its size of the exact difference |
| 14 | target not held | `j_max = +∞`: `af = 0` | |
| 15 | target velocity past the limit | position control: `|vf| ≤ v_max` | |
| 16 | target acceleration past the limit | finite `j_max`: `|af| ≤ a_max` | |
| 17 | current velocity past the limit | position control: `|v0|` at most a relative `10⁻¹²` past `v_max`, and below `1e9` | |
| 18 | current acceleration past the limit | finite `j_max`: `|a0|` within the limit that applies to it | |
| 19 | no stop | position control, finite `j_max`: `|v0 + a0|a0|/(2 j_max)|` within the limit that applies to it | |
| 20 | target cannot be reached | position control, finite `j_max`: `|vf − af|af|/(2 j_max)|` within that same limit | |

- *The limit that applies* is the one that `plan` passes to its solver. It is the given one, or for a current value past
  it by at most a relative `10⁻¹²` that value itself. Under a jerk limit the speed limit is raised in the same way to the
  speed `|v0 + a0|a0|/(2 j_max)|` that is left when `a0` is taken away. It has to stay below `1e9`: rule 17 says so of
  `|v0|`, rule 18 of `|a0|` and rule 19 of the speed that is left. Rule 17 looks at `|v0|` alone, as `plan` does: one that
  is past `v_max` by more is refused even if the speed that is left is not.
- Rule 19 says that no stop is possible within the limits: the speed that is left when `a0` is taken away at `j_max` is
  already past the limit. Rule 20 is its mirror in time.
- *The value concerned* is the field that the rule is about (`v0` for rule 19, `vf` for rule 20), the binary64
  `target − start` for rule 13, and 0 for rules 1 to 3.
- *Next to an infinite or a zero limit* (since 2026-12-25; before, rules 4 and 5 refused it): with a zero limit rules 15 to 20 are not asked, because
  a state past a limit is then the error `NoMotion` and not an invalid input. An infinite limit is never past. See
  [unlimited-and-zero-limits.md](unlimited-and-zero-limits.md#in-the-library).
- Rule 13 is broken by finite numbers only if their difference is too large for binary64.
- The order puts the limits first, then what is not a number, then what is past a limit, so that a reason never rests on
  a number that is itself refused.

Proved, as clauses of `check` and `check_axes`: the rule given is broken and every one before it holds; nothing is given
only if all hold; and **a reason is given exactly when `plan` (or `plan_axes`) answers `ErrorInvalidInput`**, for every
answer that the contract of `plan` (`plan_axes`) admits. A motion longer than 7000 s has no reason: it is not invalid.
This is not `validate_input` below, which checks the limits strictly and says nothing about `plan`.

**The jerk at a time.** `jerk(trajectory, t)` is the jerk of the motion of the trajectory from `t` on. *At a switch it is
the jerk of the phase that begins there.* From the end of the motion on it is 0. Without a jerk limit the acceleration
jumps at the switches, and the jerk is 0 at every time. **Where the acceleration or the speed jumps the jerk would be infinite: the answer is
the jerk right after the jump, which without a jerk limit is 0.** Reason: an infinity would hold at one instant only, and a drive that takes
the number as a feedforward could not follow it. The answer is exact: `0`, `j` or `−j` for the jerk `j` of the
trajectory. The function refuses what `sample` refuses, except a state too large for binary64, which it does not compute.

Proved: from `t` on, for some time that is not 0, the exact acceleration is that at `t` plus the jerk times the time
since. At `t = 0` of a motion that takes no time `sample` gives the current state, and right after it the target. There the
acceleration can jump, which is no rate, and the jerk is 0. This leaves one value at each `t`, and it is a finite word.
Before the end its size is within every jerk limit that the motion keeps to. That is `j_max` with no tolerance, or where a
[raise](#a-start-that-misses-a-limit-by-its-rounding) saves a detour the raised one, at most `j_max (1 + 10⁻¹²)`. From
the end on it is 0, for a motion of `plan` that takes no time from `t = 0` on.

**The jerk of a joint of a group.** A joint that shares the duration of its group (`Shared`, [group-motion.md](group-motion.md)) has a jerk by the same
definition: that of the motion from `t` on, at a switch that of the phase that begins there, 0 from the end of the motion on, and 0 at every time
without a jerk limit. `jerk(motion, t)` of `joint_modes` answers for a motion of either kind.

- **Its value is a product** of the weights of the two rows, the jerk limit and the scale of a line, divided by the denominator of that scale. This is not a binary64 number
  in general, so the answer is the exact jerk rounded toward zero, as `sample` rounds and as `phases` gives it. For a trajectory of one joint it stays exact.
- **A switch of either row counts.** Between two switches the jerk is constant.
- **It refuses what is not such a motion** and a time that is negative or not finite, nothing else. A jerk too large for binary64 is an infinity with its sign, as in
  `phases`: a control loop that has a state to command must not lose it to a number that is only for information. No planned motion is known to have one, but no theorem bounds the jerk of a joint of a group.
- **Where the speed jumps** (kind 4) the rule is the same: 0 at every time, the jumps at the start and at the end included.
- Proved: right after `t`, for some time that is not 0, the exact acceleration is a line whose slope is the exact jerk. The acceleration at `t` itself is left out, because it can
  jump there; the slope after it is one number at every `t`, also at the start and at the end.

**The jerk in the loops.** The output of both control loops has the jerk of the motion at the time of the commanded state, `count · δ` without rounding, or the exact sum of the cycle times if they have [changed on the way](loop-durations.md#the-cycle-time-can-change): what a drive
with a torque feedforward needs beside the acceleration. It is the jerk from that instant on, so it holds until the next switch of the motion, which can come before
the next cycle. It is the last field, so that every field before it keeps its place.

- It is computed after the state and refuses nothing: where there is a state to command, there is a jerk.
- It takes no memory from the heap.
- When the motion has ended, it is 0. A joint that is off, or a place that no joint uses, has the jerk 0.

**Each joint's own shortest time.** `shortest_times(axes)` gives for each joint the time it would need alone, under its
own limits. Without a line the slowest of them sets the common duration of `plan_axes`, so these say which joint
that is and how much time the others have to spare. It is the duration of `position_jerk`'s fastest move over the
joint's distance, under that solver's contract ([position-jerk-1dof.md](position-jerk-1dof.md)): within `8·2⁻⁵²` of the least time
over the real motions, relative to that least time, and `2⁻¹⁰⁷⁴ s`. The sum of its phases is then rounded toward zero.
It refuses as invalid exactly what `plan_axes` refuses as invalid, and for the duration if some joint alone needs more
than 7000 s.

The time of a joint is not compared with the duration of its trajectory in `plan_axes` by a theorem: that trajectory
may pass the limits by `5·2⁻⁵³`, so it can be shorter by about as much. The tests compare them.

**The duration of a whole group.** `span(motions)` of `joint_modes` answers for the motions of all joints of one plan, of either kind, in one call: when the first
of them ends and when the last one does, and which joints those are. Without it a caller takes the greatest of the numbers that `duration` gives, and
has to know which joints arrive together.

- **The duration of the whole is `last`**: from then on every joint has ended. `first` is the time at which the first joint has.
- **Joints that arrive separately** are the reason for two numbers. `plan_joints` may give them: a joint with the mode "independent", one that waits at its target
  ("time_if_necessary"), and a joint that is off or at its target already, whose motion takes no time. Then `first < last`, and the call does not choose
  one of the two silently. A joint that takes no time counts, so with one `first` is 0.
- **Joints that move as a group** (`Shared`) have one duration, the same number, so for such joints alone `first = last`, also where the speed of some of them jumps or a zero limit keeps
  their acceleration. The joints of a group from rest to rest have a
  trajectory each, whose exact phases can sum to numbers that differ by their rounding. So `first` and `last` can then differ in the last places, though the joints
  arrive together, and a caller who asks whether joints arrived together must not compare them for equality.
- **Exact.** The motions are compared by the exact sums of their phases, not by rounded numbers. Each of the two times is what `duration` gives for that joint: the exact
  one rounded toward zero, or up for a motion with a way back, or the common duration of a group as it is. So `first` can be one step of binary64 more than `last` if a joint with a way back ends
  less than such a step before one without ([start-outside.md](start-outside.md), point 13). Of joints that end at the same exact time the one with the smallest place is named.
- **It refuses** an empty list, as invalid, and a list with a motion that `duration` refuses, with the same error.
- It is a call for the time of planning, not for a control cycle: it compares numbers on the heap. The control loop says itself when all joints have ended.


## Limits for each direction

`v_min` and `a_min` are the limits in the negative direction: `v_min ≤ v ≤ v_max` and `a_min ≤ a ≤ a_max`. `plan`, `replan`, `check`, the stop and the
control loop take them for one joint (since 2026-12-26, issue 113), and `plan_joints` and both control loops for joints that arrive together, with a minimum
duration and with whole cycles (issue 203), in Rust, C, C++ and Python. Reason: an axis with gravity or a one-sided load brakes harder in one direction
than in the other, and one number for both gives away the difference. The problem is that of
[limits-and-durations.md, section 1](limits-and-durations.md#1-different-limits-in-each-direction).

**The input.**

1. The two are the last fields of the limits. **0, of either sign, means the same as the other direction:** `v_min = −v_max`, `a_min = −a_max`. Reason: a
   caller who does not set them, in C a struct whose rest is zero, keeps what it had. A real limit of 0 in one direction is outside the range of the
   solvers, so nothing is lost.
2. A limit *differs* if it is neither 0 nor the negated other one. One that is positive always differs, also next to a negative upper limit: both are
   refused, and only the reason can be another one than without it. `v_min` is not read, compared or checked in velocity control, as `v_max` is not. **Where no limit
   that is read differs, the answer is the one there was, bit for bit** (tested, not proved): the same solver gets the same words, after a few comparisons of words.
3. Where one differs, every limit that is read is in its range: `v_max`, `−v_min`, `a_max`, `−a_min` and `j_max` in `[1e-6, 1e9)`. Anything else is
   `ErrorInvalidInput`, also an infinite or a zero one, and no jerk limit. Reason: the two solvers below take no other limits.
   A positive `v_min` or `a_min`, or a NaN, is refused in the same way.

**Which solver answers.** Position control: [position-jerk-directional-1dof.md](position-jerk-directional-1dof.md), as a trajectory of the row 3. Velocity control:
`fastest_directional` of [velocity-state-1dof.md](velocity-state-1dof.md#limits-per-direction), as one of the row 1. So `sample`, the questions about a motion, its jerk and
its phases read it like any other, and no field of a trajectory changes.

**A current state past a limit by its rounding.**

4. Each limit is raised by itself, to the state that is past it by at most `10⁻¹²` of the **larger** of the two limits; the other one stays. The speed limit is raised
   in the same way to the speed that is left when the acceleration is taken away. Reason for the larger one: a commanded state carries the rounding of the whole
   motion, which goes with its highest speed. With `v_max = 1` and `v_min = −10⁻⁶` a rounding error of 1 is far more than `10⁻¹²` of `v_min`, and a loop that gets a new
   target on the way back would be refused.
5. A state further out is refused as invalid, by the rules 17 to 19 of `check`. There is no way back into limits that differ yet: [start-outside.md](start-outside.md) has it for
   equal ones. The stop is the exception, see 9.
6. No limit is raised to save a detour ([a start that misses a limit by its rounding](#a-start-that-misses-a-limit-by-its-rounding)): there is one solve. The rule of the
   solver itself next to a jump of the least time still holds.

**What it promises** (`Sided`, `Sides-in`, `Within-sides` in [`rattle/motion/specs`](../rattle/motion/specs/Sides.antt)), with `V` and `A` the larger of the two limits of the speed and
of the acceleration:

7. At every time and in every sample `a_min − 2·10⁻¹² A ≤ a ≤ a_max + 2·10⁻¹² A`, and in position control, until the motion ends,
   `v_min − 2·10⁻¹¹ V ≤ v ≤ v_max + 2·10⁻¹¹ V`. The jerk keeps to `j_max`, and from the end on the target is held, as for every plan. Under the limits that apply (4) the
   acceleration has no room at all in position control, and the speed and the end only a `2⁻⁴¹` of the pace of the row, which the bound above rounds up. Both control loops
   command states of such a motion, so the bounds hold for every state that they command (`WaysOn` and `Holds-main` for one joint, `Limited` for each of several).
8. The time is the least one under the limits that apply, as the spec of the solver says it.

**The stop.**

9. From a state from which a stop within all the limits exists, it is `stop_directional`: the fastest one, and its speed keeps to `v_min` and `v_max` exactly. From any other
   state it is the fastest change to rest in velocity control, which does not bound the speed. Every stop has the bound on `a` of point 7. An acceleration past its limit by more than point 4 allows is refused if the
   limits of the acceleration differ, because there is no way back yet. **A refused stop does not stop.**
10. The steps of such a stop are not bounded by a clause ([determinism-and-running-time.md](determinism-and-running-time.md)). Nor is it stated that the contract admits one
    answer only, for a stop of the library, of a control loop or of several joints.

**Why an input is refused.** `check` has the same rules. Where a limit differs: the rules 4 and 5 ask for both limits in their range, and name `v_min` or `a_min` where `v_max` or
`a_max` is in it; rule 6 asks for a finite `j_max`; the rules 15 to 20 compare with the limit on the side of the value.

**Joints that arrive together, a minimum duration and whole cycles.**

11. Every mode of a group takes such joints next to others: [group-motion.md](group-motion.md#limits-that-differ-by-direction) says what they ask of the solvers, and on a line what the
    reference gets. Reason: the axes with gravity that such limits are for move together with others.
12. One joint with a minimum duration or whole cycles is a group of one, as with equal limits, in `plan_joints` and in the loop.
13. Everything that stays refused is in one list, with the reasons: [motion.md, chapter 9](motion.md#what-is-refused-with-limits-per-direction).

## The controller

`controller(cycle)` makes a controller for a cycle time, `update(input)` is one cycle of *The online loop* below, and
`stop(limits)` and `release()` are the protective stop. From Rust they are in the crate `controller` (there the stop
is `protective_stop`), from C in [`include/motion_controller.h`](../include/motion_controller.h), from Python
`motion.Controller`. The controller is plain data that the caller holds. Its calls keep nothing elsewhere and allocate
nothing that outlives them. An `update` that follows a motion asks for no memory at all (since 2026-12-25; tested by
counting the requests, not proved); one that plans, and the stop, still do.

**One cycle.** `update` follows the rules 1 to 3 of *The online loop*: it plans when the input is not the expected one,
counts the cycle, and answers the state at `k δ`, the exact product. The answer is that state, `finished` (whether
`k δ ≥ T`, decided exactly), `new_calculation` and `time` (`k δ` rounded to nearest).

**The protective stop.** `stop(limits)` plans a stop from the last commanded state under the limits given. From then on
`update` follows that stop and **ignores its input**, also one that is not valid, until `release()`. After `release()`
the next `update` plans from the current state of its input, whatever that is. The reasons:

- A stop must not depend on what the program that asked for the motion does next. If its input were still read, an
  unchanged target would start the old motion again, and a NaN in it would end the stop with an error. This holds
  through C and Python too: a null input, one whose `control` has no meaning, or a Python argument of the wrong type
  is an error without a stop. During one it is not even read, so neither a sequence without an end nor an object that
  fails when it is read can hold a stop up. (Changed on 2026-12-24: the C function used to refuse a null or
  meaningless input also during a stop, which then did not go on, and Python used to read its arguments first.)
- It starts from the last commanded state, which the controller knows, so that the stop itself needs no input but the
  limits. The limits are an argument because a stop often may use more than the motion did.
- **Every limit of a stop is checked**, `v_max` too: each must be in `[1e-6, 1e9)`, infinite or zero
  ([unlimited-and-zero-limits.md](unlimited-and-zero-limits.md#in-the-library); until 2026-12-25 only `j_max` could be infinite, and none zero). Velocity control
  does not read `v_max`, so a stop that left it to velocity control accepted a NaN or a negative `v_max`, and then did
  not keep the exact bounds that a stop from a state within the limits has. (Changed on 2026-12-24.)
- Calls on one controller must not overlap, or a stop is lost. How to ask for one from another thread is in
  [many-axes-loop.md](many-axes-loop.md#the-protective-stop).
- Before the first `update` there is no commanded state, so `stop` is `ErrorInvalidInput`. **A refused stop does not
  stop**: the controller goes on as before. The other causes are limits out of range, a stop
  of more than `7e3` s, and an acceleration so far past `a_max` that no way back is planned, about `2³²` times it ([start-outside.md](start-outside.md), points 5 and 9). From any other acceleration past `a_max` it first gets back within it. (Changed on 2026-12-25: that was refused,
  [start-outside.md](start-outside.md).) With infinite or zero limits there are three more: `NoMotion` for an axis that
  cannot come to rest because `a_max` or `j_max` is zero, `Unbounded` for one that moves with neither of the two limited, and `LimitRange` where
  a stop without `a_max` might need 1e9 or more.
- A `stop` during a stop plans again, from the state reached.

**Which stop.** From a state within the limits (`|v| ≤ v_max`, `|a| ≤ a_max`, `|v + a|a|/(2 j_max)| ≤ v_max`, all
limits finite) it is the least-time stop of [brake-1dof.md](brake-1dof.md). From any other state, and without a jerk
limit, it is the fastest change to `v = 0, a = 0` in velocity control, which does not bound the speed. An axis that is
still speeding up then passes `v_max` on any stop: its speed peaks at `|v| + a²/(2 j_max)` at least. The last condition
holds with equality on the way into a cruise at `v_max`, so there rounding decides which of the two answers. On the
way out of one the axis slows down already, and the least-time stop answers. (Until 2026-12-24 the condition was
`a² ≤ 2 j_max (v_max − |v|)`, which left those states to velocity control.) The position where the axis comes to rest is a result, not a target. The same stop is there without a
controller: `motion::stop::stop`, `motion_stop`, `motion.stop`.

**What is proved** (the contracts in [`rattle/controller/specs`](../rattle/controller/specs/Lib.antt)). No input and no
memory of a controller, whatever values it holds, makes a call panic or hang. In C that memory must be initialized, as
[the header](../include/motion_controller.h) says: reading uninitialized memory is undefined, and no proof covers it. A
controller of zero bytes is refused by `update` and `stop`.

- **When it plans** (`specs.Updated`). `update` plans exactly when the controller has commanded nothing yet, was
  released, or gets an input that differs from the expected one in a field that is not ignored. Else, and always
  during a stop, it follows the motion it holds. A plan is one of `plan`, under all of its contract.
- **What it answers** (`specs.Followed`). The state at the exact time `k δ`, each value rounded toward zero;
  `finished` exactly when `k δ ≥ T`; `new_calculation` exactly when it planned; `time` is `k δ` rounded to nearest;
  `jerk` is that of the motion from the exact time `k δ` on ([the jerk in the loops](#reasons-jerk-and-own-times)).
- **Errors change nothing** (`specs.Updated`, `specs.Stopped`): the controller is then equal to what it was.
- **Limits** (`specs.Sound`, `specs.Bounded`). A controller from `controller(cycle)` holds only motions that keep to
  what `plan` promises for its input, whatever calls are made, and each commanded state keeps every bound on `|a|` and
  `|v|` that its motion keeps: with *The motion itself* above, `a_max (1 + 2·10⁻¹²)`, and `v_max (1 + 2·10⁻¹²)` in
  position control until the motion ends. For a motion that starts outside the limits this holds from the end of the way back on, and before it what
  [start-outside.md](start-outside.md) says.
- **The end** (`specs.Arrives`). When `finished` is true the commanded acceleration is `af`; if `af = 0` the velocity
  is `vf`; if also `vf = 0`, in position control, the position is `pf`. After a stop these are zero acceleration and
  zero velocity. Left out is one cycle of a motion with a way back: the one that hits the end of the way back exactly (`Past`). If the main part takes no
  time `finished` is true there, and the state can miss the target by a rounding ([start-outside.md](start-outside.md), point 9).
- **The stop** (`Stops` and `Halts` in [`rattle/motion/specs/Stop.antt`](../rattle/motion/specs/Stop.antt)). From a
  state within the limits, `|a| ≤ a_max` and `|v| ≤ v_max` hold exactly, with no room, at every time and in every
  sample; the change of `a` keeps `j_max` until the end; the stop is the shortest that the limits allow, up to the
  rounding stated in [brake-1dof.md](brake-1dof.md); it takes at most `v_max/a_max + 2 a_max/j_max`; and where its
  phases end, `|a| ≤ 22·2⁻⁵³ a_max + 2⁻¹⁰⁷³ max(1, a_max)` and `|v| ≤ 75·2⁻⁵³ v_max + 2⁻¹⁰⁷³ max(1, v_max)`. The same
  errors are also bounded by the stop itself, so that a slow axis next to a high limit is braked too:
  `|a| ≤ 12·2⁻⁵³ (|a0| + |a1|) + 2⁻¹⁰⁷³ j_max` with `a1` the acceleration after the first phase, and
  `|v| ≤ 75·2⁻⁵³ (|v0| + a0²/(2 j_max)) + 2⁻¹⁰⁷³`; and the stop ramps at the full `j_max`, holds, and ramps back at full
  `j_max`, unless it takes no time. From then on the samples read exactly zero for both. From another state it keeps what `plan` promises in velocity control. For every state that is not outside the limits, also where these are refused, there is one stop, bit for bit
  ([which solver answers](determinism-and-running-time.md#stops)). From a state outside them the contract leaves a rounding open ([start-outside.md](start-outside.md), point 9).
- **The loop without new input** (`specs.Loop`, `specs.One-motion`, proof obligation 3 below). Take any number of calls
  that each answer, of which the first plans and every later one gets the input that the controller expects. Then there
  is one plan for the first input, and the answers are its samples at `δ, 2δ, 3δ, …`, with `finished` exactly from the
  first `k δ ≥ T` on and `new_calculation` only in the first call. This follows from the contract of `update` alone.
- **Passing the state back is enough** (`specs.Passed-back`). If each input is the one before with the commanded state as
  its current state, and no compared number of the first is a NaN, then every later input is the one expected, so the
  previous point applies.
- **The C functions** (`InitCall`, `UpdateCall`, `StopCall`, `ReleaseCall` and `HaltCall` in
  [`rattle/ffi/specs/Online.antt`](../rattle/ffi/specs/Online.antt)) give these answers for the controller that the
  caller's memory stands for. Memory whose mode or control has no meaning is `ErrorInvalidInput` and stays as it was. So is
  a null or meaningless input, except during a stop, where the answer is the one that every input gets. A trajectory
  in it that is not one (see `sample` above) is refused by the first `update` that would follow it.

**What is not proved:** anything across a replan, for example that the commanded position has no jump larger than a
cycle allows; that the position stays anywhere during a stop; and that the caller commands what it is given, every
cycle.

**Differences from the rules below, in this version:**

- **Where a replan starts.** It starts from the numbers in the input, not from an exact stored state, and there is no
  *rest of the old trajectory*: a target or a limit changed late in a motion can be refused, or take a detour, where
  that rule would keep the old motion. The old motion then goes on if the old input is passed again.
- **Result codes** are those of `motion.h` (0, 1, 2), with `finished` as its own flag, not `Working`, `Finished`,
  `−100` and `−101`.
- **The count ends** at `2^53` cycles without a plan (285 years at 1 µs); then `update` is `ErrorInvalidInput`. Every
  count up to there is a binary64 number, which `time` needs.
- **A minimum duration, durations in whole cycles and a change of the cycle time** are in [loop-durations.md](loop-durations.md). `time` in this file is for a cycle
  time that never changed.
- The same loop for several joints is [many-axes-loop.md](many-axes-loop.md).

## The input

| Field | Meaning |
|---|---|
| `control` | `position` or `velocity` |
| `p0, v0, a0` | current position, velocity, acceleration |
| `pf, vf, af` | target position, velocity, acceleration |
| `v_max, a_max` | positive limits on `|v|` and `|a|` |
| `j_max` | positive limit on `|jerk|`, or `+∞` for none |

Velocity control ignores `p0` as a constraint (it is only where the sampled position starts; it has no range bound
beyond being finite), and ignores `pf`, `v_max` and (limits-and-durations.md) `v_min`. Its target is `(vf, af)`; in
position control the target is `(pf, vf, af)`.

With `j_max = +∞` the acceleration may jump. It is then not part of the state: `a0` is ignored, so the sampled
acceleration can be passed back as it is, and `af` must be `0`.

**Ignored fields** (`pf`, `v_max` and `v_min` in velocity control, `a0` when `j_max = +∞`) are not validated and not compared.

## The problem

A **motion** of duration `T ≥ 0` is an acceleration `a` on `[0, T]` with `v(t) = v0 + ∫₀ᵗ a` and
`p(t) = p0 + ∫₀ᵗ v`, such that

- `|a(t)| ≤ a_max`; for finite `j_max` also `a(0) = a0`, `a(T) = af` and `|a(t) − a(s)| ≤ j_max |t − s|`;
- `v(T) = vf`;
- in position control also `|v(t)| ≤ v_max` for every `t`, and `p(T) = pf`.

The answer is a motion of the least duration `T*`. Each combination is an existing one-axis problem:

| Control | `j_max` | States | Spec |
|---|---|---|---|
| velocity | `+∞` | any `v0, vf` | [velocity-1dof.md](velocity-1dof.md), with `a_min = −a_max` |
| velocity | finite | any | [velocity-state-1dof.md](velocity-state-1dof.md) |
| position | `+∞` | any `v0, vf` | [position-state-1dof.md](position-state-1dof.md) |
| position | finite | any | [position-jerk-general-1dof.md](position-jerk-general-1dof.md) (`position_jerk_general`) |

The library has no other notion of a correct motion. Where a special case has its own verified solver (rest to
rest, zero boundary accelerations), the library may use it, provided the guarantees below hold.

The displacement is the **exact** difference `pf − p0`, not its rounded value. `T*` can jump when `D` crosses
a shape boundary (see the position specs), so solving for `fl(pf − p0)` can answer a different question.

## The trajectory

A successful calculation returns a **trajectory**: the initial state, the duration `T`, and a finite list of
phases. For finite `j_max` a phase is `(d, j)`: hold jerk `j` for time `d`. For `j_max = +∞` it is `(d, u)`:
hold acceleration `u` for time `d`. Over the reals this determines `p, v, a` at every `t` in `[0, T]`, exactly, by
integrating phase by phase. That real function is **the motion of the trajectory**; every guarantee is about it or
about its distance to the returned floating-point samples.

`T = Σ d`, summed over the reals.

## Sampling at any time

`sample(trajectory, t)` accepts a finite `t ≥ 0` and returns `(p, v, a)`. A real value is **finite in binary64**
when its round-to-nearest, ties-to-even binary64 value is finite, namely its magnitude is
`< 2^1024 − 2^970`; at or above that IEEE overflow threshold it rounds to infinity. If any component of the exact
state at `t` is not finite in binary64 (for example, the constant-acceleration continuation after `T` overflows),
it returns `ErrorInvalidInput` instead.

- At `t = 0`: the current planning state `x` as it was given (with `j_max = +∞`, `p0, v0` and the acceleration of
  the first phase of positive length, or `0` if there is none), even when `T = 0`. When `x` is an exact stored
  state not representable in binary64, the returned triple is rounded within `(β_p, β_v, β_a)`; a binary64 input
  state is returned exactly.
- For `0 < t < T`: the motion of the trajectory at `t`, within an error bound (guarantee 6). With `j_max = +∞`, the
  acceleration at a boundary between phases is that of the first phase of positive length at or after the boundary;
  zero-duration phases are skipped. A joint of a group follows the same two rules ([group-motion.md](group-motion.md#what-is-promised)).
- For `t > 0` and `t ≥ T`: the **exact target state** at `T`, continued at constant acceleration with `s = t − T`:
  `a = af` (`0` when `j_max = +∞`), `v = vf + af s`, and `p = pf + vf s + af s²/2` in position control, or
  `p = p_end + vf s + af s²/2` in velocity control, where `p_end` is the exact position of the motion at `T`. So a
  finished trajectory holds its exact target and nothing drifts. The step from the motion's limit at `T` to this
  state is at most `(E_p, E_v, E_a)`, with the acceleration component `E_a` only for finite `j_max`; guarantee 2
  allows it. For `T = 0`, `t > 0` uses this rule (`p_end = p0` in velocity control) and there is no motion interval.
  These bounds are relative/ulp-floored proof targets (below), not fixed decimals.

**No limit is promised after `T`.** If `af ≠ 0`, the velocity leaves the limits eventually; if `vf ≠ 0` in position
control, the axis moves past `pf`. A caller that keeps moving must give a new target.

## Position extrema

`extrema(trajectory)` returns the least and greatest position of the motion on `[0, T]`, each with a time at which
it is taken. It is the phase-integrated motion including its own limit at `T`; the held target state returned by
`sample` for `t ≥ T` is not part of `extrema` (the endpoint step of guarantee 2 is excluded). Position is a
polynomial of degree at most 3 in each phase, so the candidates are the phase ends and the roots of the velocity.
For `T = 0` the only point is the current state at `0`.

### Questions about a planned motion: the first version

**Status:** built and proved.
[`rattle/queries`](../rattle/queries/) answers `extrema(trajectory)` and `first_time_at(trajectory, position, after)`
for the trajectories of `rattle/motion`; how C and Python call it is under *The questions from C and Python* below. Its
contract differs from the text above and from *What a calculation reports* in these points, each with its reason:

- **The motion is the one of the exact phases over the reals**: position is the cubic of each phase at every real time
  from `0` to the end `T`, with the end's own position as the phases reach it. Times and positions of the binary64
  answers are not the motion's own numbers, because the time of an extremum is in general irrational.
- **One rounding instead of `ε s + η`.** Every number of an answer is one exact real number, rounded in a fixed
  direction to binary64, so nothing is left to choose and the error is less than one unit in the last place:
  - **`least` is rounded down and `greatest` up**, so that `least ≤ p(t) ≤ greatest` holds at every real time `t` in
    `[0, T]`, and a caller who compares the two with a clearance needs no margin. Above the largest binary64 number
    `greatest` is `+∞`, below the smallest one `least` is `−∞`: a planned motion can start at the largest number and
    move up, and no finite pair encloses that. (Until 2026-12-24 both were rounded toward zero, which rounds a
    negative `least` up and a positive `greatest` down: inward.)
  - **Times are rounded down**: `t ≤ s < t + 1 ulp` for the exact time `s`. So at the time that is returned the motion
    **may not be at the position yet**; it is there within the next unit in the last place, and `sample` at the
    returned time can differ from the position. The first time is never before `after`, which is a binary64 number.
- **An extremum taken more than once** has the **first** time at which it is taken.
- **Nothing means nothing.** The answer that there is no such time holds only if the exact motion is at the position at
  no real time in `[after, T]`, tangencies included, and `position` is not the target below.
- **The target position.** In position control the phases end near `pf`, not always on it. If `position = pf`,
  `after ≤ T`, no time in `[after, T]` matches **and the phases really end near `pf`**, the answer is `T`. Near means

  - **from rest to rest** (`position`, and `position_jerk` without a speed or an acceleration at either end)
    `|p(T) − pf| ≤ 25·2⁻⁵³ · |pf − p0| + 2⁻¹⁰³⁴`, without the last term if the motion takes no time. The solvers publish a part of the
    distance: `12·2⁻⁵³` (`position`), `8·2⁻⁵³` (`position_jerk`), and for several joints `24·2⁻⁵³ d + 2⁻¹⁰³⁴`, where `d` is the IEEE
    difference of the two positions, within `2⁻⁵¹` of its size; so `25`. A motion that stands still misses by the whole distance.
  - **otherwise** `|p(T) − pf| ≤ c · u · T` with the greatest speed `u` of **the motion itself**, and the `c` of the solver's published
    tolerance: `4·2⁻⁵²` for `velocity_state`, `2⁻⁴³` for `position_jerk_general`. A joint that only moves on at its speed under a jerk limit has the row of
    `position_jerk`, and there `c = 8·2⁻⁵²`.
  - **at one speed `v` from the start to the end** (without a jerk limit: the motion whose speed jumps, and that of a joint which a zero limit lets only go on)
    `|p(T) − pf| ≤ |v| (2⁻⁵⁰ T + 2⁻¹⁰⁰⁰)`. The time is the exact one within `2⁻⁵²` of it and `3·2⁻¹⁰⁷⁴ s`, so the way misses that times `|v|`; the rest of
    the factor is room for the rounded `T` in place of the exact time. This rule is told by the words: row 2 with a limit of the acceleration of 0, which `velocity_state` never has. It came
    with the jumps (2026-12-25). The second rule has no term for an underflow, so with it the promise did not follow for times near `2⁻¹⁰²²`.

  `u` is not the speed **limit**, although several
  contracts of the solvers have a clause with it: under a limit of `10⁹` that lets a motion that stands still count as
  one that ends on a target far from it. The clauses found by attack on 2026-12-24 (`Arrives`, `Paced`, `Exact`) speak of the
  motion's own speeds too. For the same reason the second rule has no absolute part (the solvers have one, `10⁻⁸` or an
  underflow term).

  **Proved: a motion of the two solvers for moves from rest to rest (`position`, `position_jerk`) is at its target.** If it takes time,
  `first_time_at(pf, after)` with `after ≤ T` is never "never" (`Hits`, `MotionHits`). These two solvers plan

  - every motion of `plan_axes` (one that takes no time is not meant here: a way so short that its time is rounded to 0 is not gone), and so the joints of `plan_joints` that arrive together, all from rest to rest under a jerk limit;
  - a move of `plan` from rest to rest if `pf − p0` is **exactly** a binary64 number, without a jerk limit also `0` or at least `2⁻⁷⁴` in size, and no limit is infinite or zero.

  **Proved too: a motion that takes time at one speed without a jerk limit is at its target**, by the third rule and in the same two clauses. With a jerk limit and a zero limit of the acceleration a joint also goes on at one speed,
  but in the words of `position_jerk`, with a speed: the second rule judges it, and that it is met is only tested.

  **Not proved for the other moves of `plan` from rest to rest**, such as from `0.1` to `0.7`, where `pf − p0` is not a binary64 number. They are ordinary: about half of
  all random moves. `velocity_state` or `position_jerk_general` plans them, and the second rule judges their end. It does not follow from what these two promise: their bounds have
  an underflow term, and twice the factor or a sum of two speeds (next paragraph). No planned move was found that breaks it, in the review of 2026-12-25 and by
  [`tests/check_group_queries.py`](../tests/check_group_queries.py), which fails on one. (Until 2026-12-25 this text claimed the proof for every planned motion from rest to rest.)

  (Until 2026-12-25 the first rule
  was `|p(T) − pf| ≤ c u T` too, with half of the published numbers, because `u T` is at most twice the distance. On a long cruise `u T` approaches the distance, so it was up to
  twice tighter than the promise for one joint, and six times tighter than that for several: the first joint of
  `plan_joints` from `1.946` to `668.258` under `(4.28, 79501, 15788)` was "never" at its target.)

  **Infinite, zero and raised limits** change nothing in these rules, which know only the words of the motion. Under a zero limit a joint at rest is at its target already, or there is no motion. A joint
  that moves on under a jerk limit, a zero one too, has the words of `position_jerk`, with a speed, and a solver's motion under an infinite or a raised limit those of its solver; the second rule judges them.
  One at a constant speed without a jerk limit is judged by the third.

  **Where the speed jumps** ([why it does](unlimited-and-zero-limits.md#neither-acceleration-nor-jerk-limited)) the position is continuous, so nothing else changes here: the least and the greatest position are the start and the end of a line,
  and the first time at a position is the one at which the line is there.

  Between moving states it is not proved that every planned motion meets the second rule. `motion` hands these clauses on, but not in
  this form: they have an underflow term, the one for `velocity_state` has `8·2⁻⁵²`, and the one for
  `position_jerk_general` adds up speeds instead of taking the greatest. 11,624 planned moves from
  `10⁻¹²` to `10³` long, under limits up to `10⁹`, all did
  (2026-12-24). If one ends further from `pf`, its end does not count, and the answer speaks of the phases alone, which is true. (Until 2026-12-24 the
  rule did not look at the distance at all: forged words that take no time from `p0 ≠ pf` were "at `pf`" at `0`, where
  `sample` gives `p0`.)
- **A target next to a jump of the least time.** There `plan` may answer with the direct motion between the two end states,
  or, in `position_jerk_general`, with the last one before or the first one after a pause, or the furthest of its duration ([where](position-jerk-general-1dof.md#near-a-jump-of-t)),
  which ends at `p0 + e` instead of `pf = p0 + d` (`Counts`, in [The first version](#the-first-version)). The rule above holds for `e`: the phases end near
  `p0 + e`. But the question is about `pf`, and `Near` is still measured from there. Far from 0, `|e − d|`, a rounding error of the two ends,
  can be much more than `c u T`; then the end does not count as the target, and `first_time_at(pf, after)` speaks of the phases alone:

  - **The motion passes `pf` before its end:** the answer is the first time from `after` on at which it does, before `T`. This is always so from `after = 0` if
    `|d| < |e|`, because `e` and `d` have one sign (`|e − d| ≤ 2⁻¹⁰ |d|`); if the rounded phases
    end short of `pf` after all, they are within the solver's error of it. `velocity_state` has
    no other jumps: both end velocities have one sign, and the target is short of the end. After the last time at `pf`, up to `T` too, the answer is "never".
  - **The motion stays short of `pf`:** the answer is "never" from `0` on. Only `position_jerk_general` has jumps with `|d| > |e|`, where this can happen, in
    two ways. The motion can turn back: it comes back to `p0 + e` at its end, from a turning point that lies before `pf`.
    Example: `p0 = −94042.911931114`, a move of `d = 1.478934·10⁻⁵`, `e = 1.478931·10⁻⁵`, farthest point `1.4789315·10⁻⁵`. Or
    it ends there: `p0 + e` is its farthest point, and it still moves toward `pf`. Example: `p0 = 3000`, `e = 0.0209465827960`, `pf` one
    binary64 number past the end, `vf = +0.296`. (Until 2026-12-25 only the first way was named here.) Jumps with
    `|d| > |e|` are rare, 12 of 22,482 random states with a jump (counted for the direct motion and the first one after a pause). In the review, 5 of the 12 found among 30,000 random states were of the second kind.
    The positions are `6·10⁹` times the move in the first example, and `10⁵` times in the second.

  In both cases `sample` holds `pf` from `T` on, `|e − d|` away from `p(T)`. The rule was not widened to "ends near `p0 + e`": the
  words do not hold the acceleration limit that decides whether the least time jumps, so `first_time_at` could not tell such an end from forged words
  that stop up to a thousandth of the move early. What it says of the phases stays exact and proved (`Answered`), and
  [`tests/check_group_queries.py`](../tests/check_group_queries.py) has both cases.
- **`first_time_at` and `extrema` differ at the target.** `extrema` speaks of the phases alone. So for a target that the
  phases miss by a rounding, `first_time_at(pf)` can answer `T` for a position **outside** `[least, greatest]`, and it
  answers "never" for the positions strictly between `p(T)` and `pf`. `sample` jumps from `p(T)` to `pf` there.
- **Errors.** `InvalidInput` holds only for words that are not a motion, a position that is not finite, a time that is
  negative or not finite, or a **time** to answer that is too large for binary64. For `extrema` that is the first time of
  the least or of the greatest position, so all its times are too large. (Until 2026-12-24 one
  such time was enough: a motion that rests at its extremum from `0` to `10⁶⁰⁰` could be refused.) Words are not a motion if they are not a
  trajectory (`specs.Proper`, `specs.Scale` of `rattle/motion`), as for `sample`. That includes a phase of **negative
  length**: a motion that runs backward has no first time.
- **No planned motion is refused.** `plan` promises that no phase takes a negative time and that the motion takes at
  most `7001 s` (`Forward` and `Brief` in `specs.Always`; the solvers' `7000 s` plus their rounding), and from
  that it is proved that `extrema` answers for every trajectory of `plan`, and `first_time_at` for every finite
  position and time `after ≥ 0` (`Accepts`, `Replies`).

### The first time at a speed

`first_time_at_speed(trajectory, speed, after)` is the same question about the speed, with its sign: the first time in `[after, T]` at which
the motion has the speed `speed`, rounded down, or "never". Reason to have it: "when is it at full speed", "when does it turn back" (speed `0`) and "when does it pass
the speed at which a tool may engage" are asked in planning, and a search over samples misses a speed that is touched only for an instant.

- **The motion is the one of the exact phases**, as for the position. On a phase the speed is `v + a l + ½ k l²` after the time `l`. In the scale of the walk six times
  that is a cubic without its cubic term, so the search and its proof are those of the position (`speeds` in `rattle/queries/specs`).
- **A phase may set the acceleration at once** (without a jerk limit). The speed is continuous there, so there is no gap to talk about.
- **The speed itself may jump**, at the start and at the end of a motion without an acceleration and a jerk limit. Then the motion has its one speed at every time in `[0, T]`, and the end has the target speed
  too. The speeds that a jump passes over are never found, and neither is the speed of the state before the motion: no instant has them. So "when does it turn back" (speed `0`) is "never" for a joint
  that is thrown from `−1` to `+1` at once.
- **A motion that takes no time** has only the instant `0`. Its speed there is the one that `sample` gives at `0`: that of the target where the speed jumps, and otherwise that of the start. The target
  speed counts as reached too.
- **The target speed.** The phases end near `vf`, not always at it; at `T` `sample` gives exactly `vf` (and after it only without a target acceleration). If `speed = vf`, `after ≤ T` and no time in `[after, T]`
  matches, the answer is `T`, in both kinds of control. Unlike for the target position there is no condition on the distance: what a planned motion misses here is a rounding (measured
  2026-12-25 on 5,707 planned motions of one joint: at most `7·2⁻⁵²` of the motion's greatest speed), and there is no case like the target next to a jump, where a motion ends at another place on purpose.
  For words that `plan` did not make the answer still says what `sample` does at `T`.
- Between the speed at the end of the phases and `vf` the answer is "never", as for the position.
- Errors and what is never refused are as for `first_time_at`.

### Questions about a joint of a group

A joint of a group moves by the words of [group-motion.md](group-motion.md) (`Shared`), not by a `Trajectory`. `shared_extrema`, `shared_first_time_at` and
`shared_first_time_at_speed` answer the same three questions about it, with the same rounding, the same "first" and the same "never".

- **One list of legs.** With a jerk limit the motion is the mix of two rows, each with its own switch times. Between two switch times of either row the position
  is one cubic, whose rate is the mix of the two rates. So the switch times are merged, and the legs that come out are treated as those of one joint, with any rational number as the
  rate instead of `0, ±1`. The start is this joint's own; its scale `num / den` on a line is a factor of the state and of the rate. All of this is exact.
- **Every kind of motion is asked in the same way**, also that whose speed jumps (kind 4: one leg at its own speed, whatever the state before it was) and that of a joint which a zero limit
  lets only go on. The latter has kind 2 with a level that it never reaches, so its first phase would be longer than the motion: it is one leg up to `T`.
- **It is the motion that is sampled.** Proved: at every rational time in `[0, T]` the legs are at the exact position and speed that `sample` rounds (`along` in the specs of
  `rattle/shared_motion`), and at no other. At `T = 0` the speed is the one that `sample` rounds at the time `0` (`exact` there), so the answers are those of the joint alone. (Until 2026-12-25 the
  statement compared the legs with `along` there too, which is only the motion of the reference. For a motion that takes no time its words say the speed 0, so a joint of a group that is
  thrown from `−1` to `+1` at once, or is at its target speed already, was found at the speed `0`. Found in review.) The position is that of the start, as for one joint.
- **The rows are those of `shared_motion`**, which holds their lengths in buffers of fixed size. The questions copy them to numbers of the heap with the same values, so what
  is promised is unchanged; only the name of a held row in the published statement follows.
- **The time `T` is the same number for all joints of the group**, so an extremum or a target that is reached at the end has the same word for all of them.
- **The target counts as reached at the end.** If `position = pf` in position control, `after ≤ T` and the phases are at `pf` at no time in `[after, T]`, the answer is `T`, with no
  condition on the distance. Reason: `sample` gives exactly `pf` from `T` on. What the phases miss is bounded by what `arrange` accepts: a joint on a line may differ from the
  reference's way by `10⁻¹⁰` of its own way and by `2⁻⁵⁰` of the positions, those of the reference too, and by what the reference's speed at the start does in `10⁻¹²` s, times the ratio. A caller cannot see the reference, so a condition on the distance could only be explained by numbers
  that the caller does not have. The same holds for `speed = vf`. `extrema` speaks of the phases alone, as for one joint.
- **What is refused:** words that are not such a motion (`Formed`, as for `sample`: it includes a row with a phase of negative length), a number that is not one to ask about, and a time too large
  for binary64. No motion that `plan_joints` gives is refused.
- **A joint that is off, stands, or was planned alone** has a `Trajectory`. `motion_extrema(Motion)` and its two sisters in `rattle/queries` take either kind. A joint that is off takes no time:
  its least and greatest position are its start, and it has no phases, although `sample` goes on from there at its acceleration. The questions are about the motion up to its end.
- **The end of the group is not the end of a joint.** For a joint that arrives earlier than others the questions are about its own motion, up to its own end.

### The phases of a motion

`phases(Motion) -> Result<[Phase], Error>` gives the pieces on which the jerk is constant, for a motion of either kind. A `Phase` is `(start, length, jerk, p, v, a)`: when it
begins, how long it takes, its jerk, and the position, speed and acceleration at its start. So for `0 ≤ u ≤ length` the motion is
`p + v·u + a·u²/2 + jerk·u³/6` at the time `start + u`, and a caller can plot, check or convert a motion without sampling it.

- **Each number is the exact one, rounded toward zero**, as `sample` rounds. The polynomial above holds for the exact numbers. With the rounded ones it is off by rounding errors, which
  grow with the length of the phase: `sample` stays the way to get a state. A number too large for binary64 is given as `∞` with its sign, as in `extrema`, and not
  as an error, because the other phases are still an answer.
- **Phases that take no time are left out.** The solvers have a fixed number of phases and give some of them the length 0. A caller would have to skip them, and at such
  a one "the jerk now" has no meaning. The next one starts at the same time in the same state, but for an acceleration that jumps. So a motion that takes no time has no phases.
- **Neighbors can have the same jerk.** For a joint of a group a phase ends where either of its two rows switches, and the mix may go on unchanged there. They are not
  joined: that would need another definition and helps nobody who integrates them.
- **The acceleration is that on the phase**, and so is the speed. Without a jerk limit the acceleration jumps between phases, and the jerk is 0 on each. A motion whose speed jumps is one phase with the speed
  of the motion and the acceleration 0; the jumps are at its two ends, so they are read from the states before and after it and not from a phase.
- **How many:** at most 7 for a trajectory of its own, at most 18 for a joint of a group.
- **Only words that are not a motion are refused**, with `InvalidInput`. No planned motion is.
- What the end of the last phase misses of the target is said [above](#questions-about-a-planned-motion-the-first-version): `phases` gives the phases, not the target.

### The questions from C and Python

[`include/motion_queries.h`](../include/motion_queries.h) and the trajectories in [`python/motion`](../python/motion/) hand on the
answers above unchanged. `rattle/ffi` proves of `motion_extrema`, `motion_first_time_at` and `motion_first_time_at_speed`, and of the three
`motion_move_…` for a joint among several (`ExtremaCall`, `FirstCall`, `SpeedCall`, `Move…` in
[`specs/Questions.antt`](../rattle/ffi/specs/Questions.antt)), that what they write is an answer that `queries` promises for the
motion they were given.

- **A `motion_move` has functions of its own**, because its type says which kind of motion it holds, and a caller who planned one joint has only a
  `motion_trajectory`. A `motion_move` of neither kind (`shared` is neither 0 nor 1) is `InvalidInput`.
- **"There is no such time" is an answer, not an error.** `motion_first_time_at` then returns `MOTION_OK` with `found = 0`
  and the time `0`, and Python returns `None`. A NaN would pass silently through comparisons in the caller, and an error code would
  mix up "never there" with "not a motion".
- **An error leaves the output as it was**, as in every function of the library. A null pointer is refused as `InvalidInput`.
- **A function for each question.** The extrema need both turning points of every phase, the first time a search; a caller mostly wants
  one of them. A speed is not a second argument of the first time at a position: one function with a mark for "position or speed" is easier to call wrongly.
- They are for planning and checking, not for a control cycle: they allocate, and a search compares up to 63 times.
- They have a header of their own, because a program that only plans and samples does not need them.

## The online loop

A controller is constructed with its cycle time `δ`, finite and in `[1e-6, 1e3]` seconds; otherwise construction
is `ErrorInvalidInput`. That constructed `δ` is fixed for the controller's lifetime and is the `δ` used in every
`Discrete` calculation it makes. `δ` is a global input field for standalone validation and planning
(limits-and-durations.md §4): ignored (not validated, not compared) in `Continuous`, required and validated in
`Discrete`. In the loop, any input `δ` is ignored (not validated, not compared); the constructed `δ` is used, so a
changed input `δ` never triggers recalculation or changes a kept rest. `update(input)` returns a result, and on
success the state for the next cycle.

Let `k` before a recalculation be the controller's current cycle count: the number of successful updates since the
last calculation. An error leaves `k`, the stored trajectory, expected input and last returned sample unchanged.
The last returned sample is the sample returned by the last successful `update`, at that old `k δ`; if no successful
update has occurred, there is no stored state.

1. The controller **recalculates** when it has no trajectory, or when the input differs, in any field that is not
   ignored, from the expected one: the input of the last calculation, with `p0, v0, a0` replaced by the last returned
   state. Ignored fields (see *The input*) are neither compared nor trigger recalculation; the compared target is
   `(pf, vf, af)` in position control and `(vf, af)` in velocity control. Numbers are compared for equality, with no
   tolerance; limits are compared as given, not as effective limits. After a recalculation, the cycle count `k` is
   `0`.
2. It then sets `k := k + 1` and returns `sample(trajectory, k δ)`, sampled at the **exact** product `k δ`, not its
   rounded binary64 value. The time is computed from `k`, never by adding `δ` repeatedly, so rounding does not
   accumulate.
3. The result is `Working` while `k δ < T` and `Finished` once `k δ ≥ T` (exact comparison). In `Discrete` mode
   limits-and-durations.md §4 replaces this comparison by the returned cycle count.

So an input passed back unchanged is never replanned. This matters: replanning from a rounded sample can return a
very different motion, because `T*` is not continuous in the state.

## The state a calculation starts from

Samples are rounded, and guarantee 1 lets a motion pass a limit by a relative `τ = 1e-12`. Two rules keep the
library from rejecting its own output.

**The stored state.** If the controller recalculates and `p0, v0, a0` (those not ignored) equal the last returned
sample exactly, the calculation starts from the **exact** state at the old `k δ` that guarantee 6 defines: the motion
before `T` (or current state at `T = 0`), the held target continuation from `T` on. Here `k` is the old cycle count
defined above, unchanged by errors; with no previous successful sample there is no stored state. It does not start
from the rounded numbers (for a phase-synchronized group before `T` this is the stored scalar state together with the
stored direction `u`, [many-axes-modes.md](many-axes-modes.md)). Otherwise, and in any calculation without a
controller, it starts from the numbers as given. Call the result `x`. For finite `j_max` its settled speed is
`w = x.v + x.a |x.a| / (2 j_max)`.

**Effective limits.** Each bound is treated separately, with tolerance `τ` relative to that bound.
For finite `j_max`:
`a_max' = max(a_max, x.a)` if `x.a ≤ (1 + τ) a_max`, and `a_min' = min(a_min, x.a)` if `x.a ≥ (1 + τ) a_min`;
an acceleration below `(1 + τ) a_min` or above `(1 + τ) a_max` is out of tolerance.
In position control `v_max' = max(v_max, x.v, w)` using only the values among `x.v, w` that are
`≤ (1 + τ) v_max`, and `v_min' = min(v_min, x.v, w)` using only those among `x.v, w` that are
`≥ (1 + τ) v_min`; `x.v` outside `[(1 + τ) v_min, (1 + τ) v_max]` is out of tolerance. A `w` outside its tolerance
neither raises a bound nor is an error by itself: the effective limit stays unchanged and the ordinary existence
test decides. With `j_max = +∞` there is no settled-speed term and `a` is ignored; in position control the same
per-side formulas raise `v_max'` or `v_min'` from `x.v` only within its tolerance. Velocity control has no velocity
bounds. From an out-of-tolerance state the joint first recovers ([start-outside.md](start-outside.md), [limits-and-durations.md](limits-and-durations.md)). Targets get no tolerance: `af` must lie in `[a_min, a_max]`, and in
position control `vf` in `[v_min, v_max]`.

What is proved then: guarantees 2–5 hold with the per-side effective bounds in place of the given ones. In particular
`T*` is the optimum under the **effective** limits, which can be shorter than under the given ones when they differ.
For a state within the limits they do not differ. Guarantee 1 stays relative to the **given** limits, so the excess
does not grow from one replan to the next.

**The rest of the old trajectory.** A trajectory reaches its target only within `E_p, E_v`, so from a state late in it
there may be no exact motion to that same target, or only a long detour. A rest is eligible when a recalculation starts
from the stored state (`k δ` at most the old duration `T_old`), `control` is unchanged, the active target is unchanged
(`(pf, vf, af)` in position control, `(vf, af)` in velocity control; ignored `pf` does not count), `j_max` is finite
before and after or `+∞` before and after, no **given** active limit is stricter than before (`v_max, a_max, j_max`
and the magnitudes `|v_min|, |a_min|` are no smaller; ignored bounds skipped), and the timing settings have not become
stricter (`t_min` has not been raised, and the discretization setting is unchanged: same mode, and same `δ` when
`Discrete`). Whenever a controller recalculates from the stored state with `control` and target unchanged and `t_min`
not raised, `t_min` is not applied again: the calculation plans without `t_min` whether it keeps an eligible rest or
returns a fresh plan (including when discretization changes); if `t_min` is raised, the new setting applies.

Form the fresh ordinary plan `P_fresh` from the same planning state to the unchanged target under the current settings,
**without `t_min`** (using current `Discrete` mode and `δ` if Discrete), starting from the stored exact state; include a
fresh recovery if the exact existence decision of limits-and-durations.md says no within-limit motion exists from it to
the target. Let `T_r,fresh` be its recovery duration (`0` without recovery) and `T_fresh` its total computed duration;
`P_fresh` may not exist (no motion to the target exists, or no discrete multiple exists). The rest has time back within
limits `T_r,rest = max(0, T_r,old − k δ)`, where `T_r,old` is the old trajectory's reported recovery duration, and total
duration `T_rest = T_old − k δ` in `Continuous`, or `T_rest = (K − k) δ` by cycle count in `Discrete` (old total count
`K` minus old cycle count `k`). The library keeps the rest if `P_fresh` does not exist, or if `T_r,rest < T_r,fresh`;
if `T_r,fresh < T_r,rest` it returns `P_fresh`; if the times back within limits are equal it compares totals and keeps
the rest when `T_rest ≤ (1 + ε) T_fresh + η` (ties within the duration tolerance keep the rest), otherwise returns
`P_fresh`. A fresh plan chosen here is itself made without `t_min`. A kept rest is a tail of the stored trajectory: on
`[0, T_r,rest]` its remaining old recovery satisfies recovery conditions 1–3 from the stored state (proof obligation
6), on `[T_r,rest, T_rest]` it satisfies guarantees 1–3 using the old calculation's effective limits (not re-raised
from the stored state) and the unchanged-or-looser given limits. If `P_fresh` does not exist, the rest is the only
successful outcome and guarantee 4 is vacuous; when no rest applies or is kept, the error table or fresh recovery
decides. If `t_min` is raised or discretization changes, the rest is not eligible: the calculation plans under the
new settings (without `t_min` if it was not raised) and returns a motion meeting them or the error of
limits-and-durations.md.

A rest with `T_rest = 0` (old `k δ = T_old`, and in `Discrete` old `K = k`) returns `Finished` on the recalculating
update itself: rule 1 resets `k = 0`, rule 2 sets `k = 1`, so `k δ = δ ≥ 0` (and in `Discrete` the returned count
`K − k = 0` already makes the count rule `Finished` from cycle 0 on). Its returned sample is the ordinary sample at
`δ`, the held exact-target continuation with `s = δ`, not the sample at `0`.

In a synchronized group, the rests of its axes count together as one common duration, the group's old remaining time
`T_S,old − k δ` (the group's old synchronized duration minus `k δ`, not the whole trajectory's `T_old`, which a longer
`None` axis can set), each group axis's rest ending within `ε T_S,old + η` of it; the separately rounded phase sums do
not have to be bitwise equal. A `None` axis's rest is its own `T_old,i − k δ`, or `0` once that axis has ended. In
`Discrete` ([limits-and-durations.md](limits-and-durations.md)), a rest lasts `(K − k) δ` by cycle count: a
synchronized group's rest is `(K_S − k) δ` with the group's old cycle count `K_S`, a `None` axis's rest is
`(K_i − k) δ` with its own state's old count `K_i`, and a rest is `0` once that axis has ended.

## A start that misses a limit by its rounding

The contract of `plan` is `Planned` and `Safe` in [`Raise.antt`](../rattle/motion/specs/Raise.antt) of `motion`, that of joints that arrive together `Arranged` in [`Raise.antt`](../rattle/group_motion/specs/Raise.antt) of `group_motion`.

A motion that arrives at its target in motion is often the only one of its duration: it runs at full jerk or at a limit until the end. A state sampled on its way is
rounded, and can lie beyond it by a hair. Then the target can only be reached by turning back and coming again, and `plan` rightly answers with that detour. A rounding error must
not cost a detour (owner's decision, 2026-12-25). At the target this is the tolerance of [position-jerk-general-1dof.md](position-jerk-general-1dof.md#near-a-jump-of-t). At the start it is this rule, one for `plan`,
`plan_joints`, `replan` and the two loops:

1. **The limits as given come first.** The solver answers under them, as before. Let `T` be the duration of its answer, or `∞` if it refuses the duration as too long. Any other error stays: `InvalidInput`,
   and `NoMotion`, `Unbounded` and `LimitRange` of a joint with an [infinite or a zero limit](unlimited-and-zero-limits.md#in-the-library).
2. **Raised limits.** For a whole number `k` from 1 to 1024, `v_max` (in position control), `a_max` and `j_max` are each replaced by the `k`-th binary64 number after
   it, or by the largest number below `1e9` if that comes first. No limit, `∞`, stays. With a limit of zero nothing is raised at all: such a joint has at most one motion, so there is nothing to choose. In a group it keeps that motion, its zero limit stays zero, and the other joints are raised all the same. That is a share of at most `2⁻⁴² ≈ 2.3·10⁻¹³` of each.
3. **Only for a detour, from a start within the raised limits.** The answer under raised limits, of duration `T'`, counts only if `(1 + 2⁻¹⁰) T' ≤ T`, compared exactly, and if the start is
   within these limits: `|a0|` with a jerk limit, and in position control `|v0|` and with a jerk limit also the speed that is left when `a0` is taken away. An infinite limit asks nothing.
   So a start that misses a limit by more than `2.3·10⁻¹³` is accepted up to `10⁻¹²`, as ever, but gets no raise. Reason: from such a start no bound of `10⁻¹²` on the whole motion could be kept.
4. **No more than needed.** `k` is such that the answer for `k` counts and that for `k − 1` does not (for `k = 1`, the limits as given). A bisection finds it in 10 steps.
   If the answer for 1024 does not count, nothing is raised.
5. **Only on the way to a target in motion.** With `vf = af = 0` nothing is raised, and neither with `v0 = a0 = 0` or, without a jerk limit, `v0 = 0`: a joint at rest is not on the way of a motion that a sample could have
   missed by its rounding. So a plan from rest or to rest is the single solve that it was. In a group some joint has to start in motion and some target has to be in motion.
6. **Only with room below `1e9`.** In position control `v_max` has to be `∞` or at most `999999999`. With a finite limit beyond that nothing is raised.

Without a `k` the answer of 1 stays. For joints that arrive together, `T` is their common duration and one `k` counts for all of them that take part. A joint takes part if point 6 allows it and its start is within
its limits raised by 1024 (point 3). Any other keeps its limits as given, and does not turn the rule off for the rest. A limit of zero does not keep a joint from taking part: it stays zero, and the other limits of the joint are raised. For each `k` that is tried the starts of all joints that take part have to be within the limits
raised by that `k`. Raising only the joints controlled by position left 120 of 219 detours in groups of three.

The end is not touched: the motion ends on the target within the bounds that hold without the rule. Neither is the choice of the input: what is refused as invalid stays refused.
The answer can take **less** than the least time under the limits as given. It takes the least time under the raised ones, by the solver's own contract.

**What changes in the promises.** `|a|` and `|v|` keep the bounds of *The motion itself*, `2·10⁻¹²`, which already have room for it. The bound on the change of `a` becomes `j_max (1 + 10⁻¹²)`, and that
on the jerk at a time likewise. Where limits were raised, and, unless a limit is zero, from every start within the limits as given (point 3 says what counts), `|v|` and `|a|` pass their limits by at most a relative `10⁻¹²`, the solvers' own
errors included. In a group that is stated for the joints that take part in the raise or start within their limits. Not for a joint on a line, for one that starts further past a limit, and for one that
[goes on as it is](unlimited-and-zero-limits.md#joints-that-arrive-together) (a zero limit, or velocity control at the target speed without any limit): these keep the `2·10⁻¹²`. The largest of those is `2⁻⁴³`, on the speed in `position_jerk_general`.

**Why at most 1024.** `plan` accepts a start that passes a limit by up to `10⁻¹²`, and has to accept every state of its own motion. The speed that is left without the acceleration, `|v + a|a| / (2 j_max)|`, is
the critical one: it is counted with the jerk limit as given, so the raise of `v_max` counts once in it and that of `j_max` twice. With the error of the solver it passes `v_max` by at most
`3·1024·2⁻⁵² + 2⁻⁴³ ≈ 8·10⁻¹³`, and the rest is room for the rounding of the state. The first version of this rule allowed 2048, and a review found a motion with `k = 1900` whose states `plan` refused. From
about 1330 on the sum is past `10⁻¹²`. The step from the raised limits to those given is proved (`accepted` in [`Raise.antt`](../rattle/motion/lemmas/Raise.antt)): *if* an exact state is within the raised limits up to `2⁻⁴³`, *and* the speed that is left
without its acceleration is too, then both are within those given up to `9·10⁻¹³`. That the states of a motion meet the second condition is not proved, and no other proof uses this lemma.
That the rounded states are accepted is tested, for one joint, a group, the controller and the loop.
Near the end of a motion that arrives with an acceleration, the speed that is left without it can pass `v_max` by far more, with or without a raise. A new target is refused there, as before.

**Why a raise stops below `1e9`.** No limit from `1e9` on is accepted. Without the stop a joint with, say, `a_max = 999999999.9998` got no raise at all, since 1024 numbers further the input is invalid, and with it no joint of its group.

**Why `v_max` needs more room.** `plan` refuses a state whose speed, or the speed left without its acceleration, is `1e9` or more, whatever the limit. A motion may pass `v_max` by `10⁻¹²`, so next to `1e9` it could have states
that are no starts. A review found one, under a limit just below. At `999999999` that room is 1, a thousand times what `10⁻¹²` of `1e9` is, so no raised motion comes near. An acceleration or a jerk has no such bound on what is left. Who means no
speed limit should give `∞`, which keeps the rule. (Even without a raise some rounded states of a motion under the very last limits below `1e9` are refused, by the error of the solver alone.)

**Measured** on random joints, each planned once and then again from the rounded sample at 0.1, 0.3, 0.5, 0.7 and 0.9 of the way. A detour takes more than `2⁻¹⁰` longer than what was left of the
motion. (About 15 % of the joints in position control have no jerk limit; joints in groups are controlled by velocity with a chance of 0.3.) *Before* is the library without this rule and without that of
[position-jerk-general-1dof.md](position-jerk-general-1dof.md#near-a-jump-of-t) for its last three places, *now* the one with both.

| Replans | Number | Detours before | Now | Worst delay before | Now | `k`: median, 95 %, largest |
|---|---:|---:|---:|---:|---:|---|
| one joint, position control, target in motion | 15,000 | 402 | 0 | 23 s | 3 ms | 7, 59, 507 |
| one joint, velocity control, target in motion | 15,000 | 102 | 2 | 41 s | 13 ms | 6, 53, 603 |
| three joints together, targets in motion | 15,000 | 416 | 0 | 157 s | 75 ns | 2, 19, 193 |
| six joints together, targets in motion | 7,020 | 229 | 0 | 157 s | 44 ns | 2, 15, 39 |
| one joint and three, targets at rest | 22,500 | 0 | 0 | 0.07 ms | 0.07 ms | never used |

The rule was never used where there was no detour. The two that are left would need `k = 1148` and `k = 2896`: they change the speed by so little that one rounding step of it is `1.9·10⁻¹³` and `5.5·10⁻¹³` of the change, about as much as the largest raise.
With the cap at 2048 one of the two was left, so the lower cap costs one cure in about 100 in velocity control and none in the other rows.

**With the rule of the solver.** The solver may answer for a target a rounding error off where the least time jumps, but not where the target is near displacement 0 or at the end of a lone ramp
([why](position-jerk-general-1dof.md#near-a-jump-of-t)). Start and target are in motion there, so this rule applies. Targets at such jumps, each rounded:

| Targets | Number | Detours, solver alone | `plan` | Longest, times the time, solver alone |
|---|---:|---:|---:|---:|
| a lone ramp that ends at no binary64 number | 841 | 833 | 0 | 266 |
| at or near displacement 0 | 10,428 | 246 | 0 | 94.7 |
| other jumps | 19,992 | 0 | 0 | 1 |
| at or near displacement 0, from rest or to rest (nothing is raised) | 35,530 | 0 | 0 | 1 |

They needed `k ≤ 9` at lone ramps and `k ≤ 14` near 0. As a group of two equal joints none had a detour either. In no case are the two rules together slower than one of them alone by more than a relative `10⁻⁷`, but for the one replan that the
lower cap leaves.

**In every cycle.** A caller that plans again in every cycle with `plan` uses up the room, since each new state is rounded again. Of 500 joints planned again 60 times on the way, 190 arrived more than
`2⁻¹⁰` late before and 23 now. Of 100 planned again 400 times it was 63 and 38, and of 200 groups of three planned again 60 times 71 and 27. So the rule does not replace `replan` and the loops, which keep the rest of a motion.

**Joints of a group.** `|v|` and `|a|` of a joint that is not on a line with others pass their limits by at most `10⁻¹²` too, under the same condition, which is proved
([`Hair.antt`](../rattle/group_motion/lemmas/Hair.antt)). On a line it is `2·10⁻¹²`, since a joint may be beside the line by a share of `10⁻¹²` of its own, besides the raise. The jerk passes its
limit by at most `10⁻¹²` after a raise, on a line too, and else not at all, which are clauses of `plan_joints` (`Keeps-shared`, `Exact`).

**Cost.** One more solve for each plan with a start and a target in motion, and up to 10 more where a detour is avoided. Measured on one machine (x86-64, 2026-12-25), with the library before and now:

| Plan | Before: median, 99 % | Now |
|---|---:|---:|
| one joint, from rest or to rest | 3 µs, 7 µs | the same |
| one joint, start and target in motion | 3 µs, 6–29 µs | 7 µs, 13–37 µs |
| the same, where a detour is avoided | 3 µs, 11 µs | 0.10 ms, 0.24 ms |
| three joints together, from rest or to rest | 0.34 ms, 0.71 ms | the same |
| three joints together, start and target in motion | 0.36 ms, 0.69 ms | 0.65 ms, 1.2 ms |
| the same, where a detour is avoided | 0.23 ms, 0.69 ms | 1.9 ms, 5.9 ms |
| six joints together, start and target in motion | 0.59 ms, 1.1 ms | 1.1 ms, 1.8 ms |
| the same, where a detour is avoided | 0.44 ms, 1.0 ms | 4.2 ms, 10 ms |

Later the search for a common duration became faster ([measured](../rattle/joint_loop/NOTES.md#time-per-call)): with start and target in motion three joints now take 0.15 ms and six 0.3 ms, and where a detour is
avoided 0.7 and 1.5 ms, up to 3 and 5 ms for 99 of 100.

So where a detour is avoided the plan of a group can still take longer than a control cycle of 1 ms.

**Tested** by [`tests/check_late_replans.py`](../tests/check_late_replans.py). An exact model, which does not use the library's solvers, finds for each answer of one joint whether a raise was due and that one unit less is not enough. For a group it does the
same with a joint that needs the raise and one that can take any longer time.

The contract refuses these. The first four are kept, for one joint and for a group, as proofs and tests in [`tests/attacks/late`](../tests/attacks/late/src/wrong.rt):

| Wrong program | Point that it breaks |
|---|---|
| raises the limits of every input | 3 |
| always takes `k = 1024` | 4 |
| raises by more, for example by `10⁻⁹` | 2 |
| keeps the detour, although a raise saves it | 3 and 4: without a raise it has to be shown that `k = 1024` saves nothing |
| ends beside the target to save time | the bounds at the end, which are unchanged |

## Planning again in every cycle

A caller without a controller may ask for a plan in every cycle, from the state it has just commanded. With `plan` alone this may
never reach a target that moves. The state is rounded, and a state a rounding error away can be out of reach of the last
ramp. The least time jumps there, `plan` rightly answers with the least motion, a detour, and the next cycles
do the same again. The time that is left then grows, and no bound of a single plan forbids it. Accepting a near target at the jump
does not help in general: the state misses by about 1e-15 m, and near the end of a motion that is more than the end
tolerance of the short time that is left. So the rest of the motion is kept instead.

`replan` takes the motion held **together with the input it was planned for**, the number `k` of cycles commanded of it, the cycle
time `δ` in `[1e-6, 1e3]` s, and the new input, whose current state is the last commanded one. A new motion is given back with its input, and in C
`motion_replan` writes both into the struct that the caller keeps. The rest of the motion **may be kept** when all of this holds:

1. **The same request.** Control, target and limits are equal as numbers to those of the input held. Fields that the control or the
   missing jerk limit ignores are not compared. The state of the input held, from which the motion was planned, isn't either.
2. **The planned state.** The current state is **on the motion held**: it is equal, as numbers, to
   the sample of the held words at the binary64 number `k · δ`, the product rounded to nearest, each value rounded toward zero. That is what `count as f64 * cycle`
   gives in Rust and `count * cycle` in C and Python, so it is the time a caller has sampled at. `replan` takes this
   sample itself and compares. No other rounding is allowed: a state that differs at all, such as a measured one, is a new
   state and is planned from. So `k` is at most `2^53`, up to where every count is exact. (Without a jerk limit the acceleration is not compared.)
3. **A motion to this target.** The words held are a trajectory, as for `sample`, of the same control, and their target is that of
   the input held, bit for bit. In velocity control there is no target position.

Points 2 and 3 were added on 2026-12-25. Before, the state was compared with an expected input only and nothing tied `k`, `δ` and
the held words to it. Example: 0 to 1 m with `v_max = a_max = 1` takes 2 s. After 1000 cycles of 1 ms the joint is at 0.5 m with 1 m/s. A call
with `k = 1000` and `δ = 2 ms` saw a motion with no time left, kept it, and the next command was 1 m: a jump of 0.5 m in one
cycle. A wrong `k` or the words of another motion did the same. All three now lead to a fresh plan from the state given.

Holding the input with the motion was added on the same day. The words of a motion do not hold the limits it was planned under. Before,
the caller passed an expected input next to the words, and a caller with one input struct passed it as both. After a limit was
lowered in it the two were still equal, a fresh plan took longer, and the rest was kept to the end. Example: 0.125 m into the
move above, at 0.5 m/s, `v_max` becomes 0.6; the rest takes 1.5 s, a fresh plan 1.77 s, and the joint went on to 1 m/s. Now the limits
that are compared are always those of the plan, and the promise is in the contract: if the motion held has what `plan` promises for the input held (`Safe`), then
a kept rest keeps to the limits of the **new** input and holds its target (`Always`). After an error nothing held changes, so the next call still compares
with the input that the motion belongs to. A caller that writes the pair itself can still pair a motion with another
input, which `replan` cannot see.

**`δ` is the nominal period**, the same in every call. With another `δ` the state is not on the motion at `k · δ`, so each change gives a fresh plan from a
rounded state, with the detour near a moving target that this section starts with. Measured with `tests/stress_replan.py change`, for cycles of 1 and 10 ms:
after one change, 14 of 691 moves to a moving target took a detour, and all arrived, the slowest in 5 times its first duration. Of 919 moves to rest none did. With a period that
changes in every cycle by about a thousandth, as a measured one does, only 462 of the 691 arrived within 5 times their first
duration. So a loop must not pass its measured period.

`replan` then plans from the new input too. It answers with that fresh motion if its duration is **strictly shorter** than
`T − k δ`, compared exactly (here `k δ` is the exact product), and else keeps the rest. It also keeps the rest where `plan` has no answer. Where the rest may
not be kept, it answers as `plan` does.

- **It arrives.** Let the caller pass back what it was given, in every cycle. If the rest is kept, the time that is left goes down by
  exactly `δ`. If not, the fresh motion is shorter than the rest and its first cycle takes `δ` off as well. So the time left goes
  down by at least `δ` in every cycle, and after `N` cycles with `N δ ≥ T`, for the first motion's `T`, the motion held has
  ended by the exact time `k δ`. A sample at or after the end is the target, as *Guarantees* says. The state commanded in that
  cycle is the sample at `k · δ` **rounded**, which can be less than `k δ` (for 1 ms first at `k = 11`). If the end lies between the two, that command is still
  just before the target, and the next one is on it: a cycle is longer than any such rounding up to `k = 2^53`. The proof
  ([`Arrives`](../rattle/motion/proofs/Arrives.antt)) uses the contract of `replan` alone, for a loop whose state in every cycle is the
  sample of the motion it follows at the rounded `k · δ`, for up to `2^53` cycles (285 years at 1 µs). It is about motions
  without a way back into the limits. [The same theorem](../rattle/outside/proofs/Arrives.antt) for the `replan` of `outside` counts the way back in the time left.
- **It is as good as a fresh plan.** The rest takes no longer than the fresh motion does. It keeps the limits, and ends on the target, within
  the bounds of the plan it is the rest of: that plan had the same target and the same limits. This is part of the same theorem
  (`Followed`): in every cycle, and so also at the end, the motion followed is one for which `Planned` and `Safe`, all that `plan` promises, hold
  from the state it was planned from. That state is the first one, or the state commanded when the motion was taken up.
- **A controller needs none of this** while its input is the expected one: it follows its motion and doesn't plan, so
  the time left goes down by `δ`. Its rule for a kept rest above covers more changes of the input than `replan` does.
- **Not covered:** a loop that passes measured states back. Each one is a new start, and near a jump of `T*` each can need a detour. Such
  a loop should pass the commanded state back and leave the difference to the servo.

## Errors

Every function is total: it never panics, hangs or reads out of bounds, for **every** bit pattern of its inputs.
A call returns either a success whose guarantees all hold, or one of these errors. On an error the output and the
controller's stored trajectory, expected input and cycle count are unchanged. These are calculation rules; the
`validate_input` switches check some of them conditionally (see *Checking input without planning*).

| Input or event | Result |
|---|---|
| before anything else, whatever the arguments: the thread's floating-point settings are not the default ones ([floating-point-settings.md](floating-point-settings.md)) | in the C interface `MOTION_FLOAT_SETTINGS` |
| any NaN or infinity in a state field, `v_max`, `a_max`, `v_min`, `a_min`, `t_min` or `t`; `j_max` NaN or `−∞` (ignored fields excepted) | `ErrorInvalidInput` |
| `v_max`, `a_max` or a finite `j_max` not positive; `v_min` or `a_min` not negative (`v_max`, `v_min` ignored in velocity control) | `ErrorInvalidInput` |
| a value outside the structural supported range, including a directional limit outside its range (below) | `ErrorInvalidInput` |
| `t_min < 0` | `ErrorInvalidInput` |
| target outside its limits: `af ∉ [a_min, a_max]`, or position control with `vf ∉ [v_min, v_max]` | `ErrorInvalidInput` |
| current acceleration out of tolerance: `x.a < (1 + τ) a_min` or `x.a > (1 + τ) a_max` (finite `j_max`) | a recovery ([start-outside.md](start-outside.md)), also in Python's `plan_axes`, and along the line for a group on a line. C's `motion_plan_axes` takes positions only, so it has no such start |
| position control with `x.v < (1 + τ) v_min` or `x.v > (1 + τ) v_max` | the same |
| `j_max = +∞` with `af ≠ 0` | `ErrorInvalidInput` |
| no motion within the effective limits exists, for any duration, and no rest of an old trajectory applies | a fresh recovery ([start-outside.md](start-outside.md)) unless the library rest rule keeps a rest; `ErrorInvalidInput` if the target fails its directional condition and no duration qualifies |
| `δ` not finite or outside its range (at controller construction, or in a standalone `Discrete` input; the loop ignores input `δ`) | `ErrorInvalidInput` |
| `t < 0` | `ErrorInvalidInput` |
| `sample` at a finite `t` whose exact state is not finite in binary64 (overflow, defined under *Sampling at any time*) | `ErrorInvalidInput` |
| `T*` exists and exceeds `7e3`, or `t_min > 7e3` (limits-and-durations.md) | `ErrorTrajectoryDuration` |

The result codes are `Working 0`, `Finished 1`, `ErrorInvalidInput −100`,
`ErrorTrajectoryDuration −101`. For one axis there is no other failure: `ErrorExecutionTimeCalculation` and
`ErrorSynchronizationCalculation` must never be returned, and that is part of the totality proof. With many axes one
case returns `ErrorSynchronizationCalculation`: an axis that would leave its velocity limit between the end of its own
motion and `T` ([many-axes-modes.md](many-axes-modes.md)).

"No motion exists" can only happen in jerk-limited position control. A motion exists for **every** displacement
when `|v0 + a0|a0|/(2 j_max)| ≤ v_max` and `|vf − af|af|/(2 j_max)| ≤ v_max`. Without these, some displacements
have one and others do not, and the library must decide exactly which. A state late in a trajectory can have
`v0 + a0|a0|/(2 j_max)` far above `v_max`; the rest of the old trajectory covers the case of an unchanged target.

**Supported range** (values as binary64 encodings of the literals): positive limits `v_max, a_max` and finite
`j_max` in `[1e-6, 1e9)` (upper endpoint exclusive), narrow direction limits `|v_min|, |a_min|` likewise
(limits-and-durations.md); positions `p0, pf` and velocities `v0, vf` are finite binary64 values (using the exact real
difference `pf − p0` in position control); accelerations `a0, af` are finite binary64 values; cycle time `δ` stays in
`[1e-6, 1e3]` (when used: at controller construction or as a `Discrete` input); every returned trajectory duration
`T` is at most `7e3` s. State and target limit bounds are **not**
part of this structural range: current-state bounds are accepted within the per-bound `τ` tolerance or recovered
([start-outside.md](start-outside.md)), and target bounds are checked in the error table and validation rule 3. Anything outside the
structural range is rejected with `ErrorInvalidInput`; a valid input whose least duration exceeds `7e3 s`, or with
`t_min > 7e3`, is `ErrorTrajectoryDuration`. The lower limit `1e-6` and the cycle-time lower bound are kept because the
arithmetic proofs need bounded nonzero divisors and rounding terms. The old caps `|p0|, |pf| ≤ 1e9`, `|pf − p0| ≤
1e4`, `|v0|, |vf| ≤ 2e3`/`1e6`, limits `≤ 1e6`, and the old duration cap `1e13` are replaced. This accepted range is
this repository's own specification. For one joint,
[unlimited-and-zero-limits.md](unlimited-and-zero-limits.md) says what an infinite or a zero limit means, and `plan` takes them since 2026-12-25; a finite limit outside the range is still refused. Otherwise the first version of the library and the one-axis binaries
take these limits and this duration cap; the binaries have their own specs.

## Checking input without planning

`validate_input(input, check_current_state_within_limits = false, check_target_state_within_limits = true)` returns
success, or `false` with a **reason**: the first rule broken, the field, and the axis. Rules are numbered and checked
in order. Within a rule, axes are checked lowest first, and on one axis fields are checked in the order
`p0, v0, a0, pf, vf, af, v_max, a_max, j_max, v_min, a_min`, then the global fields `t_min`, `δ` after all axes;
ignored fields are skipped (`δ` too when `Continuous`). Direct bounds name their own field; the settled-speed bound
uses both velocity and acceleration, is tested after the direct bounds of its rule, and names the acceleration field
(`a0` in rule 2, `af` in rule 3). The named axis is the first breaking that rule (none for a global field). It never
plans, never changes the controller, never applies the `7e3` duration cap, and reads the numbers as given (no stored
state, no `τ`, no recovery). In particular `t_min > 7e3` passes rule 1 and success does not promise that a
calculation succeeds: it may still return `ErrorTrajectoryDuration`.

| Rule | Checked | Condition |
|---|---|---|
| 1 | always | finiteness, positive limits, the structural supported range, `af = 0` when `j_max = +∞`, and the input rules of [limits-and-durations.md](limits-and-durations.md): `v_min, a_min` negative and in range (`v_min` excepted in velocity control), `t_min` finite and `≥ 0`, and with `Discrete` a finite `δ` in `[1e-6, 1e3]`; ignored fields excepted. State and target limit bounds are not checked here |
| 2 | current switch on | finite `j_max`: `a_min ≤ a0 ≤ a_max`; in position control `v_min ≤ v0 ≤ v_max` and (finite `j_max`) `v_min ≤ v0 + a0|a0|/(2 j_max) ≤ v_max`. With `j_max = +∞`, `a0` is ignored: position control checks only `v_min ≤ v0 ≤ v_max`, velocity control has no current-state bound |
| 3 | target switch on | `a_min ≤ af ≤ a_max`; in position control `v_min ≤ vf ≤ v_max` and (finite `j_max`) `v_min ≤ vf − af|af|/(2 j_max) ≤ v_max`. Velocity control ignores `vf` and has no velocity bound |

With symmetric limits these are the absolute bounds; `v_min = −v_max` and `a_min = −a_max` by default. Rules 2 and 3
check the **given** limits strictly (no `τ`, no effective limits and no recovery) and only when their switch is on;
rule 1 never checks them. A calculation instead accepts a current state past a bound by at most relative `τ` through
the effective limits, and one further out by a recovery ([start-outside.md](start-outside.md), with the few starts that it refuses); target bounds are
always errors. Thus validation's accepted state set is a strict subset of the calculation's accepted set; with both
switches on, success means the state and target pass the strict directional bounds, so a motion exists for every
displacement and a calculation from the numbers as given does not return `ErrorInvalidInput` (it may still return
`ErrorTrajectoryDuration`), and every limit holds on `[0, T]` (to be proved). A state validation rejects may succeed
by `τ` or recovery, while with a switch off a calculation may reject what `validate_input` accepted. A stricter,
two-sided current-state condition `|a| ≤ √(2 j_max (v_max − |v|))` rejects more states than rule 2; the comparison
with Ruckig lists it as a known difference.

## What a calculation reports

| Output | Meaning |
|---|---|
| `new_calculation` | true exactly when this `update` recalculated (rule 1) |
| `time` | `k δ`, rounded to nearest: the time since the last calculation |
| `jerk` | the jerk of the motion from `k δ` on, 0 when it has ended |
| `independent_min_durations` | per axis, its own least duration `Tᵢ*` from the planning state, without synchronization, `t_min` or discretization; `0` for a disabled axis. For an axis that keeps a rest of an old trajectory: the smaller of `Tᵢ*`, if it exists, and the time that rest still takes (the rest time if `Tᵢ*` does not exist) |

`get_first_time_at_position(trajectory, axis, position, time_after = 0)` returns the first time
`s = min { t ∈ [time_after, T] | p(t) = position }` of the trajectory's motion, or nothing if there is none. Whether
that set is empty is decided exactly, including a tangency; the returned time is within `ε s + η` of `s`. In position
control, if `position` equals `pf` exactly, `time_after ≤ T`, and no earlier time in `[time_after, T]` matches, the
result is the end time `T` (within the same error), even when the motion's `p(T)` is only within `E_p` of `pf`. A
non-finite `position`, a negative or non-finite `time_after`, or an axis out of range is `ErrorInvalidInput`.

## Guarantees

For every successful calculation from a valid input, with the effective limits and the exceptions of *The state a
calculation starts from*:

1. **Within limits at every instant** of `[T_r, T]` (`T_r = 0` without recovery), and recovery bounds 2–3 of
   limits-and-durations.md on `[0, T_r]`: every phase on `[T_r, T]` lies within the effective bounds
   `[a_min', a_max']` and, in position control, `[v_min', v_max']`, up to the solver's tight relative allowance
   from its own spec (around `10^-15 · limit`, not the old `10^-12`); hence on `[T_r, T]` the motion is at most
   relative `τ` (plus that allowance) beyond the **given** limits. A kept rest uses the old effective limits and
   the unchanged-or-looser given limits (rest paragraph), with `T_r = T_r,rest`; its remaining recovery on
   `[0, T_r]` satisfies recovery bounds 2–3 from the stored state. Every phase jerk satisfies `|j| ≤ j_max` on all
   of `[0, T]`. Each solver may promise a tighter bound.
2. **Continuity:** on `[0, T)` position and velocity are continuous; for finite `j_max` the acceleration is too. At `T`
   the trajectory changes to the held exact target of the sampling rule above, a step of at most `(E_p, E_v, E_a)`
   (`E_p = 0` in velocity control; acceleration component `E_a` only for finite `j_max`), the one exception. For
   `T = 0` the same step is from the current state at `0` to the held target used for `t > 0`. The motion starts at
   the planning state `x` exactly.
3. **Target reached:** `v(T)` is within `E_v` of `vf`, `a(T)` within `E_a` of `af` (finite `j_max`), and in position
   control `p(T)` within `E_p` of `pf`. `E_v, E_p, E_a` are scale-aware relative/ulp-floored bounds from the
   solver's spec (no fixed decimal such as `1e-8` that binary64 cannot hold at `1e9`; they grow with the values and
   extreme limit ratios); their explicit constants are targets fixed by the proof (below).
4. **Time-optimal:** `|T − T*| ≤ ε T* + η` with the row constants below, and `T*` is the least duration over all real
   motions under the effective limits. For a kept rest with equal back-in-limits time to the fresh plan
   (`T_r,rest = T_r,fresh`), guarantee 4 reads `T_rest ≤ (1 + ε) T_fresh + η`; if the rest is kept with
   `T_r,rest < T_r,fresh`, its recovery-priority duration is as defined in the rest rule, and if `P_fresh` does not
   exist guarantee 4 is vacuous. Recovery is excepted as stated in limits-and-durations.md; when no motion and no
   rest exist, the error table decides.
5. **Sensible duration:** `d ≥ 0`, `T ≤ 7e3`, and `T = 0` when the current state equals the target state.
6. **Samples are accurate:** for every finite `t ≥ 0` where `sample` succeeds, `|sample − exact state| ≤
   (β_p, β_v, β_a)`, where the exact state is `x` at `t = 0`, the motion on `0 < t < T`, and the held exact-target
   continuation on `t ≥ T` for `t > 0` (including `T = 0`); the `β` are explicit scale-aware functions of the input
   and `t` (proof targets below). So while the motion is on `(0, T)`, sampled velocity and acceleration are within
   their limits up to `β_v, β_a`.
7. **Extrema are true:** the returned minimum and maximum bound the motion's `p(t)` for every `t` in `[0, T]`,
   within `β_p`, and each is attained, within `β_p`, at the returned time. The held target of `sample` is excluded.
8. **Deterministic:** equal inputs and equal stored state give bitwise equal outputs on the same binary.
   [determinism-and-running-time.md](determinism-and-running-time.md#deterministic) states this exactly, with
   what is assumed of the processor. It is tested for the whole C interface and not yet proved for the library.
9. **Reports:** `independent_min_durations` within `ε` times its value defined above `+ η` (for a kept rest, the
   smaller of `Tᵢ*` and the rest time, or the rest time when `Tᵢ*` does not exist); `get_first_time_at_position`
   within `ε s + η`; `new_calculation`, `time`, and `validate_input` as defined above.

**Error-bound targets.** `ε, η, β_p, β_v, β_a, E_p, E_v, E_a` and the recovery constants in limits-and-durations.md
are **targets to be fixed by the proofs** until fixed in the contracts: each must be a finite, explicit, scale-aware
function of the input (and of `t` for the `β`), relative to the values and ulp/underflow-floored as in
[wide-limit-bounds.md](../docs/wide-limit-bounds.md), never a fixed absolute decimal below one ulp. For the four
solver rows the duration constants are known: velocity with `+∞` uses `ε = 2⁻⁵¹, η = 2⁻¹⁰⁷⁴`; velocity with
finite `j_max` uses `ε = 2⁻⁵², η = 3·2⁻¹⁰⁷⁴`; position with `+∞` uses `ε = 2⁻⁵², η = 3·2⁻¹⁰⁷⁴`; position with
finite `j_max` uses `ε = 2⁻⁵², η = 2⁻¹⁰⁷⁴/j_max`. Sampling `β`, endpoints `E` and the
general, rest and first-time constants are targets fixed by the proofs; until fixed, the inequalities are proof
obligations, not numeric promises.

## Proof obligations

Over the reals unless stated. Obligation 3 is proved for the controller above, for the samples it returns; none of the
others is proved yet.

1. **A tail is a motion.** For a motion of duration `T` and `0 ≤ t ≤ T`, its restriction to `[t, T]` is a motion
   from the state at `t` to the same target.
2. **Replanning agrees with the plan.** If `T*` is the optimum from `x0`, and `x(t)` is the state at `t` on an optimal
   motion, then the optimum from `x(t)` to the same target is `T* − t`. Proof sketch: obligation 1 gives `≤`; a
   faster motion from `x(t)`, joined after the first `t` seconds, would beat `T*`. (Joining keeps the jerk bound
   because both sides have the same acceleration at the junction.)
3. **The loop without new input** returns the states of one trajectory (guarantee 6) at `δ, 2δ, …`, reports
   `Finished` at the first `k δ ≥ T`, and never recalculates.
4. **Extrema:** the candidates above contain a minimizer and a maximizer.
5. **Tolerance:** under the per-side effective limits, a solver adds no excess of its own beyond its tight relative
   allowance from its spec (rather than the old `(1 + 1e-12)` times its input limit, which was not enough when the
   input is already an effective limit); only the state-acceptance tolerance `τ` permits a state past a given limit.
6. **The rest of a trajectory** satisfies guarantees 1–3 using the old effective limits on `[T_r,rest, T_rest]` when
   the given limits are no stricter and the target and timing conditions hold; a tail of the old recovery satisfies
   recovery bounds 2–3 from the stored state on `[0, T_r,rest]`; the fresh plan without `t_min`, the back-in-limits
   priority, the duration-tolerance tie rule and the zero-rest rule hold. The rest comparison uses the computed fresh
   duration within its `ε T + η` guarantee, not an exact comparison with an algebraic `T*`; `t_min` is never applied
   again for an unchanged target when not raised, so an unchanged target always arrives.
7. **Stored state:** the solvers must start from it exactly at the old `k δ` (or the held target); `k` is unchanged by
   errors, and no previous successful sample means no stored state. It is not binary64, and the existing binaries take
   only binary64.
8. **Float level:** guarantees 1–9 for the compiled library, with the explicit target constants fixed, including the
   exact `pf − p0`, sampling, extrema, exact existence decisions for within-limit motions and `k`/`t_min` feasibility,
   and totality over all bit patterns.

## What must be trusted

Two deliverables ship side by side: the verified control program, with a verdict on its MIR, and an
importable C++/Python library that carries the proved contracts of `motion` but **no verdict on the shared
library**. The latter is labelled as such, so users know which artifact has the whole-program proof. The C
and C++ wrappers, the Python `ctypes` binding, the C calling convention, and the caller's use of the result
are outside the proofs unless proved otherwise. The README's trust section must list exactly which code is
unverified.

## Cases to test

Each row is checked in exact arithmetic on the returned phases.

| Case | Expected |
|---|---|
| position, `0 → 1`, at rest, `v_max = a_max = 1`, `j_max = ∞` | `T = 2`; extrema `p = 0` at `t = 0`, `p = 1` at `t = 2` |
| position, `pf = p0`, `v0 = 1`, `vf = 0`, `v_max = a_max = 1`, `j_max = ∞` | overshoots to `p0 + 0.5` at `t = 1` and returns; `T = 1 + √2` |
| current state equals target, at rest | `T = 0`, `Finished`, state unchanged |
| loop on each of the four solver rows until `Finished`, feeding the whole sample back | one calculation only; every sample within limits; last state on target |
| the same loop, target changed halfway, settled speed within `(1 + τ) v_max`, new target valid | one more calculation, from the stored state, without an error |
| the same loop, current position perturbed by 1 ulp | a recalculation |
| jerk-limited, on the ramp into a cruise at `v_max`, target moved farther | accepted; planned from the stored state |
| late in a trajectory arriving at `vf = v_max` with `af > 0`, `a_max` doubled, target unchanged | success, `T` at most the old remaining time |
| late in a trajectory, target unchanged, `t_min` raised or `Discrete` switched on mid-motion | rest not kept; new plan meets new timing or `ErrorInvalidInput` |
| a current state past a limit by less than `τ` relative; by `1e-9` relative | accepted; a recovery ([start-outside.md](start-outside.md)) |
| `validate_input` with each pair of switches, one broken rule at a time | the reason names that rule, field and axis |
| `validate_input` with two broken fields on one axis | names the earlier field in the declared field order |
| `new_calculation` and `time` over a loop with one target change | true on the first and the changed cycle; `time = k δ` |
| `independent_min_durations`, one axis | equals `T` when there is no `t_min`, discretization or kept rest; for a kept rest, the smaller of `Tᵢ*` (if it exists) and the rest time |
| `get_first_time_at_position` at a tangency, a repeated position, `pf` itself at `T`, one never reached, after `time_after` | the first time, or nothing; `pf` with no earlier match returns `T` |
| `sample` at `0` (including a zero-length first phase), at every phase boundary, at `T`, beyond `T` | matches the rules above; after `T` the exact target continuation, with no drift |
| every row of the error table, plus NaN, `±∞`, `−0.0`, subnormals, range ends | the listed code; output unchanged |
| random bit patterns in every field | an error or a success that passes the applicable guarantees ([start-outside.md](start-outside.md)'s where it recovers); never a crash |
| velocity control from `v0 = 5000` to `vf = 0`, and a large finite `p0` | accepted, no `ErrorInvalidInput` |
| `p0 = 1`, `pf = 1e-20`, whose f64 difference is inexact | planned for the exact `pf − p0` |
| acceptance: a C++ and a Python program drive a simulated joint | every commanded state passes guarantees 1 and 3 |

## Open questions

- **Noise.** A measured state differs from the expected one in the last bits or by sensor noise. The library then
  recalculates, and near a jump of `T*` may command a long detour, or, past a limit by more than `τ` or with no motion
  left, an error. Only exact feedback of the samples is protected. With `t_min`, a changed target or a raised `t_min`
  restarts `t_min` from now; with a measured state that keeps changing each cycle and a target/`t_min` that keeps
  requiring it, the axis can be held back forever and never arrive.
- **Size of the stored state.** Each replan from the stored state adds digits to the exact numbers, without bound over a
  long run. How to keep it in bounded memory, and give it to a solver, is not known.
- **After `T`.** Constant acceleration is simple and exact, but leaves the limits if `af ≠ 0`. Returning a braking
  motion instead is possible with [brake-1dof.md](brake-1dof.md). This behavior has not been compared with Ruckig.
- **The bounds `β`, `E_p`, `E_v`, `E_a` with large positions** are targets to be fixed by the proofs
  (*Error-bound targets*). They must be relative/ulp-floored: a position near `1e9` has an ulp of about `1.2e-7`,
  so `β_p` cannot be a fixed `1e-8` there; `docs/wide-limit-bounds.md` gives achievable forms for the existing
  solvers.
- **Packaging (decided).** The importable C++/Python library ships without a verdict, labelled as such, beside
  the verified control program; see *What must be trusted* and `docs/calling-from-python-and-cpp.md`. A program
  spoken to over a pipe alone would not meet the real-time goal.
- **Time per call** has no proved bound. A real-time loop needs one; at least a measured one.
  [determinism-and-running-time.md](determinism-and-running-time.md#a-limit-on-the-steps-of-a-call) states a limit
  on the steps of a call, which is not a time, and lists the measured times. What is proved is a number of
  probes, for some searches, for sampling and for a stop.
- **Ranges.** The general jerk-limited solver keeps speed and end errors within a relative `2⁻⁴³`, not a few `2⁻⁵²`.
  Under the accepted range, a state late in a long motion can have a remaining stopping time above `7e3`, making a
  replan `ErrorTrajectoryDuration`; the same can happen after a recovery. The displacement no longer has the old
  `|pf − p0| ≤ 1e4` cap; the sample error bounds at large positions are targets to be fixed by the proof. Error
  tolerances are now relative/ulp-floored per the related specs: at limits near `1e9`, relative limit allowances are
  around `10^-15 · limit` rather than `10^-12 · limit`, and fixed `1e-8` decimals are replaced by scale-aware bounds
  (see `docs/wide-limit-bounds.md`). The one-axis binaries have the new range and bounds.
