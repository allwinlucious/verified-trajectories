# Spec: limits per direction, states outside the limits, minimum and discrete durations

ROADMAP: limits per direction, states outside the limits, and duration settings. It extends
[library-and-online-loop.md](library-and-online-loop.md) and [many-axes-modes.md](many-axes-modes.md): their types,
errors and guarantees apply except where changed here.

**Status:** only acceleration-limited velocity control with different acceleration limits is proved
([velocity-1dof.md](velocity-1dof.md), `Velocity1D`), and braking covers part of the states outside the limits
([brake-1dof.md](brake-1dof.md)). Everything else here is to be proved. No binary implements this spec, so none
yet accepts the new input range below; the existing binaries used by its one-axis pieces still validate the old
ranges `[1e-6, 1e6]` and `1e13` and the old bounds recorded in each solver spec's status paragraph.

**Accepted input range (not yet implemented).** Every positive kinematic limit and the magnitude of every
directional limit lies in `[L_LO, 1e9)` with `L_LO = 1e-6` kept because the proofs need a strictly positive
lower bound to bound reciprocals and rounding terms; the trajectory duration is at most `7e3 s`. States are
finite binary64 values obeying the problem's conditions; inputs outside the ranges or conditions are
`ErrorInvalidInput`, and a valid call whose required trajectory duration exceeds `7e3 s` is
`ErrorTrajectoryDuration`. Accuracy bounds are relative to the values and ulp-floored, as in the solver
specs; fixed absolute decimals that binary64 cannot hold at `1e9` are replaced (see
`docs/wide-limit-bounds.md`). The current binaries still have the old range and old bounds.

## 1. Different limits in each direction

Two optional inputs, `v_min` and `a_min`, both negative. If absent,
`v_min = −v_max` and `a_min = −a_max`. The limits become

    v_min ≤ v(t) ≤ v_max,    a_min ≤ a(t) ≤ a_max,    |a(t) − a(s)| ≤ j_max |t − s|.

The jerk limit stays symmetric.

**Errors:** `ErrorInvalidInput` if `v_min ≥ 0` or `a_min ≥ 0`, if either is not finite or outside
`(−1e9, −1e-6]` (magnitude in `[1e-6, 1e9)`, keeping the lower bound for the proofs), or if the target is
outside its new limits (`v_min` is ignored, and not validated, in velocity control). A current state outside them
is section 2. The tolerance `τ` and the effective limits of the library spec apply to each bound separately. A
valid input whose required trajectory duration exceeds `7e3 s` is `ErrorTrajectoryDuration`.

### Symmetries

- **Mirror:** negating `(D, v0, a0, vf, af)` and replacing `(v_min, v_max, a_min, a_max)` by
  `(−v_max, −v_min, −a_max, −a_min)` leaves `T*` unchanged.
- **Time reversal:** `(D, v0, a0, vf, af) → (D, vf, −af, v0, −a0)`, with velocity limits unchanged and acceleration
  limits replaced by `(−a_max, −a_min)`, leaves `T*` unchanged.

Every formula that used a symmetry under symmetric limits must now swap the limits with it.

### What carries over

The constraints remain closed and convex in `a`, so closedness, attainment, and "the feasible displacements are
`[L(T), U(T)]`" keep their proofs' shape. The envelopes become

    H(t) = max(a_min, a0 − j t, af − j (T − t)),    G(t) = min(a_max, a0 + j t, af + j (T − t)).

Velocity ramps use `a_max` when speeding up in the positive direction and `|a_min|` in the negative one. A cruise is
at `v_max` or `v_min`. The directional conditions become

    v_min ≤ v0 + a0|a0|/(2j) ≤ v_max,    v_min ≤ vf − af|af|/(2j) ≤ v_max.

For the closed form of [position-jerk-general-1dof.md](position-jerk-general-1dof.md), upper envelope, in its units
(`j = 1`, `l = v0 − a0²/2`, `r = vf − af²/2`, `W` as there, `c = r − l`), with `P = a_max` and `N = |a_min|`:

| Branch | Equation |
|---|---|
| no holds | unchanged, `x⁴ + 4(l+r)x² − 4Wx − c² = 0`, with `x ∈ (0, P+N]` and `p ≤ P`, `z ≤ N` |
| top hold | `p = P`, `y = z ≤ N`: `(l+r+y²)(P²+c+y²) + 2Py(2r+y²) − 2PW = 0`, `h = (c+y²−P²)/P` |
| bottom hold | the same with `N` for `P`, `l ↔ r`, `p ↔ z`, `h ↔ k` |
| both holds | `(P+N)m² + PN(P+N)m + PN(Pl+Nr) − N l² − P r² − 2PNW = 0`, `h = (m−l−P²)/P`, `k = (m−r−N²)/N` |
| cruise at `v_max` | `m = v_max`, first ramp time uses `P`, last ramp time uses `N` |

The lower envelope is the mirror of the upper one with mirrored limits. These equations are derived by hand from the
symmetric ones and **not proved**.

Phase synchronization: along `pᵢ = p0ᵢ + uᵢ s`, an axis with `uᵢ < 0` bounds `ṡ` from above by `v_minᵢ/uᵢ` and from
below by `v_maxᵢ/uᵢ`; likewise for acceleration.

Braking: from a state within the new limits, a stop exists within

    T_stop = max(v_max/|a_min| + |a_min|/j,  |v_min|/a_max + a_max/j) + max(a_max, |a_min|)/j.

## 2. A current state outside the limits

A measured state, or a limit lowered while moving, can leave the axis outside its limits. The motion then has two
parts: a **recovery** back into the limits, then the time-optimal motion to the target.

**When it happens.** All of this starts from the planning state and uses the effective limits (library spec). A limit
is exceeded only when no motion within the limits exists at all. An axis recovers in exactly one case, and otherwise
has `T_r = 0` and the ordinary motion:

1. **No motion within limits:** there is no motion from its state to the target satisfying the limits at any duration,
   and no rest of an old trajectory applies. A current `v` or `a` outside its limits is included, since no motion
   within limits can start there.

If at least one motion within the limits exists, the axis does not recover. When a timing setting (`t_min`,
`Discrete`, or a common duration in a synchronized group) admits no duration of such a motion, the result is
`ErrorInvalidInput` (no common duration for a group), never a recovery past a limit. Such an axis can have a nonempty
but bounded within-limit feasible set: with settled speed `w` past a limit, removing `a` forces the velocity to `w`,
so each within-limit motion is shorter than `|a|/j`, and a timing setting can rule out all of them. The rest of an
old trajectory is returned only if the timing settings have not become stricter: `t_min` was not raised and the
discretization setting is unchanged (same mode, and same `δ` when `Discrete`). Then it is a motion within the limits
and is returned as before (library spec), `t_min` is not applied again to it, and in `Discrete` its duration is
`(K − k_cycle) δ` by cycle count (old cycle count minus the current cycle index; the group's own count for a
synchronized group). If `t_min` is raised or discretization changes, the rest does not qualify: the call is planned
normally under the new settings and returns a motion meeting them, or `ErrorInvalidInput` when no within-limit motion
meets them.

What is proved for this path (to be proved): after recovery every long enough duration is feasible for that axis, so
provided the target passes `v_min ≤ vf − af|af|/(2j) ≤ v_max`, `t_min` and a multiple of `δ` exist for that axis. A
guaranteed common duration exists only if every other axis of the group also has all long durations; otherwise the
intersection with the other axes' feasible sets may still be nonempty, but if it is empty the result is
`ErrorInvalidInput`. The limits hold on `[T_r, T]`, the recovery bounds on `[0, T_r]`, and `T` is least **given** the
fastest recovery, not over all motions. If the target fails that condition and no duration qualifies, the result is
`ErrorInvalidInput`.

A recovery ends in a state from which the limits can be kept for any valid target. A state `(v, a)` is
**within limits** in this sense when `a ∈ [a_min, a_max]`, `v ∈ [v_min, v_max]` and
`v + a|a|/(2j) ∈ [v_min, v_max]`. In velocity control only the condition on `a` applies.

Only the **current** state may be outside. A target outside the limits stays an error.

### What a recovery must satisfy

With `w0 = v0 + a0|a0|/(2j)`, a recovery of duration `T_r` from `(p0, v0, a0)`:

1. **Jerk:** `|a(t) − a(s)| ≤ j |t − s|`, always. Nothing outside the limits excuses the jerk limit.
2. **Acceleration gets no worse:** `min(a_min, a0 + j t) ≤ a(t) ≤ max(a_max, a0 − j t)`. An excess is removed at
   least as fast as jerk `j` allows, and no new one is made.
3. **Velocity goes no further out than it must** (position control only):

       min(v_min, v0 − max(−a0, 0)²/(2j)) ≤ v(t) ≤ max(v_max, v0 + max(a0, 0)²/(2j)).

   The bracketed terms are the unavoidable excursion while removing `a0`.
4. **Ends within limits**, at `T_r`.
5. **Fastest:** `T_r` is the least duration of any motion satisfying 1–4.

The position during recovery is unconstrained.

**A recovery satisfying 1–4 always exists:** remove `a0` at full jerk, then stop with the velocity S-curve. The
velocity moves monotonically in each part and `0` is within `[v_min, v_max]`. That the least such `T_r` is attained
follows from compactness, as for the other problems. Neither is in Lean yet.

### The whole motion

The duration is `T = min (T_r + T*(x_r))`, over the end states `x_r` of the fastest recoveries, where `T*(x_r)` is the
optimum from `x_r` to the target. After `T_r` every limit holds.

This is **not** claimed to be the fastest way from `x0` to the target: a slower recovery could give a shorter total.
The order of priorities is: get inside the limits as soon as possible, then be time-optimal.

With `j_max = ∞` only the velocity can be outside: decelerate at the limit toward the range until it is reached, so
`T_r = (v0 − v_max)/|a_min|` or `(v_min − v0)/a_max`. In velocity control only the acceleration can be outside:
`T_r = (a0 − a_max)/j` or `(a_min − a0)/j`.

The output must report `T_r`, so the caller knows until when the limits may be exceeded.

**Range:** the current state is any finite binary64 state (no separate `1e6` cap on `|a0|` or `|v0|` in either
control); limits are in `[1e-6, 1e9)` and the total trajectory duration must be at most `7e3 s`. Non-finite values,
limits outside the range, or a target outside the limits are `ErrorInvalidInput`; a recovery-plus-motion whose least
total duration exceeds `7e3 s` is `ErrorTrajectoryDuration`. If no motion to the target exists from any recovery end
state, `ErrorInvalidInput`. The old `1e4` displacement cap is removed, so a longer main part is limited by the
`7e3 s` duration cap instead of the displacement range.

With many axes each axis recovers on its own; axis `i` in a synchronized group has the feasible set
`T_r,i + Feasibleᵢ(x_r,i)`, and the group duration is the least common element. In phase synchronization the fallback
of many-axes-modes.md applies when any axis of the group needs a recovery. `independent_min_durations` includes the
axis's own recovery, `T_r,i + T*(x_r,i)`; for a kept rest the library spec's rule applies.

## 3. Minimum duration

Optional input `t_min ≥ 0`, in seconds. The answer is exact:

    T = min { t ∈ Feasible | t ≥ t_min },

the least feasible duration that is at least `t_min`, with `Feasible` the set for the axis or the synchronized group
(except for a kept rest of an old trajectory with an unchanged target whose timing settings have not become stricter,
where `t_min` is not applied again; section 2).
So `T = t_min` whenever `t_min` itself is feasible, and `T > t_min` only when `t_min` is blocked or below `T*`.

- It exists if a recovery applies (section 2, case 1) and the target passes its directional condition, or if the
  state and target both pass theirs without recovery: every long enough duration is then feasible, and feasible sets
  are closed. If the state's directional condition fails while a motion within the limits exists and `t_min` rules
  out all of them, the result is `ErrorInvalidInput` (section 2).
- It is `t_min` or a boundary point of a feasible set above `t_min`, so it is among `t_min` and the same finite
  candidates as the synchronized duration.
- With `None`, it applies to each axis on its own: `Tᵢ ≥ t_min`. It does not apply to disabled axes. With no enabled
  axis, `T = t_min`.
- With a recovery, it bounds the total: the main part is at least `max(0, t_min − T_r)`.
- It is not applied again to a kept rest of an old trajectory with an unchanged target, provided `t_min` was not raised
  and the discretization setting is unchanged (section 2).

`t_min = 0` changes nothing. **Errors:** `t_min` negative, NaN or infinite: `ErrorInvalidInput`; `t_min > 7e3`:
`ErrorTrajectoryDuration` (the same duration cap also rejects a valid call whose least feasible duration exceeds
`7e3 s`).

A slower motion still obeys every limit and reaches the target exactly at `T`. Which of the motions of duration `T`
is returned is free, except that an axis at rest at its target (defined in many-axes-modes.md) stays there.

## 4. Durations as multiples of the control cycle

With `duration_discretization = Discrete`, the duration must be `T = k δ` for a whole number `k`, so that the target
is reached exactly at a control cycle. It needs the cycle time `δ`.

    k = min { k ∈ ℕ | k δ ∈ Feasible, k δ ≥ t_min }.

Here `δ` is the exact value of the binary64 input (`0.001` is not exactly one thousandth), and `k δ` is the exact
product. The output gives `k`. In the online loop the result is `Working` while the cycle count is below `k` and
`Finished` from cycle `k` on; in this mode the count decides, not the sum of the rounded phases, which can differ from
`k δ` by up to `ε T + η`. `sample` follows its ordinary rules (the phases up to their sum, then the held exact target
of the library spec), so at cycle `k` it is on target within `E_p, E_v` plus the motion's change over that difference.

- **Existence:** as for `t_min`: when all long enough durations are feasible some multiple is; if a bounded
  within-limit set has no multiple meeting the requirement, `ErrorInvalidInput` (section 2).
- **Finite search:** `k` is `⌈x/δ⌉` for `x` equal to `t_min`, some `Tᵢ*`, or a right end of a blocked interval: if `k δ`
  is the least feasible multiple and `(k−1) δ` is at or above the lower bound, then `(k−1) δ` is infeasible for some
  axis, and that axis has a boundary point in `((k−1) δ, k δ]`.
- With `None`, each axis gets its own `kᵢ`. With a recovery, `T_r + T_main = k δ`.
- **Errors:** `k > 2⁵³` or `k δ > 7e3`: `ErrorTrajectoryDuration` (with `δ ≥ 1e-6` the old `k > 2⁵³` case is no
  longer reachable inside the `7e3 s` cap). Discretization without a `δ`: `ErrorInvalidInput`.
- **Kept rest:** with `t_min` not raised and `Discrete` and `δ` unchanged, a kept rest of an old trajectory lasts
  `(K − k_cycle) δ` by its old cycle count (old count `K` minus old cycle index `k_cycle`), and the returned `k` is
  `K − k_cycle`; otherwise the rest does not qualify and the new setting applies (section 2).

## Guarantees

For every successful calculation:

1. **Limits:** within `[v_min, v_max]` and `[a_min, a_max]` at every instant of `[T_r, T]`, up to the solver's
   tight relative allowance from its spec (around `10^-15 · limit`, not the old `10^-12`), plus the state
   acceptance tolerance `τ` where an effective limit raises a bound; the jerk limit on all of `[0, T]`; bounds 2
   and 3 of the recovery on `[0, T_r]`.
2. **Recovery** is as fast as possible, within `ε T_r + η`.
3. **Target** reached at `T`, within the library spec's `E_p, E_v`.
4. **Duration:** the returned `T` is within `ε T + η` of the real value defined above, and `T ≥ t_min` (except for a
   kept rest of an old trajectory whose `t_min` was not raised and discretization is unchanged, section 2).
5. **Discrete:** for a newly planned motion the returned `k` is exactly the `k` above; for a kept rest under unchanged
   `Discrete` settings it is the rest's count `K − k_cycle` (old cycle count minus old cycle index). There is no
   tolerance on `k`.
6. **Compatibility:** with `v_min = −v_max`, `a_min = −a_max`, a state within limits, `t_min = 0` and continuous
   durations, the result is that of the earlier specs.

## Proof obligations

1. The one-axis theorems again with `(v_min, v_max, a_min, a_max)`: existence under the new directional conditions,
   optimality, the envelope test, the closed form in the table, both symmetries, asymmetric braking.
2. Recovery: the construction satisfies 1–4; the least `T_r` is attained; an explicit profile of that duration, for
   every case. After `T_r` the limits can be kept.
3. Minimum and discrete durations: existence, and the finite candidate sets (which needs *every boundary point is a
   candidate root*, many-axes-modes.md).
4. The binaries: all of the above down to floating point, with exact decisions of `k` and of `t_min` feasibility.

## Cases to test

| Case | Expected |
|---|---|
| `j = ∞`, rest to rest, `D = 10`, `v_max = 1`, `a_max = 1`, `a_min = −2` | `T = 10.75` |
| the same with `D = −10`, `v_min = −0.5` | `T = 20.375` |
| mirrored and time-reversed inputs, random asymmetric limits | equal `T` |
| `v_min = −v_max`, `a_min = −a_max` | the symmetric answer |
| `v_min = 0`, `a_min` positive, NaN | `ErrorInvalidInput` |
| `v0 = 2`, `a0 = 0`, `v_max = a_max = j = 1`, symmetric | `T_r = 1.5`, ending at `v = 1`, `a = −1` |
| `v0 = 0`, `a0 = 2`, same limits | `T_r = 3.5`, ending at `v = 1`, `a = −1`, peak velocity `2` |
| very narrow `[v_min, v_max]` with large `a_max` | recovery does not overshoot the other side |
| current state outside both velocity and acceleration limits, opposite signs | passes guarantee 1 |
| settled speed inside the limits: `v = v_max` or `a = a_max`; 1 ulp outside; `1e-9` relative outside | `T_r = 0`; `T_r = 0`; tiny positive `T_r` |
| `v0 = 0.9`, `a0 = 1`, `v_max = a_max = j = 1`, target `0.05 s` ahead on the jerk `−1` ramp, `t_min = 2` | `ErrorInvalidInput`: a motion within limits exists (`0.05 s`), so no recovery past the limit for a timing setting |
| an axis late in its motion with settled speed past a limit, in a `Time` group whose other axis gets a longer target and no common duration within limits | `ErrorInvalidInput`; no recovery past the limit for the group requirement |
| late in a trajectory that arrives at `v_max` with `af > 0`, `a_max` doubled, same target | `T_r = 0`, no longer than the rest of the old motion |
| late in a trajectory, same target, `t_min` unchanged and rest shorter than `t_min` | rest returned; `t_min` not applied again |
| late in a trajectory, same target, `t_min` raised above the rest | rest not kept; new plan meets the new `t_min` or `ErrorInvalidInput` |
| late in a trajectory, same target, Continuous switched to `Discrete` mid-motion | rest not kept; new plan gives a multiple of `δ` or `ErrorInvalidInput` |
| old trajectory in `Discrete`, cycle `k < K`, same target, `Discrete` and `t_min` unchanged | rest lasts `(K − k) δ` by cycle count, no recovery |
| `j_max = ∞`, `v_max = a_max = 1`, `v0 = 1000`, `D = 1` | `ErrorTrajectoryDuration`: the recovery plus main motion exceeds `7e3 s` (the old `|pf − p_r| ≤ 1e4` cap is removed) |
| axis at rest at its target, slower duration required (`t_min` or group) | stays at target |
| target outside the limits | `ErrorInvalidInput` |
| `j = ∞`, `D = 0`, `v0 = vf = 1`, `v_max = a_max = 1`, `t_min = 1` | `T = 4` |
| the same, `t_min = 0`, `Discrete`, `δ = 0.75` | `T = 0`, `k = 0` |
| the same, `t_min = 1`, `Discrete`, `δ = 0.75` | `k = 6`, `T = 4.5` |
| `t_min` in a feasible stretch; at each end of a blocked interval; 1 ulp inside it | `t_min`; `t_min`; the right end |
| `T*` exactly a multiple of `δ`, and 1 ulp above one | `k = T*/δ`; the next `k` |
| `t_min` negative or non-finite; `Discrete` without `δ`; huge `k` | the listed error |

## Open questions

- **Recovery comparison.** The Ruckig comparison has not been run for recovery. Ruckig's recovery may differ in
  bounds 2 and 3 or in the total time; those differences must be listed after running it.
- **Joint optimality.** Whether the two-part motion can be beaten by a motion satisfying 1–3 throughout with a later
  entry is expected in some cases and not characterized.
- **Uniqueness** of the state at the end of a fastest recovery is not proved. The definition of `T` takes a minimum
  over them, so it does not depend on it, but an implementation must find the minimum.
- **Noise at a limit.** Past `τ`, a small excess is recovered. `T_r` itself can jump: once the settled speed is past a
  limit and no motion exists, it is at least `|a0|/j`. Near a jump of `T*` the following motion can also differ a lot
  from the one computed from inside. With `t_min`, every recalculation counts `t_min` from now again, so with a
  measured state that changes each cycle the axis can be held back forever and never arrive.
- **Exact decisions** of `k` and of feasibility at `t_min` need comparisons with algebraic numbers; see
  many-axes-modes.md.
- **Discrete with `None`:** each axis on a multiple of `δ` is our choice.
