# The fastest recovery from a state outside the limits

The crate finds [the way back within the limits](../../docs/math.md#the-way-back) over its whole range: any finite state `(v0, a0)`, limits
per direction with sizes in `[1e-6, 1e9)`, a velocity range that holds a ramp from either acceleration limit to
zero, and recoveries of at most `7e3 s`. Everything else is refused with `ErrorInvalidInput`, `ErrorVelocityRange`
or `ErrorTrajectoryDuration`.

The binary reads `id recovery v0 a0 v_min v_max a_min a_max j_max` and prints `id ok d1 d2 k v_end a_end`, or the
error name followed by five zeros. The acceleration changes with the jerk `k` for `d1` and is held for `d2`; `k` is
`−j_max` for a falling ramp and `+j_max` for a rising one. The last two fields let the checker reproduce the
program's binary64 replay.

Nothing calls the crate yet but its text program: it is not part of the library (`motion`, `ffi`).

## What the proof covers

[`recover`](src/solve.rt) is total on any seven binary64 words; it has no precondition. Its contract,
`specs.Answer`, gives each input exactly one kind of answer:

* `ErrorInvalidInput` exactly when the words are not valid inputs (`specs.Inputs`).
* `ErrorVelocityRange` exactly for valid inputs whose velocity range is not wide (`specs.Wide`).
* `ErrorTrajectoryDuration` only for valid inputs with a wide range whose least recovery, over all real recoveries,
  takes more than 7000 s.
* A profile only for valid inputs with a wide range, with `Safe` and `Fastest`; then the least recovery takes at
  most 7000 s.

So a program that refuses a valid input, accepts a recovery that is too long, or returns the wrong error does not
meet it. Parsing, printing and the diagnostic replay are outside the contract.

* `Safe` has two parts, both for the state and limits as given, or for their mirror image when the flag says
  rising, and both in exact real arithmetic on the returned words.
  * [`Physical`](specs/Checks.antt) is about the motion that the words make: both phases are nonnegative and
    finite, their sum is at most 7000 s, a state within the limits gets zero time, the bounds of a recovery on the acceleration and the speed hold
    exactly at the end of the ramp, and the end state is within the limits up to allowances. The
    allowances are multiples of `gap(x) = 2⁻⁵² x + 2⁻¹⁰⁷⁴`, what rounding can have taken from a returned phase `x`:
    `slip = j·gap(d1)` for the end acceleration and `tol = (|a₁| + slip)(2 gap(d1) + gap(d2)) + slip·d2` for the end
    velocity and the settled speed. They follow the change that the ramp really makes and the acceleration that the
    profile really ends with; no limit and no other number of the input enters them.
  * `Pinned` says that the ramp and the hold are, each on its own, those of an exact fastest recovery rounded down:
    there are real `r*, h*` whose ramp and hold end within the limits with no allowance and take no longer than any
    recovery (`Exact`), with `d1 ≤ r* ≤ d1 + gap(d1)` and `d2 ≤ h* ≤ d2 + gap(d2)`.
* `Fastest` compares the exact sum `T` of the two words with the attained real minimum `T_r`
  ([`IsLeast`](specs/Motion.antt)): `|T − T_r| ≤ 2⁻⁵² T_r + 2·2⁻¹⁰⁷⁴` and `T_r ≤ 7000`. `T_r` is least among all
  pairs of functions that are recoveries (`Recovers`), not among profiles of the program's shape.

**What a review of the first contract found.** `Physical` then had its allowances relative to
`big = max(|a0|, a_max, |a_min|)`, and only the total duration was compared with the optimum. With one large limit
in the input and a small excess, the allowance was larger than the whole correction, so time could be moved from
the ramp to the hold or the ramp could go the wrong way: for `(v0, a0) = (0, 1.39e-6)` with `a_max = 1e-6`,
`a_min = −9e8` and `j = 5e8`, a program that never ramps and holds for `T_r` met the contract, 39 % above `a_max`.
The earlier sentence here, that a profile which never moves, stops early or goes the wrong way ends outside the
allowances, was false. The seven wrong answers of the review are planted faults of the checker's tests (`FAULTS`):
each met the first contract, and each now fails `Physical` alone and `Pinned` alone.

Why both parts. `Physical` alone still lets a little time move between the phases where the end state is flat in
it: for a ramp that ends through zero on `v_max`, holding the last `δ` seconds instead moves the end velocity by
`j δ²/2` only, inside `tol` up to `δ` of about `1e-8` of the ramp. `Pinned` closes that, since each phase is
compared with its ideal value. `Pinned` alone would say nothing direct about the motion of the returned numbers.

* `Plain` fixes what the words of a phase may be: they have no sign, so no phase is `−0.0`, and a state within the
  limits gets two zeros and the flag for falling. `Answer` reads the words only as numbers, and a wrong program that
  returns `−0.0` met it ([`tests/attacks/recovery`](../../tests/attacks/recovery/src/lib.rt)).

One thing `Answer` leaves open is that the exact fastest recovery of the ramp-and-hold form is unique: it is, the checker
compares with the one of [the table](../../docs/math.md#the-way-back), and `Answer` only says that the returned phases are the rounding of one.
It also leaves open the flag of a hold from an acceleration limit, which has no ramp: it changes nothing in the motion.

**One result per input.** The clause `exact` closes both as far as the bits go: the result is `specs.answered` of the
seven words ([`specs/One.antt`](specs/One.antt)), refusals and the flag included. It says which bits come back from this
version, and nothing about motions. The proof ([`proofs/One.antt`](proofs/One.antt)) starts from `Falls`, `Stays` and
`Fallen`, the clauses of the private functions, and shows that one result meets them. For a search that is so because the value of a
binary64 word grows with the word: the test holds up to one word and fails after it, so one word fits `Bracket`, and
the floating-point guess drops out. `search` therefore requires that the factor of the word is not negative, and
`descend` the signs of the limits. [`tests/attacks/recovery`](../../tests/attacks/recovery/src/attack.rt) keeps a
program with the other flag, which met `Answer`.

**Steps.** `search` returns the number of its probes beside the word, with the clauses `count` (it is the number that the
probe rule takes to that word) and `most`: at most 93. The proof is the shared one of
[`ramps`](../ramps/lemmas/Search.antt). `recover` runs at most two searches and drops the counts.
That the count is the work done is read from the body, which adds one per call and has no loop. The body changed for
this by one addition per probe. **The work of one probe has no proved bound**: it decodes a word, multiplies, adds and compares
exact numbers of `ramps`, whose loops run over limbs that no contract counts.

### The proof

[Motion.antt](proofs/Motion.antt) is the mathematics over the reals. A competitor is any acceleration `f` and
velocity `v` with the jerk limit between any two times and `v` the integral of `f` by comparison with affine
functions (`Step`). `least` shows that a plan `(r, h)` (a ramp at full jerk, then a hold) which ends within the
limits is a recovery, and each of `ramp_least`, `steep_least`, `through_least` and `held_least` shows that no
recovery is shorter than the plan of its shape: the acceleration cannot fall faster than the ramp, the bound on the acceleration keeps
it at or above `a_min`, and integrating those two facts bounds the velocity that any competitor has lost by a time
`t`. `reflect` carries recoveries to the mirror image. `rest` and `still` are the state within the limits.

[Bridge.antt](proofs/Bridge.antt) joins this to the words. The program decides the shape with exact rationals
(`specs.Fallen`) and finds each phase as the largest binary64 word not above its ideal time (`Bracket`, from
[`ramps`](../ramps/NOTES.md)). `spacing` bounds the gap to the ideal time, `physical` turns the gaps into the
allowances, `pinned` keeps the ideal phases beside the words, and `forward`, `backward` (the mirror image) and `resting` give `Answer` for the three ways out of
`recover`. [Lib.antt](proofs/Lib.antt) discharges the three goals of `recover` with them.

The statement over the reals was first proved in Lean (`Recovery.recoveryTime_isLeast`,
[`RecoveryCases.lean`](../../lean/Trajectories/RecoveryCases.lean)); the AnTT proof is written again from the spec,
with the same cases, and no theorem is carried over. AnTT's `Recovers` admits every recovery
of Lean's: the speed there is the integral of the acceleration.

## Arithmetic

The exact numbers, the comparison and the search are those of [`ramps`](../ramps/NOTES.md): inputs are dyadic
rationals over 64-bit limbs. `falls` decides which way the recovery goes, and `descend` which of the four shapes
it has and whether it is longer than 7000 s, all with exact comparisons. With `w = 2j(v − v_max) + a²`,
`u = 2j(v − v_min) + a² − a_max²` and `s = 7000 j`, for a state that falls:

| Shape | When | Longer than 7000 s when |
|---|---|---|
| steep: to `a_max`, held until `v_min` | `a > a_max`, `u ≤ 0` | `2 a_max (a − a_max) − u > 2 s a_max` |
| only the acceleration | `a > a_max`, `u > 0`, `w ≤ 0` | `a − a_max > s` |
| through zero, ending on `v_max` | otherwise, `w ≤ a_min²` | `s − a < 0`, or `w > (s − a)²` |
| to `a_min`, held until `v_max` | otherwise | `2 \|a_min\| (a − a_min) + w − a_min² > 2 s \|a_min\|` |

A state that does not fall is tried in its mirror image (state negated, limits negated and swapped); if that does
not fall either, the state is within the limits and the answer is two zeros.

Each phase is then searched among the nonnegative binary64 words up to the encoding of 2⁴⁴. A probe is one exact
comparison: linear for a ramp to a limit and for a hold, and a comparison of a square with `w` after a sign check
for the ramp through zero. A floating-point [guess](src/guess.rt), about which nothing is claimed, chooses where to
probe. There is no tolerance test.

## Errors

Each phase is the largest word not above its ideal time, so `T ≤ T_r`.

* **Duration.** Each of the two words `x` is short by at most `gap(x) = 2⁻⁵² x + 2⁻¹⁰⁷⁴`:
  `|T − T_r| ≤ 2⁻⁵² T_r + 2·2⁻¹⁰⁷⁴`.
* **Acceleration.** The ramp's rounding `d ≤ gap(d1)` leaves the acceleration `j d ≤ slip` above its ideal end.
  The acceleration never passes below `a_min`, and it ends above `a_max` by at most `slip`. A ramp is at most
  7000 s long, so `slip` is at most `7000·2⁻⁵² j`; the largest `|a0|` that gets a profile at all is near `7e12`
  (7000 s at a jerk below `1e9`).
* **Velocity.** With `g ≤ gap(d2)` the rounding of the hold, the end velocity differs from the ideal one by
  `−d·(a₁ + a₁*)/2 − g·a₁* + j·d·d2`, where `a₁* = a₁ − j d` is the ideal end acceleration. Both accelerations are
  at most `|a₁| + slip` in size, which gives `(|a₁| + slip)(gap(d1) + gap(d2)) + slip·d2`. The settled speed adds
  `a₁|a₁| − a₁*|a₁*| ≤ 2(|a₁| + slip)·j d`, one more `(|a₁| + slip)·gap(d1)` after the division by `2j`.

## Verification

`bazel build //recovery/...`, which also proves `ramps`, passes on x86-64 Linux (under emulation on an arm64 Mac, in
Docker) with the pinned Rattle commit, compiler and Bazel of
`.github/workflows/rattle.yml`, run directly and not on a CI runner. The crate has no axiom, no unproved module and
no proof-skipping target; [`rattle_proofs.sh`](../../.github/rattle_proofs.sh) lists it, and its public statement is
recorded in [`statements/recovery.txt`](../../statements/recovery.txt).

Planted faults. Each of these fourteen changes to [`solve.rt`](src/solve.rt), one at a time, makes the build fail:

* two zeros for a state that falls (a program that never moves);
* the two phases swapped (it holds for the time of the ramp);
* the flag for rising on a falling recovery, and the flag for falling on a rising one;
* in the shape with a hold: a ramp that stops at zero and not at `a_min`, no hold, and no ramp;
* `ErrorInvalidInput` for a state within the limits, and `ErrorTrajectoryDuration` for every falling recovery;
* a ramp of one word for a state within the limits;
* a cap of 7001 s;
* testing `a_max` twice and `a_min` never for the width of the velocity range;
* taking a state with a negative acceleration and a velocity above `v_max` as not falling;
* a ramp down to `a_min` where a shorter ramp through zero ends on `v_max`.

A failed build shows that the present proofs need the line. That no proof could exist for a wrong program is the
argument about the contract above; for the seven wrong answers of the review it is checked with exact fractions,
clause by clause, in [`tests/test_recovery_checker.py`](../../tests/test_recovery_checker.py).

```sh
# rattle service, with the Rattle sources at build/rattle-src
(cd rattle && bazel --host_jvm_args=-Xmx3g build --local_resources=memory=5000 //recovery/...)
# py service
python tests/check_recovery.py cases > build/recovery.txt
# rattle service
rattle/bazel-bin/recovery/recovery_cli < build/recovery.txt > build/recovery.out
# py service
python tests/check_recovery.py check build/recovery.txt build/recovery.out
python -m unittest discover -s tests -p 'test_recovery_checker.py'
python tests/check_recovery.py ruckig build/recovery.txt > build/recovery_moves.txt
# host
docker compose run --rm -T ruckig < build/recovery_moves.txt > build/recovery_ruckig.txt
# py service
python tests/check_recovery.py against build/recovery.txt build/recovery.out build/recovery_ruckig.txt
```

Results on the built binary, with exact fractions and exact signs of `p + q√x`
([`tests/check_recovery.py`](../../tests/check_recovery.py)):

- All 20,080 generated cases have the right answer: 9,709 recoveries (4,827 falling, 4,882 rising), 2,289 states
  within the limits, 1,032 invalid rows, 2,534 narrow velocity ranges and 4,516 recoveries longer than 7000 s. For
  each recovery the checker tests `Physical` on the motion of the returned numbers, each phase against the closed
  form within `gap` (`Pinned`), the bound of `Fastest`, and that the printed end state is the binary64
  replay.
- 200,080 cases of another seed (`cases 200000 7`): none wrong.
- After the clauses `exact` and `most` were added: the same output bytes as the program before on the 20,080 cases, on the
  200,080 of the other seed, and on 200,000 cases with excesses down to `5e-324` next to limits near `1e9` and `1e-6`, on which the
  checker finds none wrong.
- The 23 unit tests of the checker pass. They hold the wrong answers of the review as planted faults, time moved
  between the ramp and the hold, and for the comparison with Ruckig: empty, missing, repeated and malformed rows,
  runs that are all errors, a trajectory within the limits before the least time, and excesses on the wrong scale.
- Ruckig, through its public interface, on 7,628 runs from 3,814 of the cases: wherever it returns a trajectory
  (7,253 runs), the trajectory is within the limits from `T_r` and keeps the jerk limit and the bounds of a recovery at the
  samples; 375 runs return its error `−110`. The table and what the sampling can miss are
  [here](../../docs/ruckig-comparison.md#the-way-back-from-outside-the-limits).

End to end, reading and writing text included, the binary takes 17 µs a case on the 200,080 cases, x86-64 emulated
in Docker on an Apple Silicon Mac (one run; nothing here bounds the time of a call).
