# One joint in exactly the given duration

`check::fixed` moves one joint from `(0, v0)` to `(d, vf)` in exactly the duration `t`, with zero acceleration at both
ends, or refuses. [spec/fixed-duration.md](../../spec/fixed-duration.md) says in words what `specs/` says in AnTT.
Everything is proved: no axioms, no unproved modules.

**The answer** is the binary64 words `(e, r, h, q, g, down)`: wait `e`, ramp `r, h, r`, cruise, ramp `q, g, q`. The cruise
is what the other phases leave of `t`, so the duration is `t` by definition.

**The promise,** `Fixed`: the row stays within the limits at every instant and ends within the tolerances of the target
(`Row`), and `t` has room for the speed change (`HasRoom`): some motion of exactly `t` goes from `v0` to `vf`. Without
`HasRoom`, standing still would be a right answer in no time when `v0` and `vf` differ by less than the tolerance. The
position tolerance of `Row` is `2⁻⁴⁶ v (t + 2⁻¹⁰²²)`, a share of what a joint at its speed limit covers, so a `v` far beyond
what the joint can reach makes it coarse. `Measured` says that the row is also one for the limit `4 w`, for every speed `w` that
is at least `|v0|`, `|vf|` and `|d| / t`: its error is a share of the move, `2⁻⁴⁴ · max(|v0| t, |vf| t, |d|)`. A refusal says that no
motion ends within `2⁻⁴⁷ |v0| t`, `2⁻⁴⁷ |vf| t` or `2⁻⁴⁸ |d|` of `d` (`Margin`).

**How it is found** (`src/solve.rt`), with every comparison in the exact arithmetic of `position_jerk_state::nat`:

1. One index `i` stands for a whole ramp: the word of its rise up to the last one within the acceleration limit, then
   the word of its hold.
2. `climb` bisects for the last ramp that fits the time and the speed limit and, once its peak is above `vf`, does not
   end beyond `d`. `probe` pairs each with the last ramp down that does not end below `vf`.
3. The climb ends short of `d` by more than `2⁻⁴⁶` of its own top speed (`pace`) times `t`: refused as `Far`. Beyond `d` (it is still below `vf`): `wait`
   first, if waiting gets the end back to `d`. If not, climb in the mirror image, and refuse as `Near` if that ends short.
4. `guess.rt` says in floating point where to look first. Nothing is claimed about it.

**The proof,** in reading order:

| File | What it shows |
|---|---|
| `lemmas/Scurve`, `Peak`, `Envelope`, `Farthest` | a motion of duration `t` that covers `d` has a peak speed whose profile covers `d` too |
| `lemmas/Reach` | the same as a certificate (`Cert`), and no gaps between two durations that are blocked for one reason |
| `lemmas/Words`, `Ramps`, `Climb`, `Close` | neighbouring words are close, so the neighbour of the last ramp that fits decides about all peaks, within a share of `v t` for any `v` that the climb does not pass |
| `lemmas/Drive` | five numbers that add up are a motion within the limits at every instant |
| `lemmas/Exact`, `Outcome`, `Cases`, `Start` | the exact numbers of the program mean the real ones, one lemma for each way it ends |
| `lemmas/Pace` | a climb for the limit `v` is also one for its own top speed, so every comparison is a share of that |
| `lemmas/Measure` | that top speed is at most four times the speed that the move asks for |
| `lemmas/Truth` | a refusal excludes every motion within the margin of the target |
| `lemmas/Turn` | the shortest ramp and a cruise are a motion from `v0` to `vf`, so a duration has room exactly when it is not too short |
| `lemmas/Gaps` | the same for all real durations between two binary64 numbers, for [`moving_axes`](../moving_axes/NOTES.md) |

## Tests and time

[`tests/attacks/fixed_duration`](../../tests/attacks/fixed_duration/): versions of `fixed` and `moving` that stand still for a
real move and met the contracts before `Measured`, with proofs that it refuses them, and that both contracts refuse false
refusals, answers to invalid input and later durations.

[`tests/check_fixed_duration.py`](../../tests/check_fixed_duration.py) decides each row and each refusal exactly, on
fractions and signs of sums of square roots. 6000 cases pass: 3698 motions, 2289 refused as
impossible, 13 invalid. Every tenth of them takes 0.4 ms a call
on average (`fixed_duration_cli --time-solver`, the fastest of three runs under x86-64 emulation on a Mac). No native
timing has been taken, and no bound on the running time is proved.
