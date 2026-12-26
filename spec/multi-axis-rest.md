# Spec: many axes from rest to rest, under velocity, acceleration and jerk limits

`n ≥ 1` axes start and end at rest with zero acceleration. Axis `i` moves a signed distance `dᵢ` under its own
limits `vᵢ, aᵢ, jᵢ`. This is the rest-to-rest case of [sync-ndof.md](sync-ndof.md) (`v0 = vf = a0 = af = 0`), where
no duration above an axis's fastest one is blocked: a fastest motion, slowed down, is still within the limits. So the
synchronized optimum is the slowest axis's own `T*`, and any axis can be stretched to it.

Over the reals that paragraph is a theorem in Lean (`SyncGeneral.sync_isLeast_of_rest`). **The program's contract does
not rest on it, and says less:** what is proved of an answer is below. In `together` the durations of an answer agree
within a factor `1 + 2u` (guarantee 3). Motions of one exactly equal duration of at most `7000 s` do exist then: an axis
can wait at its target (`common-duration`, proved in AnTT from the contract in
[`tests/attacks/multi_axis`](../tests/attacks/multi_axis/proofs/Stopped.antt)). The program is
[`rattle/multi_axis`](../rattle/multi_axis/), which calls the proved one-axis solver of
[position-jerk-1dof.md](position-jerk-1dof.md) (`rattle/position_jerk`).

## Two modes

- **`together` (time synchronization).** Each axis is solved on its own, `T` is the longest duration, and each
  axis's times `(r, h, c)` are stretched to `T`. The optimum is over *all* motions of the axes.
- **`straight` (phase synchronization).** The axes stay on the straight line from start to target in joint space.
  One move of the path is solved, over the longest distance `D = max |dᵢ|`, under the limits that the line allows:
  `v = min vᵢ D / |dᵢ|`, and likewise `a` and `j` (axes with `dᵢ = 0` set no limit). The times are shared and each
  axis has its own jerk. The optimum is over motions *on the line*, which can take longer than `together`.

## Input and output

The input is one `(distance, v_max, a_max, j_max)` per axis, in binary64. The caller subtracts start from target;
the rounding of that subtraction is outside the contract. The output is one profile `(r, h, c, k)` per axis in the
input's order, with the phases of the one-axis spec: durations `r, h, r, c, r, h, r` and jerks
`k, 0, −k, 0, −k, 0, k`, where `k` has the sign of the distance. An axis holds still after its profile ends.

`T*`, lengths and limits below are exact real or rational values of the binary64 numbers; `u = 2⁻⁵³`.

## Accepted input and errors

| Input | Range |
|---|---|
| number of axes | at least 1 |
| `distance` | finite |
| `v_max, a_max, j_max` | `[1e-6, 1e9)`, as for one axis |

- `ErrorInvalidInput` exactly when an input is outside this table. It comes before any duration error.
- `together`: `ErrorTrajectoryDuration` exactly when some axis's `T*` exceeds `7000 s`, so that no synchronized
  motion of `7000 s` or less exists.
- `straight`: an `ErrorTrajectoryDuration` means that no motion on the line takes `7000 · (1 − 2u)` or less. An
  answer comes with a motion on the line of at most `7000 s`. In between (a relative band of `2u`, from rounding the
  line's limits to binary64) either may happen.

**Why the band stays**, although one joint on its own is refused exactly when its `T*` is above `7000 s`: the limits of the line, `min vᵢ D / |dᵢ|` and the like, are in general no binary64 numbers, and the
one-joint solver takes binary64 limits. Rounded down they keep every joint within its own limit, and make the line's least time longer by up to the band. Rounding up would let a joint pass its limit. Closing the
band needs a one-joint solver over limits that are fractions, a second solver for at most `1.6e-12 s` at `7000 s`.

## Guarantees of an answer

0. **An answer always comes.** `together` and `straight` return for every input, without a panic (`#[total]`). No running
   time is proved, only that each search tries at most 93 words. The work for one word has no proved bound: the tests of the 4 caps, or of
   `n` along a line, on exact numbers whose length no contract states. Nor have the recursions of the exact numbers of
   `position_jerk`, which finds the fastest motion of each axis. Without this a function that loops forever would keep every promise below
   ([`tests/attacks/multi_axis`](../tests/attacks/multi_axis/)).
1. **Within limits, at every instant.** `|k| ≤ j_max` exactly, the peak acceleration `|k| r ≤ (1 + 5u) a_max` and the
   peak velocity `|k| r (r + h) ≤ (1 + 5u) v_max`. Over every phase the acceleration stays within `±|k| r` and the
   speed within `[0, |k| r (r + h)]`, in the direction of the distance. `r, h, c ≥ 0`.
2. **Rest to rest, on target.** Each axis ends with zero velocity and acceleration at
   `x = k r (r + h) (2r + h + c)`, which never passes the target (`|x| ≤ |distance|`) and is short of it by at most
   `17u |distance| + 2⁻¹⁰³⁵`, relative to the axis's *own* distance (`specs.Arrives`, the contract `arrives`).
   - The contract `answer` alone only says `1.1e-8 + 2⁻⁴⁸ D`, where `D` is the longest `|distance|`. That let an axis
     with a short move stand still for the right time: every axis with at most `1.1e-8` to go, and an axis with `0.02`
     to go next to one with `6e12`. [`tests/attacks/multi_axis`](../tests/attacks/multi_axis/) proves both.
   - `2⁻¹⁰³⁵` is needed: over `6900 s`, a move of `1e-315` needs a jerk below the least positive binary64 number.
3. **Common duration.** `straight`: all axes have the same `(r, h, c)`. `together`: there is a `T` such that every
   axis with a distance to go takes between `T` and `(1 + 2u) T + 2⁻¹⁰⁷⁰`.
   In both modes an axis takes no time exactly when its `distance` is 0 (`specs.Lasts`, `specs.Arrives`), so if no
   axis has any, the answer lasts exactly `0 s`. (Stated since 2026-12-24: the bound in 4 alone allows `2⁻¹⁰⁷⁰ s` there.)
   Every duration `4r + 2h + c` is at most `7000 · (1 + 2u) + 2⁻¹⁰⁷⁰`.
4. **Time-optimal.** Every axis's duration is at most `(1 + 20u) T' + 2⁻¹⁰⁷⁰`, where `T'` is the duration of any
   motion of all the axes (`together`), or of any motion on the line (`straight`), within the limits.
5. **One result per input.** The result is a function of the arguments that the crate's specs define (`together_of`,
   `straight_of`; the clause `exact`), refusals included. Reason: items 1 to 4 are allowances, so two results could meet
   them all: an axis that is not the slowest could start harder and cruise longer, and a time of 0 could be -0.0
   ([`signed_zero`](../tests/attacks/multi_axis/src/wrong.rt)). So
   [equal input bits give equal result bits](determinism-and-running-time.md#deterministic). The item adds no promise about
   the motion, and nothing is promised about bits across versions. Added on 2026-12-24.

The stated tolerances are loose on purpose: nothing here depends on the float arithmetic that chose a value. Every
returned time and jerk is compared with its bound in exact dyadic arithmetic, and it is found by a search
over binary64 words: the last one within the bound, or the first one that reaches it. Which words the search probes
on the way, such as a floating-point guess first, does not change the answer.

## The program, for tests

`multi_axis_cli` reads one case per line and writes one result per case. Blank lines and lines that start with `#` are
skipped.

```
in:   id together|straight n  (distance v_max a_max j_max) × n
out:  id ok n  (r h c k) × n
      id ErrorInvalidInput 0
      id ErrorTrajectoryDuration 0
```

`multi_axis_cli --time-solver R` reads the same lines, plans every case `R` times and prints the time.
