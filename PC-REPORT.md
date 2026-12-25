# Report: contract attacks, third round (`pc/contract-attack-3`)

From main 780cde7.

## Found and closed

1. **`position`, for a requested duration, took any ramp that covers the distance.** `starts_harder` answers `d = v = a = 1`, `t = 2.5` with
   the full acceleration 1 for 0.5 s, where the program holds 2/3 for 1 s. It met `checked` and `least`, every clause of `run_case`.
2. **`position`, for a requested duration and a distance below 2⁻⁷⁴, took a profile that does not move** (`rests`: `d = 2⁻⁸⁰`, `t = 1`). The
   program moves there.

Both are proved against the older clauses and their tests show the wrong answers (`tests/attacks/position`). A new clause `exact` on `fits`,
`fastest`, `with_duration`, `run_case` and the private `min_float` gives the result as a function of the inputs, so it refuses these and any other answer. It
is proved of the real program (`rattle/position/proofs/One.antt`). No clause was removed or weakened and no program changed. The library asks
`position` only for the fastest motion, so neither wrong answer could reach a caller of the library.

## No wrong program found

- **The control loop for one joint** (`controller`, `update`, `protective_stop`, `release`). `tests/attacks/controller/proofs/Refused.antt` proves
  nine statements for every program that meets the contracts: among them no change on an error, no needless plan, no stale motion, no early
  `finished`, a stop that does not depend on the input, and no needless refusal of a stop from a state within the limits.
  One freedom is left: the contract of `controller` does not say which request and motion a new controller holds. `idle-forgets` proves that no
  accepted answer depends on it.

## Other sessions

- `pc/one-answer` pins velocity, scurve, position_jerk, multi_axis, brake and recovery to one answer, and works on `motion` and `controller`. Its
  session has agreed that `position` is done here. Both branches edit `spec/determinism-and-running-time.md` and `tests/attacks/README.md`: expect a small
  conflict there.

## Tested

In Docker, with programs built from this branch: `bazel build //...` with all proofs; the statements of 18 crates match `statements/`; all 15 attack
packages; `.github/rattle_proofs.sh check` and its own test; all unit tests of `tests/`; 36 checkers of the programs, those against Ruckig
included. All pass. (`range_test.py edges` for position and scurve says "no optimality edges": those two have none.)

## Not done

- The GitHub CI, `tools/release.py`, the Lean proofs, `tests/pattern_refused.sh` and the stress scripts were not run.
- The recursions of `rattle/position/src/nat.rt` have no clause `exact`; the results of the four functions above do not depend on their limbs.
- The motions behind the control loop are those of `plan` and `stop`: what is open for them is in `tests/attacks/README.md`.
- `fixed_duration` and `moving_axes`: the open points of `tests/attacks/README.md` are unchanged.
