# One joint in exactly the given duration

`check::fixed` moves one joint from `(0, v0)` to `(d, vf)` in exactly the duration `t`, with zero acceleration at both
ends, or refuses. [spec/fixed-duration.md](../../spec/fixed-duration.md) says in words what `specs/` says in AnTT.
Everything is proved: no axioms, no unproved modules.

**The answer** is the binary64 words `(e, r, h, q, g, down)`: wait `e`, ramp `r, h, r`, cruise, ramp `q, g, q`. The cruise
is what the other phases leave of `t`, so the duration is `t` by definition.

**How it is found** (`src/solve.rt`), with every comparison in the exact arithmetic of `position_jerk_state::nat`:

1. One index `i` stands for a whole ramp: the word of its rise up to the last one within the acceleration limit, then
   the word of its hold.
2. `climb` bisects for the last ramp that fits the time and the speed limit and, once its peak is above `vf`, does not
   end beyond `d`. `probe` pairs each with the last ramp down that does not end below `vf`.
3. The climb ends short of `d` by more than the tolerance: refused as `Far`. Beyond `d` (it is still below `vf`): `wait`
   first, if waiting gets the end back to `d`. If not, climb in the mirror image, and refuse as `Near` if that ends short.
4. `guess.rt` says in floating point where to look first. Nothing is claimed about it.

**The proof,** in reading order:

| File | What it shows |
|---|---|
| `lemmas/Scurve`, `Peak`, `Envelope`, `Farthest` | a motion of duration `t` that covers `d` has a peak speed whose profile covers `d` too |
| `lemmas/Reach` | the same as a certificate (`Cert`), and no gaps between two durations that are blocked for one reason |
| `lemmas/Words`, `Ramps`, `Climb`, `Close` | neighbouring words are close, so the neighbour of the last ramp that fits decides about all peaks, within `2⁻⁴⁷ v (t + 2⁻¹⁰²²)` |
| `lemmas/Drive` | five numbers that add up are a motion within the limits at every instant |
| `lemmas/Exact`, `Outcome`, `Cases`, `Start` | the exact numbers of the program mean the real ones, one lemma for each way it ends |
| `lemmas/Truth` | a refusal excludes every motion within the margin of the target |
