# From Lean to AnTT

A minimum time needs two proofs. Some motion finishes in that time, and every
admissible motion takes at least that long. Lean packages these facts in
`IsLeast` over a set of times. In AnTT, the first part of `Motion.IsLeast`
gives the motion and the next part compares it with every competitor.

Lean uses Mathlib reals. AnTT uses Dedekind reals for motion and embeds
the exact values of binary64 inputs into them. For inputs covered by the
contract, `Optimal` connects the real minimum `T*` (called `best`) to the
returned duration. `Accurate` bounds their absolute difference, including
underflow. Each spec argues why the motion models agree. Checking that
correspondence still takes a human reader.

## velocity

Lean integrates a bounded acceleration. AnTT takes a velocity path and
bounds its change between any two times by the acceleration limits times
the elapsed time. The exact quotient `t_star` supplies `best`. The second
value returned by `fastest` is within `2⁻⁵¹·T* + 2⁻¹⁰⁷⁴` of it.
On the input side, Lean's `aMin < 0` and `0 < aMax` are not separate
hypotheses in AnTT: `fastest` requires `specs.Inputs v0 vf a_max a_min`,
which takes any finite `v0` and `vf` and confines `a_max` to a range with a
positive lower bound and `a_min` to a range with a negative upper bound.
A move that takes more than 7000 s is refused with an error, and the
optimality clause speaks of the profile that is returned otherwise.

[lean/Trajectories/Velocity1D.lean:95-96](../lean/Trajectories/Velocity1D.lean#L95-L96)

```lean
theorem fastest_isLeast (hmin : aMin < 0) (hmax : 0 < aMax) :
    IsLeast {T | ∃ u, Reaches v0 vf aMax aMin T u} (tStar v0 vf aMax aMin) :=
```

[rattle/velocity/specs/Motion.antt:6-15](../rattle/velocity/specs/Motion.antt#L6-L15)

```antt
abbrev pub Reaches : ℝ → ℝ → ℝ → ℝ → ℝ → (ℝ → ℝ) → Type 1
Reaches v0 vf hi lo t v =
    (𝟘 ≤ t) × (v 𝟘 ≡ v0) × (v t ≡ vf)
    × ((s r : ℝ) → 𝟘 ≤ s → s ≤ r → r ≤ t →
        (lo * (r - s) ≤ v r - v s) × (v r - v s ≤ hi * (r - s)))

abbrev pub IsLeast : ℝ → ℝ → ℝ → ℝ → ℝ → Type 1
IsLeast v0 vf hi lo best =
    ((v : ℝ → ℝ) × Reaches v0 vf hi lo best v)
    × ((t : ℝ) (v : ℝ → ℝ) → Reaches v0 vf hi lo t v → best ≤ t)
```

[rattle/velocity/specs/Lib.antt:108-115](../rattle/velocity/specs/Lib.antt#L108-L115)

```antt
abbrev pub Accurate : ℚ → Float → Type 0
Accurate best t = abs (val t - best) ≤ 1 // (2 ^ 51) * best + 1 // (2 ^ 1074)

abbrev pub Optimal : Float → Float → Float → Float → Float → Type 1
Optimal v0 vf hi lo t =
    let best = t_star v0 vf hi lo in
    (t ≡ fast_time v0 vf hi lo) × Accurate best t
    × Motion.IsLeast (real v0) (real vf) (real hi) (real lo) (rat best)
```

[rattle/velocity/src/motion.rt:89-89](../rattle/velocity/src/motion.rt#L89-L89)

```rt
    ensures optimal { specs.OptimalResult v0 vf a_max a_min result }
```

## position

Lean integrates velocity to get distance. AnTT bounds displacement over
each interval of length `h` using the initial velocity and an error of at
most `a·h²/2`. The last line of `IsLeast` supplies a motion at every longer
duration. Together with minimality this gives Lean’s equivalence.
`Feasible` also relates the time test to the distance capacity `c`.
The time from `fastest` has error at most `8·2⁻⁵²·T* + 2⁻¹⁰⁷⁴`.
On the input side, Lean's `0 ≤ D`, `0 < vMax` and `0 < aMax` become
`specs.Inputs d v a`, required by `fastest`: `d` is finite and at least
zero, and `v` and `a` lie between a positive lower bound and an upper
bound. `fastest` answers a motion longer than `7e3 s` with an error, so
`optimal` speaks about the returned profile (`specs.OnOk1`).

[lean/Trajectories/Position1D.lean:261-262](../lean/Trajectories/Position1D.lean#L261-L262)

```lean
theorem fastest_isLeast (hD : 0 ≤ D) (hv : 0 < vMax) (ha : 0 < aMax) :
    IsLeast {T | ∃ v, Moves D vMax aMax T v} (tStar D vMax aMax) :=
```

[lean/Trajectories/Position1D.lean:358-359](../lean/Trajectories/Position1D.lean#L358-L359)

```lean
theorem exists_moves_iff (hD : 0 ≤ D) (hv : 0 < vMax) (ha : 0 < aMax) :
    (∃ v, Moves D vMax aMax T v) ↔ tStar D vMax aMax ≤ T :=
```

[rattle/position/specs/Motion.antt:21-42](../rattle/position/specs/Motion.antt#L21-L42)

```antt
-- A Lipschitz velocity and its displacement, using integral error on each interval.
abbrev pub Moves : ℝ → ℝ → ℝ → ℝ → Type 1
Moves d v a t =
    (x : ℝ → ℝ) × (u : ℝ → ℝ) × (𝟘 ≤ t) × (x t - x 𝟘 ≡ d) × (u 𝟘 ≡ 𝟘) × (u t ≡ 𝟘)
    × ((r s : ℝ) → 𝟘 ≤ r → r ≤ s → s ≤ t →
        let h = s - r in
        let err = ½ * a * h * h in
        (x s - x r ≤ v * h)
        × (x s - x r ≤ u r * h + err)
        × (x s - x r ≤ u s * h + err)
        × (u r * h - err ≤ x s - x r)
        × (u r ≤ v) × (𝟘 ≤ u r + v)
        × (u s - u r ≤ a * h) × (u r - u s ≤ a * h))

abbrev pub IsLeast : ℝ → ℝ → ℝ → ℝ → Type 1
IsLeast d v a best = Moves d v a best
    × ((t : ℝ) → Moves d v a t → best ≤ t)
    × ((t : ℝ) → best ≤ t → Moves d v a t)

abbrev pub Feasible : ℝ → ℝ → ℝ → ℝ → ℝ → ℝ → Type 1
Feasible d v a best t c = IsLeast d v a best
    × (best ≤ t → d ≤ c) × (d ≤ c → best ≤ t)
```

[rattle/position/specs/Lib.antt:162-174](../rattle/position/specs/Lib.antt#L162-L174)

```antt
abbrev pub tolerance : ℚ
tolerance = 8 // (2 ^ 52)

abbrev pub Accurate : ℝ → Float → Type 0
Accurate best t = R.abs (real t -ℝ best) ≤ℝ rat tolerance *ℝ best +ℝ rat (1 // (2 ^ 1074))

abbrev pub Optimal : Float → Float → Float → Float → Type 1
Optimal d v a t = (best : ℝ) × Motion.Exact (real d) (real v) (real a) best
    × Motion.IsLeast (real d) (real v) (real a) best × Accurate best t

abbrev pub RealFeasibility : Float → Float → Float → Float → Type 1
RealFeasibility t d v a = (best : ℝ) × Motion.Exact (real d) (real v) (real a) best
    × Motion.Feasible (real d) (real v) (real a) best (real t) (rat (Capacity t v a))
```

[rattle/position/src/motion.rt:94-94](../rattle/position/src/motion.rt#L94-L94)

```rt
    ensures optimal { specs.OnOk1 (λ p. specs.Optimal d v a p.0) result }
```

[rattle/position/src/motion.rt:136-136](../rattle/position/src/motion.rt#L136-L136)

```rt
    ensures real_feasibility { specs.RealFeasibility t d v a }
```

## scurve

Lean integrates acceleration to get the velocity change. AnTT bounds
acceleration increments by the jerk limit. A straight line above the
acceleration bounds the velocity gain by the area under that line.
Negative weights give the lower bound. The last two clauses of `IsLeast`
give both directions of `exists_changes_iff`. The duration from `fastest`
has error at most `8·2⁻⁵²·T* + 2⁻¹⁰⁷⁴`.
`fastest` may also refuse, and then `T*` exceeds 7000 s.
On the input side, Lean's `0 ≤ dv` needs no separate hypothesis because
`Optimal` uses `change v0 vf = abs (val vf - val v0)` as its `dv`, and
`0 < aMax` and `0 < jMax` become the positive lower bound in the `Limit`
ranges in `specs.Inputs`, required by `fastest`.

[lean/Trajectories/Jerk1D.lean:41-42](../lean/Trajectories/Jerk1D.lean#L41-L42)

```lean
theorem fastest_isLeast (hdv : 0 ≤ dv) (ha : 0 < aMax) (hj : 0 < jMax) :
    IsLeast {T | ∃ a, Changes dv aMax jMax T a} (tStar dv aMax jMax) :=
```

[lean/Trajectories/Jerk1D.lean:46-47](../lean/Trajectories/Jerk1D.lean#L46-L47)

```lean
theorem exists_changes_iff (hdv : 0 ≤ dv) (ha : 0 < aMax) (hj : 0 < jMax) :
    (∃ a, Changes dv aMax jMax T a) ↔ tStar dv aMax jMax ≤ T :=
```

[rattle/scurve/specs/Motion.antt:8-32](../rattle/scurve/specs/Motion.antt#L8-L32)

```antt
abbrev pub Accurate : ℝ → ℝ → Type 0
Accurate best t = abs (t - best) ≤ rat (8 // (2 ^ 52)) * best + rat (1 // (2 ^ 1074))

-- Comparison with affine functions on every subinterval. Negative weights give lower bounds.
abbrev pub Step : ℝ → ℝ → (ℝ → ℝ) → (ℝ → ℝ) → ℝ → ℝ → Type 1
Step a j f v x y =
    (neg a ≤ f x) × (f x ≤ a)
    × (neg (j * (y - x)) ≤ f y - f x) × (f y - f x ≤ j * (y - x))
    × ((w m b : ℝ) → ((s : ℝ) → x ≤ s → s ≤ y → w * f s ≤ m * s + b)
        → w * (v y - v x) ≤ (y - x) * (½ * m * (x + y) + b))

abbrev pub Segment : ℝ → ℝ → (ℝ → ℝ) → (ℝ → ℝ) → ℝ → ℝ → Type 1
Segment a j f v l h =
    (x y : ℝ) → l ≤ x → x ≤ y → y ≤ h → Step a j f v x y

abbrev pub Changes : ℝ → ℝ → ℝ → ℝ → Type 1
Changes d a j t =
    (f v : ℝ → ℝ) × (𝟘 ≤ t) × (f 𝟘 ≡ 𝟘) × (f t ≡ 𝟘)
    × (v t - v 𝟘 ≡ d) × Segment a j f v 𝟘 t

abbrev pub IsLeast : ℝ → ℝ → ℝ → ℝ → Type 1
IsLeast d a j best =
    Changes d a j best
    × ((t : ℝ) → Changes d a j t → best ≤ t)
    × ((t : ℝ) → best ≤ t → Changes d a j t)
```

[rattle/scurve/specs/Lib.antt:83-84](../rattle/scurve/specs/Lib.antt#L83-L84)

```antt
abbrev pub Least : Float → Float → Float → Float → ℝ → Type 1
Least v0 vf a j best = Motion.IsLeast (rat (change v0 vf)) (rat (val a)) (rat (val j)) best
```

[rattle/scurve/specs/Lib.antt:128-131](../rattle/scurve/specs/Lib.antt#L128-L131)

```antt
abbrev pub Optimal : Float → Float → Float → Float → Float → Type 1
Optimal v0 vf a j t =
    (best : ℝ) × Least v0 vf a j best × Motion.Accurate best (rat (val t))
    × (change v0 vf ≤ capacity t_hi a j)
```

[rattle/scurve/specs/Lib.antt:139-141](../rattle/scurve/specs/Lib.antt#L139-L141)

```antt
abbrev pub OptimalResult : Float → Float → Float → Float → Result (Float × Float × Float) motion-Error → Type 1
OptimalResult v0 vf a j (Ok p) = Optimal v0 vf a j p.0
OptimalResult v0 vf a j (Err e) = Refused v0 vf a j e
```

[rattle/scurve/src/motion.rt:172-172](../rattle/scurve/src/motion.rt#L172-L172)

```rt
    ensures optimal { specs.OptimalResult v0 vf a_max j_max result }
```

## position_jerk

Both models integrate twice from rest. AnTT forms velocity as the
antiderivative of acceleration and integrates velocity for distance.
It asks explicitly for uniform continuity of both functions. The jerk
and acceleration bounds supply it. The error bound `8·2⁻⁵²·T* + 2⁻¹⁰⁷⁴` applies
to the seven phases together, with four ramps, two holds and one cruise.
On the input side, Lean's `0 ≤ D`, `0 < vMax`, `0 < aMax` and `0 < jMax`
become `specs.Inputs d v a j`, required by `fastest`: `d` is finite and
at least zero, and `v`, `a` and `j` lie in `[1e-6, 1e9)`. The answer is
`specs.Optimal`, or a refusal, `specs.Refused`, which proves that the
least duration is over `7000 s`.

[lean/Trajectories/PositionJerk1D.lean:722-723](../lean/Trajectories/PositionJerk1D.lean#L722-L723)

```lean
theorem fastest_isLeast (hD : 0 ≤ D) (hv : 0 < vMax) (ha : 0 < aMax) (hj : 0 < jMax) :
    IsLeast {T | ∃ a, Moves D vMax aMax jMax T a} (tStar D vMax aMax jMax) :=
```

[rattle/position_jerk/specs/Motion.antt:9-25](../rattle/position_jerk/specs/Motion.antt#L9-L25)

```antt
abbrev pub Moves : ℝ → ℝ → ℝ → ℝ → ℝ → (ℝ → ℝ) → Type 1
Moves D vMax aMax jMax T a =
    (hT : 𝟘 ≤ T)
    × (ua : Uniform 𝟘 T a)
    × (uv : Uniform 𝟘 T (antiderivative 𝟘 T a hT ua))
    × (a 𝟘 ≡ 𝟘)
    × (a T ≡ 𝟘)
    × ((s : ℝ) → In 𝟘 T s → a s ≤± aMax)
    × ((r s : ℝ) → In 𝟘 T r → In 𝟘 T s → a s - a r ≤± jMax * abs (s - r))
    × ((t : ℝ) → In 𝟘 T t → antiderivative 𝟘 T a hT ua t ≤± vMax)
    × (antiderivative 𝟘 T a hT ua T ≡ 𝟘)
    × (∫ 𝟘 T (antiderivative 𝟘 T a hT ua) hT uv ≡ D)

abbrev pub IsLeast : ℝ → ℝ → ℝ → ℝ → ℝ → Type 1
IsLeast D vMax aMax jMax best =
    ((a : ℝ → ℝ) × Moves D vMax aMax jMax best a)
    × ((T : ℝ) (a : ℝ → ℝ) → Moves D vMax aMax jMax T a → best ≤ T)
```

`Least` is `Motion.IsLeast` over the inputs read as reals, and `horizon` is `7000`.

[rattle/position_jerk/specs/Lib.antt:151-159](../rattle/position_jerk/specs/Lib.antt#L151-L159)

```antt
abbrev pub Accurate : ℝ → (Float × Float × Float × Float) → Type 0
Accurate best p =
    let t = rat (nat 4 * val p.0 + nat 2 * val p.1 + val p.2) in
    R.◌≤◌ (R.abs (R.◌-◌ t best)) (R.◌+◌ (R.◌*◌ (rat (8 // (2 ^ 52))) best) (rat (1 // (2 ^ 1074))))

-- The least duration exists, it is at most 7000 s, and the returned duration is close to it.
abbrev pub Optimal : Float → Float → Float → Float → (Float × Float × Float × Float) → Type 1
Optimal d v a j p =
    (best : ℝ) × Least d v a j best × R.◌≤◌ best (rat horizon) × Accurate best p
```

[rattle/position_jerk/src/motion.rt:37-37](../rattle/position_jerk/src/motion.rt#L37-L37)

```rt
    ensures outcome { specs.Fastest d v a j result }
```

## brake

Lean adds the integral of acceleration to the initial velocity. AnTT
uses an antiderivative and asks for `Uniform` explicitly, which follows
from the jerk bound. Lean also minimizes over the envelope condition
`Allowed`. The contract omits that characterization. It combines an
attained minimum with the upper bound from `exists_stop`, so the optimal
stop itself meets the deadline. For valid inputs the sum of the four
phase durations is within `8·2⁻⁵²·T* + 4·2⁻¹⁰⁷⁴` of the optimum.
On the input side, Lean's `0 < vMax`, `0 < aMax` and `0 < j`, `|v0| ≤ vMax`,
`|a0| ≤ aMax` and `|v0 + a0 * |a0| / (2 * j)| ≤ vMax` all become
`specs.Inputs v0 a0 v_max a_max j`, where the limits are also finite and in
`[1e-6, 1e9)`, and the last condition is multiplied by `2 * j`. No other state
has a stop: `exists_stop_iff` in Lean, and in the contract the clause `refused`. `stop` has no `requires`: it returns an error for other inputs,
and for a stop longer than `7e3 s`, so `Optimal` holds of every profile it
does return (`specs.OnOk1`). `Optimal` also bounds `best` and the returned
duration by `7e3 s`, which the Lean theorem, having no cap, does not.

[lean/Trajectories/Brake.lean:455-458](../lean/Trajectories/Brake.lean#L455-L458)

```lean
theorem optimal_stop (hv : 0 < vMax) (ha : 0 < aMax) (hj : 0 < j) (hv0 : |v0| ≤ vMax)
    (ha0 : |a0| ≤ aMax) (hstate : |v0 + a0 * |a0| / (2 * j)| ≤ vMax) :
    ∃ Topt, IsLeast {T | ∃ a, Stops v0 a0 vMax aMax j T a} Topt ∧
      IsLeast {T | Allowed v0 a0 aMax j T} Topt := by
```

[lean/Trajectories/Brake.lean:26-28](../lean/Trajectories/Brake.lean#L26-L28)

```lean
theorem exists_stop (hv : 0 < vMax) (ha : 0 < aMax) (hj : 0 < j) (hv0 : |v0| ≤ vMax)
    (ha0 : |a0| ≤ aMax) (hstate : |v0 + a0 * |a0| / (2 * j)| ≤ vMax) :
    ∃ T a, Stops v0 a0 vMax aMax j T a ∧ T ≤ vMax / aMax + 2 * aMax / j := by
```

[lean/Trajectories/Brake.lean:514-516](../lean/Trajectories/Brake.lean#L514-L516)

```lean
theorem exists_stop_iff (hv : 0 < vMax) (ha : 0 < aMax) (hj : 0 < j) :
    (∃ T a, Stops v0 a0 vMax aMax j T a) ↔
      |v0| ≤ vMax ∧ |a0| ≤ aMax ∧ |v0 + a0 * |a0| / (2 * j)| ≤ vMax := by
```

[rattle/brake/specs/Motion.antt:8-22](../rattle/brake/specs/Motion.antt#L8-L22)

```antt
abbrev pub Stops : ℝ → ℝ → ℝ → ℝ → ℝ → ℝ → (ℝ → ℝ) → Type 1
Stops v0 a0 vMax aMax j T a =
    (hT : 𝟘 ≤ T)
    × (ua : Uniform 𝟘 T a)
    × (a 𝟘 ≡ a0)
    × (a T ≡ 𝟘)
    × ((s : ℝ) → In 𝟘 T s → a s ≤± aMax)
    × ((r s : ℝ) → In 𝟘 T r → In 𝟘 T s → a s - a r ≤± j * abs (s - r))
    × ((t : ℝ) → In 𝟘 T t → v0 + antiderivative 𝟘 T a hT ua t ≤± vMax)
    × (v0 + antiderivative 𝟘 T a hT ua T ≡ 𝟘)

abbrev pub IsLeast : ℝ → ℝ → ℝ → ℝ → ℝ → ℝ → Type 1
IsLeast v0 a0 vMax aMax j best =
    ((a : ℝ → ℝ) × Stops v0 a0 vMax aMax j best a)
    × ((T : ℝ) (a : ℝ → ℝ) → Stops v0 a0 vMax aMax j T a → best ≤ T)
```

[rattle/brake/specs/Lib.antt:279-291](../rattle/brake/specs/Lib.antt#L279-L291)

```antt
abbrev pub Accurate : ℝ → Profile → Type 0
Accurate best p =
    let t = rat (duration p.0 + duration p.1 + duration p.2 + duration p.3) in
    R.◌≤◌ (R.abs (R.◌-◌ t best)) (R.◌+◌ (R.◌*◌ (rat (8 // (2 ^ 52))) best) (rat (4 // (2 ^ 1074))))

abbrev pub Optimal : Float → Float → Float → Float → Float → Profile → Type 1
Optimal v0 a0 vm am j p =
    (best : ℝ)
    × Motion.IsLeast (real v0) (real a0) (real vm) (real am) (real j) best
    × R.◌≤◌ best (rat (val vm / val am + nat 2 * val am / val j))
    × R.◌≤◌ best (rat (nat 7000))
    × Accurate best p
    × Brief p
```

[rattle/brake/src/motion.rt:72-72](../rattle/brake/src/motion.rt#L72-L72)

```rt
    ensures optimal { specs.OnOk1 (λ p. specs.Optimal v0 a0 v_max a_max j p) result }
```

## velocity_state

Lean fixes both endpoint accelerations and integrates acceleration to
obtain the velocity change. AnTT's `Changes` fixes the same signed change
`d = vf − v0`. The velocity increments must respect every affine bound on
the acceleration over each subinterval. Integrating such a bound gives
this property for any Lean motion. The attaining AnTT path has a piecewise
quadratic velocity whose derivative is the specified acceleration.

Lean's positive limits and acceleration bounds become part of
`specs.Inputs`, together with finiteness and numerical range bounds.
The total solver takes any six binary64 words and answers
`ErrorInvalidInput` exactly when they are not `specs.Inputs`. It answers
`ErrorTrajectoryDuration` only when that attained minimum is above 7000 s,
and a profile only when it is at most 7000 s, but for the tolerance below.
`F` embeds their values into the reals, and `⊡` denotes real addition.
`ExactAt` compares the exact sum of the three returned durations with the
same attained minimum as in `VelocityState1D.fastest_isLeast`.

The minimum jumps where the direct ramp stops reaching the target. `NearbyAt`
is the answer allowed there: the attained minimum for the velocity change `e` of the direct ramp itself, rounded
to a word, when the asked `d` lies a rounding error past it. Every motion for `d`, and for the next word past
the ramp, takes longer by at least `2⁻¹⁰` of the returned time. Lean has no counterpart of it.

[lean/Trajectories/VelocityState1D.lean:113-115](../lean/Trajectories/VelocityState1D.lean#L113-L115)

```lean
theorem fastest_isLeast (ha : 0 < aMax) (hj : 0 < j)
    (ha0 : |a0| ≤ aMax) (haf : |af| ≤ aMax) :
    IsLeast {T | ∃ a, Motion v0 a0 vf af aMax j T a} (tStar v0 a0 vf af aMax j) := by
```

The motions are written once, for an acceleration within `[-n, a]`: `ChangesIn`. `Changes`, `IsLeast` and `Optimal`
are these with `n = a`, the one limit of the Lean theorem. With two limits (`fastest_directional`) the statement over
the reals is `Ramp.fastest_isLeast`; AnTT proves the least time for `ChangesIn` itself and uses no translation of it.

[rattle/velocity_state/specs/Motion.antt:29-41](../rattle/velocity_state/specs/Motion.antt#L29-L41)

```antt
-- A motion that changes the velocity by d in the time t, from the acceleration b to c, within [-n, a] and the jerk j.
abbrev pub ChangesIn : ℝ → ℝ → ℝ → ℝ → ℝ → ℝ → ℝ → Type 1
ChangesIn d b c n a j t =
    (f v : ℝ → ℝ) × (𝟘 ≤ t) × (f 𝟘 ≡ b) × (f t ≡ c)
    × (v t - v 𝟘 ≡ d) × SegmentIn n a j f v 𝟘 t

abbrev pub IsLeastIn : ℝ → ℝ → ℝ → ℝ → ℝ → ℝ → ℝ → Type 1
IsLeastIn d b c n a j best =
    ChangesIn d b c n a j best
    × ((t : ℝ) → ChangesIn d b c n a j t → best ≤ t)

abbrev pub OptimalIn : ℝ → ℝ → ℝ → ℝ → ℝ → ℝ → ℝ → Type 1
OptimalIn d b c n a j t = (best : ℝ) × IsLeastIn d b c n a j best × (best ≤ rat (7000 // 1)) × Accurate best t
```

[rattle/velocity_state/specs/Motion.antt:53-60](../rattle/velocity_state/specs/Motion.antt#L53-L60)

```antt
abbrev pub Changes : ℝ → ℝ → ℝ → ℝ → ℝ → ℝ → Type 1
Changes d b c a j t = ChangesIn d b c a a j t

abbrev pub IsLeast : ℝ → ℝ → ℝ → ℝ → ℝ → ℝ → Type 1
IsLeast d b c a j best = IsLeastIn d b c a a j best

abbrev pub Optimal : ℝ → ℝ → ℝ → ℝ → ℝ → ℝ → Type 1
Optimal d b c a j t = OptimalIn d b c a a j t
```

[rattle/velocity_state/specs/Motion.antt:9-10](../rattle/velocity_state/specs/Motion.antt#L9-L10)

```antt
abbrev pub Accurate : ℝ → ℝ → Type 0
Accurate best t = abs (t - best) ≤ rat (1 // (2 ^ 52)) * best + rat (3 // (2 ^ 1074))
```

[rattle/velocity_state/specs/Lib.antt:44-76](../rattle/velocity_state/specs/Lib.antt#L44-L76)

```antt
-- The duration is the least one, up to rounding.
abbrev pub LeastAt : ℚ → ℕ → ℕ → ℕ → ℕ → Profile → Type 1
LeastAt d v0 vf a j p =
    Optimal (rat d) (F v0) (F vf) (F a) (F j) (F p.0 ⊡ F p.1 ⊡ F p.2)

-- Every motion over x takes longer than p by 2⁻¹⁰ of its duration.
abbrev pub Slower : ℚ → ℕ → ℕ → ℕ → ℕ → Profile → Type 1
Slower x v0 vf a j p =
    let t = F p.0 ⊡ F p.1 ⊡ F p.2 in
    (u : ℝ) → Changes (rat x) (F v0) (F vf) (F a) (F j) u → t ⊡ t ⊛ rat (1 // (2 ^ 10)) ⊑ u

-- The velocity change e may stand for d only where all of this holds.
-- * e is that of the direct ramp between the two end states, rounded away from 0: the ramp ends at the number of the word n
--   or between it and its neighbour x (`Jump`, `Beside`). Nothing else may stand for d.
-- * The least time really jumps there: every motion over x takes longer than p by 2⁻¹⁰ of its duration.
-- * d lies strictly on the far side of the ramp, a rounding error of the two ends away, whose sizes add up to o, and by
--   at most 2⁻¹⁰ of its own size (`Rounding`). It lies within the end tolerance too.
-- * Every motion over d itself takes longer than p by 2⁻¹⁰ of its duration.
abbrev pub Aside : ℚ → ℚ → ℚ → ℕ → ℕ → ℕ → ℕ → Profile → Type 1
Aside o d e v0 vf a j p =
    Jump d e (value v0) (value vf) (value j) × Rounding d e o
    × ((m : ℚ) × Room (value a) (span (p.0, p.1, p.2)) m × (e ⊟ d ≼ m) × (d ⊟ e ≼ m))
    × Slower d v0 vf a j p
    × ((n : ℕ) × (x : ℕ) × (e ≡ value n) × Beside n x × Jump (value x) e (value v0) (value vf) (value j) × Slower (value x) v0 vf a j p)

abbrev pub NearbyAt : ℚ → ℚ → ℕ → ℕ → ℕ → ℕ → Profile → Type 1
NearbyAt o d v0 vf a j p = (e : ℚ) × Aside o d e v0 vf a j p × LeastAt e v0 vf a j p

abbrev pub FastestAt : ℚ → ℚ → ℕ → ℕ → ℕ → ℕ → Profile → Type 1
FastestAt o d v0 vf a j p = LeastAt d v0 vf a j p ⊎ NearbyAt o d v0 vf a j p

abbrev pub Fastest : ℕ → ℕ → ℕ → ℕ → ℕ → ℕ → Profile → Type 1
Fastest v0 a0 vf af a j p = FastestAt (scale v0 vf) (value vf ⊟ value v0) a0 af a j p
```

[rattle/velocity_state/src/check.rt:258-262](../rattle/velocity_state/src/check.rt#L258-L262)

```rt
#[total]
pub fn fastest<level l>(v0: u64, a0: u64, vf: u64, af: u64, a: u64, j: u64)
    -> Result<(u64, u64, u64, bool), Error>
    where l >= 1, logic l
    ensures optimal { specs.Answer v0 a0 vf af a j result }
```

## position_jerk_state

Lean fixes both endpoint velocities, takes zero acceleration at both ends and
integrates a Lipschitz acceleration. AnTT's `Moves` fixes the same signed
displacement `d` and velocities `v0` and `vf`, and carries acceleration `f`,
velocity `u` and position `p` together. On every subinterval an affine bound on
the acceleration must bound the change of velocity by its integral and the
change of position by its double integral. Integrating a Lean motion twice
gives both, and the attaining AnTT path is piecewise cubic in position. The
spec spells out this correspondence.

Lean's positive limits and endpoint bounds become part of `specs.Inputs`,
together with finiteness and numerical ranges. The total solver takes any six
binary64 words and answers `ErrorInvalidInput` exactly when they are not
`specs.Inputs`. It answers `ErrorTrajectoryDuration` only when `TooLong` holds:
that attained minimum is above 7000 s, or is within the duration error bound of
a time above 7000 s, which is what the rounded phases can sum to. It answers a
profile only when the minimum is at most 7000 s, but for the tolerance below.
`F` embeds the words' values into the reals, and `⊡` denotes real addition.
`ExactAt` compares the exact sum of the seven phase durations of the returned
profile with the attained minimum of `PositionJerkState1D.fastest_isLeast`.

The minimum jumps where the direct ramp stops reaching the target. `NearbyAt`
is the answer allowed there: the attained minimum for the displacement `e` of the direct ramp itself, rounded
to a word, when the asked `d` lies a rounding error past it. Every motion for `d`, and for the next word past
the ramp, takes longer by at least `2⁻¹⁰` of the returned time. Lean has no counterpart of it.

AnTT proves attainment and the lower bound itself: `Optimum.antt` gives the
two-ramp profile with a cruise and shows that no admissible motion is shorter,
and `Bridge.antt` places the solver's words next to it.

[lean/Trajectories/PositionJerkState1D.lean:435-437](../lean/Trajectories/PositionJerkState1D.lean#L435-L437)

```lean
theorem fastest_isLeast (hv : 0 < vMax) (ha : 0 < aMax) (hj : 0 < jMax)
    (h0 : |v0| ≤ vMax) (hf : |vf| ≤ vMax) :
    IsLeast {T | ∃ a, Motion D v0 vf vMax aMax jMax T a} (tStar D v0 vf vMax aMax jMax) := by
```

[rattle/position_jerk_state/specs/Motion.antt:30-50](../rattle/position_jerk_state/specs/Motion.antt#L30-L50)

```antt
abbrev pub Moves : ℝ → ℝ → ℝ → ℝ → ℝ → ℝ → ℝ → Type 1
Moves d v0 vf v a j t =
    (f u p : ℝ → ℝ) × (𝟘 ≤ t) × (f 𝟘 ≡ 𝟘) × (f t ≡ 𝟘)
    × (u 𝟘 ≡ v0) × (u t ≡ vf) × (p t - p 𝟘 ≡ d)
    × ((s : ℝ) → 𝟘 ≤ s → s ≤ t → (neg v ≤ u s) × (u s ≤ v))
    × Segment a j f u p 𝟘 t

abbrev pub IsLeast : ℝ → ℝ → ℝ → ℝ → ℝ → ℝ → ℝ → Type 1
IsLeast d v0 vf v a j best =
    Moves d v0 vf v a j best
    × ((t : ℝ) → Moves d v0 vf v a j t → best ≤ t)

abbrev pub Optimal : ℝ → ℝ → ℝ → ℝ → ℝ → ℝ → ℝ → Type 1
Optimal d v0 vf v a j t = (best : ℝ) × IsLeast d v0 vf v a j best × (best ≤ rat (7000 // 1)) × Accurate best t

-- Why a move is refused for its duration: the least duration is above 7000 s, or
-- a duration t within the error bound of it is, which is what the rounded phases sum to.
abbrev pub TooLong : ℝ → ℝ → ℝ → ℝ → ℝ → ℝ → Type 1
TooLong d v0 vf v a j =
    (best : ℝ) × IsLeast d v0 vf v a j best
    × ((rat (7000 // 1) < best) ⊎ ((t : ℝ) × (rat (7000 // 1) < t) × Accurate best t))
```

[rattle/position_jerk_state/specs/Motion.antt:10-11](../rattle/position_jerk_state/specs/Motion.antt#L10-L11)

```antt
abbrev pub Accurate : ℝ → ℝ → Type 0
Accurate best t = abs (t - best) ≤ rat (1 // (2 ^ 52)) * best + rat (4 // (2 ^ 1074))
```

[rattle/position_jerk_state/specs/Lib.antt:68-117](../rattle/position_jerk_state/specs/Lib.antt#L68-L117)

```antt
-- The duration is the least one, up to rounding.
abbrev pub ExactAt : ℚ → ℕ → ℕ → ℕ → ℕ → ℕ → Profile → Type 1
ExactAt d v0 vf v a j p =
    Optimal (rat d) (F v0) (F vf) (F v) (F a) (F j)
        (F p.0 ⊡ F p.0 ⊡ F p.1 ⊡ F p.2 ⊡ F p.3 ⊡ F p.3 ⊡ F p.4)

-- The S-curve ramp time over the reals, for a nonnegative velocity change.
abbrev pub RT : ℚ → ℚ → ℚ → ℝ
RT a j w = cond (qleb (j ⊠ w) (a ⊠ a))
    (rat {R = ℝ} (2 // 1) ⊛ sqrt (rat {R = ℝ} (w ÷ j))) (rat {R = ℝ} ((w ÷ a) ⊞ (a ÷ j)))

-- The displacement of the direct ramp from v0 to vf.
abbrev pub D0real : ℚ → ℚ → ℚ → ℚ → ℝ
D0real a j v0 vf =
    rat {R = ℝ} ((v0 ⊞ vf) ÷ (2 // 1)) ⊛ RT a j ((Q.max v0 vf) ⊟ (Q.min v0 vf))

-- The least time jumps between e and d. Where v0 and vf are both positive, a displacement just below that of the direct
-- ramp needs a detour through velocities below both, and where both are negative, one just above it. So d lies past the
-- direct ramp, on the side of the detours, and e on the ramp or on the other side.
abbrev pub Jump : ℚ → ℚ → ℚ → ℚ → ℚ → ℚ → Type 0
Jump d e v0 vf a j =
    ((Q.𝟘 ≺ v0) × (Q.𝟘 ≺ vf) × (rat {R = ℝ} d <ℝ D0real a j v0 vf) × (D0real a j v0 vf ≤ℝ rat {R = ℝ} e))
    ⊎ ((v0 ≺ Q.𝟘) × (vf ≺ Q.𝟘) × (D0real a j v0 vf <ℝ rat {R = ℝ} d) × (rat {R = ℝ} e ≤ℝ D0real a j v0 vf))

-- Every motion over x takes longer than p by 2⁻¹⁰ of its duration.
abbrev pub Slower : ℚ → ℕ → ℕ → ℕ → ℕ → ℕ → Profile → Type 1
Slower x v0 vf v a j p =
    let t = F p.0 ⊡ F p.0 ⊡ F p.1 ⊡ F p.2 ⊡ F p.3 ⊡ F p.3 ⊡ F p.4 in
    (u : ℝ) → Moves (rat x) (F v0) (F vf) (F v) (F a) (F j) u → t ⊡ t ⊛ rat (1 // (2 ^ 10)) ≤ℝ u

-- The displacement e may stand for d only where all of this holds.
-- * e is that of the direct ramp between the two end velocities, rounded away from 0: the ramp ends at the number of the
--   word n or between it and its neighbour x (`Jump`, `Beside`). Nothing else may stand for d.
-- * The least time really jumps there: every motion over x takes longer than p by 2⁻¹⁰ of its duration.
-- * d lies strictly on the far side of the ramp, a rounding error of the two ends away, whose sizes add up to o, and by
--   at most 2⁻¹⁰ of its own size (`Rounding`). It lies within the end tolerance too.
-- * Every motion over d itself takes longer than p by 2⁻¹⁰ of its duration.
abbrev pub Aside : ℚ → ℚ → ℚ → ℕ → ℕ → ℕ → ℕ → ℕ → Profile → Type 1
Aside o d e v0 vf v a j p =
    Jump d e (value v0) (value vf) (value a) (value j) × Rounding d e o
    × ((m : ℚ) × Room (value v) (total p.0 p.1 p.2 p.3 p.4) m × (e ⊟ d ≼ m) × (d ⊟ e ≼ m))
    × Slower d v0 vf v a j p
    × ((n : ℕ) × (x : ℕ) × (e ≡ value n) × Beside n x × Jump (value x) e (value v0) (value vf) (value a) (value j)
       × Slower (value x) v0 vf v a j p)

abbrev pub NearbyAt : ℚ → ℚ → ℕ → ℕ → ℕ → ℕ → ℕ → Profile → Type 1
NearbyAt o d v0 vf v a j p = (e : ℚ) × Aside o d e v0 vf v a j p × ExactAt e v0 vf v a j p

abbrev pub Fastest : ℚ → ℕ → ℕ → ℕ → ℕ → ℕ → ℕ → Profile → Type 1
Fastest o d v0 vf v a j p = ExactAt (value d) v0 vf v a j p ⊎ NearbyAt o (value d) v0 vf v a j p
```

[rattle/position_jerk_state/specs/Lib.antt:371-374](../rattle/position_jerk_state/specs/Lib.antt#L371-L374)

```antt
abbrev pub Answer : ℚ → ℕ → ℕ → ℕ → ℕ → ℕ → ℕ → Result Profile check-Error → Type 1
Answer o d v0 vf v a j (Ok p) = Inputs d v0 vf v a j × Safe d v0 vf v a j p × Fastest o d v0 vf v a j p
Answer o d v0 vf v a j (Err InvalidInput) = Lift (¬ (Inputs d v0 vf v a j))
Answer o d v0 vf v a j (Err TrajectoryDuration) = Inputs d v0 vf v a j × Refused d v0 vf v a j
```

[rattle/position_jerk_state/src/check.rt:155-159](../rattle/position_jerk_state/src/check.rt#L155-L159)

```rt
pub fn fastest<level l>(d: u64, v0: u64, vf: u64, v: u64, a: u64, j: u64)
    -> Result<(u64, u64, u64, u64, u64, bool), Error>
    where l >= 1, logic l
    ensures optimal { specs.Answer (specs.scale 0 d) d v0 vf v a j result }
    ensures rounded { specs.WordsAt (specs.scale 0 d) d v0 vf v a j result }
```

## position_state

Lean fixes both endpoint velocities and integrates velocity to
obtain the displacement. AnTT's `Changes` fixes the same signed
displacement `d`. The position increments must respect every affine bound on
the velocity over each subinterval. Integrating such a bound gives
this property for any Lean motion. The attaining AnTT path has a piecewise
quadratic position whose derivative is the specified velocity.

Lean's positive limits and velocity bounds become part of
`specs.Inputs`, together with finiteness and numerical range bounds.
The total solver takes any five binary64 words and answers
`ErrorInvalidInput` exactly when they are not `specs.Inputs`. It answers
`ErrorTrajectoryDuration` only when that attained minimum is above 7000 s,
and a profile only when it is at most 7000 s, but for the tolerance below.
`F` embeds their values into the reals, and `⊡` denotes real addition.
`ExactAt` compares the exact sum of the three returned durations with the
same attained minimum as in `PositionState1D.fastest_isLeast`.

The minimum jumps where the direct ramp stops reaching the target. `NearbyAt`
is the answer allowed there: the attained minimum for the displacement `e` of the direct ramp itself, rounded
to a word, when the asked `d` lies a rounding error past it. Every motion for `d`, and for the next word past
the ramp, takes longer by at least `2⁻¹⁰` of the returned time. Lean has no counterpart of it.

[lean/Trajectories/PositionState1D.lean:277-278](../lean/Trajectories/PositionState1D.lean#L277-L278)

```lean
theorem fastest_isLeast (hv : 0 < vMax) (ha : 0 < aMax) (hv0 : |v0| ≤ vMax) (hvf : |vf| ≤ vMax) :
    IsLeast {T | ∃ v, Moves D v0 vf vMax aMax T v} (tStar D v0 vf vMax aMax) := by
```

[rattle/position_state/specs/Motion.antt:24-35](../rattle/position_state/specs/Motion.antt#L24-L35)

```antt
abbrev pub Changes : ℝ → ℝ → ℝ → ℝ → ℝ → ℝ → Type 1
Changes d b c a j t =
    (f v : ℝ → ℝ) × (𝟘 ≤ t) × (f 𝟘 ≡ b) × (f t ≡ c)
    × (v t - v 𝟘 ≡ d) × Segment a j f v 𝟘 t

abbrev pub IsLeast : ℝ → ℝ → ℝ → ℝ → ℝ → ℝ → Type 1
IsLeast d b c a j best =
    Changes d b c a j best
    × ((t : ℝ) → Changes d b c a j t → best ≤ t)

abbrev pub Optimal : ℝ → ℝ → ℝ → ℝ → ℝ → ℝ → Type 1
Optimal d b c a j t = (best : ℝ) × IsLeast d b c a j best × (best ≤ rat (7000 // 1)) × Accurate best t
```

[rattle/position_state/specs/Motion.antt:9-10](../rattle/position_state/specs/Motion.antt#L9-L10)

```antt
abbrev pub Accurate : ℝ → ℝ → Type 0
Accurate best t = abs (t - best) ≤ rat (1 // (2 ^ 52)) * best + rat (3 // (2 ^ 1074))
```

[rattle/position_state/specs/Lib.antt:40-72](../rattle/position_state/specs/Lib.antt#L40-L72)

```antt
-- The duration is the least one, up to rounding.
abbrev pub LeastAt : ℚ → ℕ → ℕ → ℕ → ℕ → Profile → Type 1
LeastAt d v0 vf a j p =
    Optimal (rat d) (F v0) (F vf) (F a) (F j) (F p.0 ⊡ F p.1 ⊡ F p.2)

-- Every motion over x takes longer than p by 2⁻¹⁰ of its duration.
abbrev pub Slower : ℚ → ℕ → ℕ → ℕ → ℕ → Profile → Type 1
Slower x v0 vf a j p =
    let t = F p.0 ⊡ F p.1 ⊡ F p.2 in
    (u : ℝ) → Changes (rat x) (F v0) (F vf) (F a) (F j) u → t ⊡ t ⊛ rat (1 // (2 ^ 10)) ⊑ u

-- The displacement e may stand for d only where all of this holds.
-- * e is that of the direct ramp between the two end states, rounded away from 0: the ramp ends at the number of the word n
--   or between it and its neighbour x (`Jump`, `Beside`). Nothing else may stand for d.
-- * The least time really jumps there: every motion over x takes longer than p by 2⁻¹⁰ of its duration.
-- * d lies strictly on the far side of the ramp, a rounding error of the two ends away, whose sizes add up to o, and by
--   at most 2⁻¹⁰ of its own size (`Rounding`). It lies within the end tolerance too.
-- * Every motion over d itself takes longer than p by 2⁻¹⁰ of its duration.
abbrev pub Aside : ℚ → ℚ → ℚ → ℕ → ℕ → ℕ → ℕ → Profile → Type 1
Aside o d e v0 vf a j p =
    Jump d e (value v0) (value vf) (value j) × Rounding d e o
    × ((m : ℚ) × Room (value a) (span (p.0, p.1, p.2)) m × (e ⊟ d ≼ m) × (d ⊟ e ≼ m))
    × Slower d v0 vf a j p
    × ((n : ℕ) × (x : ℕ) × (e ≡ value n) × Beside n x × Jump (value x) e (value v0) (value vf) (value j) × Slower (value x) v0 vf a j p)

abbrev pub NearbyAt : ℚ → ℚ → ℕ → ℕ → ℕ → ℕ → Profile → Type 1
NearbyAt o d v0 vf a j p = (e : ℚ) × Aside o d e v0 vf a j p × LeastAt e v0 vf a j p

abbrev pub FastestAt : ℚ → ℚ → ℕ → ℕ → ℕ → ℕ → Profile → Type 1
FastestAt o d v0 vf a j p = LeastAt d v0 vf a j p ⊎ NearbyAt o d v0 vf a j p

abbrev pub Fastest : ℕ → ℕ → ℕ → ℕ → ℕ → Profile → Type 1
Fastest d v0 vf a j p = FastestAt (scale 0 d) (value d) v0 vf a j p
```

[rattle/position_state/src/check.rt:139-143](../rattle/position_state/src/check.rt#L139-L143)

```rt
#[total]
pub fn fastest<level l>(d: u64, v0: u64, vf: u64, a: u64, j: u64)
    -> Result<(u64, u64, u64, bool), Error>
    where l >= 1, logic l
    ensures optimal { specs.Answer d v0 vf a j result }
```

## position_jerk_general

Lean minimizes over all admissible accelerations. Its closed time is the
minimum of the finite set of signed envelope contacts.

The theorem's hypotheses are the `variable … include` lines above it: positive limits `V`, `A`, `J`; `|v0|, |vf| ≤ V`;
`|a0|, |af| ≤ A`; and the two directional conditions, `|v0 + a0·|a0|/(2J)| ≤ V` and `|vf − af·|af|/(2J)| ≤ V`.

[lean/Trajectories/PositionJerkGeneral1D.lean:531-534](../lean/Trajectories/PositionJerkGeneral1D.lean#L531-L534)

```lean
theorem closed_isLeast :
    IsLeast {T | ∃ a, Motion D v0 a0 vf af V A J T a} (tClosed D v0 a0 vf af V A J) := by
  rw [← tStar_eq_tClosed hv ha hj h0 ha0 hf haf hs he]
  exact fastest_isLeast hv ha hj h0 ha0 hf haf hs he
```

AnTT uses two successive primitives, from acceleration to velocity and
from velocity to position. Each satisfies affine integral comparison
on every subinterval, including with negative weights. The endpoint
constraints include the initial and final accelerations.

The comparison with Lean uses the following argument by hand. Ordinary
integrals satisfy the affine bounds by monotonicity. Conversely, use
weights 1 and −1 with constant bounds on each piece of a partition.
Summing puts the primitive change between the lower and upper sums.
The acceleration is Lipschitz, so both sums converge to its integral.
The resulting velocity is continuous and the same argument applies to
position.

[rattle/position_jerk_general/specs/Motion.antt:11-31](../rattle/position_jerk_general/specs/Motion.antt#L11-L31)

```antt
abbrev pub Primitive : ℝ → (ℝ → ℝ) → (ℝ → ℝ) → Type 1
Primitive t f g =
    (x y : ℝ) → 𝟘 ≤ x → x ≤ y → y ≤ t →
    (w m b : ℝ) → ((s : ℝ) → x ≤ s → s ≤ y → w * f s ≤ m * s + b)
        → w * (g y - g x) ≤ (y - x) * (½ * m * (x + y) + b)

abbrev pub Motion : ℝ → ℝ → ℝ → ℝ → ℝ → ℝ → ℝ → ℝ → ℝ → Type 1
Motion d u b w f v a j t =
    (g r x : ℝ → ℝ) × (𝟘 ≤ t)
    × (g 𝟘 ≡ b) × (g t ≡ f) × (r 𝟘 ≡ u) × (r t ≡ w) × (x t - x 𝟘 ≡ d)
    × ((s : ℝ) → 𝟘 ≤ s → s ≤ t → (neg a ≤ g s) × (g s ≤ a) × (neg v ≤ r s) × (r s ≤ v))
    × ((s q : ℝ) → 𝟘 ≤ s → s ≤ q → q ≤ t → (neg (j * (q - s)) ≤ g q - g s) × (g q - g s ≤ j * (q - s)))
    × Primitive t g r × Primitive t r x

abbrev pub IsLeast : ℝ → ℝ → ℝ → ℝ → ℝ → ℝ → ℝ → ℝ → ℝ → Type 1
IsLeast d u b w f v a j best =
    Motion d u b w f v a j best
    × ((t : ℝ) → Motion d u b w f v a j t → best ≤ t)

abbrev pub Accurate : ℝ → ℝ → ℝ → Type 0
Accurate j best t = abs (t - j * best) ≤ rat (1 // (2 ^ 52)) * j * best + rat (1 // (2 ^ 1074))
```

Lean's hypotheses become `Inputs`: positive limits, end states within them,
and the two directional conditions (`Turns`), together with finiteness and
numerical range bounds. The solver is total. It answers `ErrorInvalidInput`
exactly when the words are not `Inputs`, `ErrorTrajectoryDuration` only when
the attained minimum is above 7000 s, and a row only when it is at most
7000 s, but for the tolerance below. There is no other premise and no fallback.

`Exact` is the attained minimum of Lean's theorem. The minimum jumps where the
least contact of an envelope disappears. `Nearby` is the answer allowed there:
the attained minimum for the end `e` of a motion that gets further than all that take a little longer, rounded to a word, when the
asked `d` lies a rounding error beyond it. Every motion for `d`, and for the next word beyond,
takes longer by at least `2⁻¹⁰` of the returned time. Lean has no counterpart of it.

[rattle/position_jerk_general/specs/Lib.antt:87-95](../rattle/position_jerk_general/specs/Lib.antt#L87-L95)

```antt
abbrev pub Answer : ℕ → ℕ → ℕ → ℕ → ℕ → ℕ → ℕ → ℕ → Result (Bool × Words) check-Error → Type 1
Answer d u b w f v a j (Ok p) =
    Inputs d u b w f v a j
    × Safe (real (value d)) (real (value u)) (real (value b)) (real (value w)) (real (value f)) (real (value v)) (real (value a)) (real (value j)) p
    × Fastest (value d) (scale 0 d) (value u) (value b) (value w) (value f) (value v) (value a) (value j) p
Answer d u b w f v a j (Err InvalidInput) = Lift (¬ (Inputs d u b w f v a j))
Answer d u b w f v a j (Err TrajectoryDuration) =
    Inputs d u b w f v a j
    × TooLong (real (value d)) (real (value u)) (real (value b)) (real (value w)) (real (value f)) (real (value v)) (real (value a)) (real (value j))
```

AnTT does not use Lean's list of contacts. It proves `IsLeast` itself, from
the furthest profile of each duration (`Level`, `Place`, `Attain`), and that
the exact tests of the search decide whether this least time is at most t
(`Verdict`, `Judge`). In `Exact`, `total` is J times the duration of the
row. `Follows` drives the row's phases one after the other from the start
and bounds acceleration and speed at every instant.

[rattle/position_jerk_general/specs/Contract.antt:61-65](../rattle/position_jerk_general/specs/Contract.antt#L61-L65)

```antt
abbrev pub Safe : (d u b w f v a j : ℝ) → Bool × Words → Type 1
Safe d u b w f v a j (t, row) =
    (𝟘 ≤ real (value row.4))
    × ((i : ℝ) → j * i ≡ 𝟙
      → Follows (v + slack * v) a (phases t row b f j i) 𝟘 u b (Arrives d w f v i (i * total t row b f)))
```

[rattle/position_jerk_general/specs/Contract.antt:88-135](../rattle/position_jerk_general/specs/Contract.antt#L88-L135)

```antt
-- 7000 s, above which a least time is refused.
abbrev pub longest : ℝ
longest = rat (7000 // 1)

-- The least time of all motions, which the row takes up to 2⁻⁵² of it and 2⁻¹⁰⁷⁴ / j. When that
-- is 0, which it is for a state that is already the one asked for, so is the time of the row.
abbrev pub Exact : (d u b w f v a j : ℝ) → Bool × Words → Type 1
Exact d u b w f v a j (t, row) =
    (best : ℝ) × IsLeast d u b w f v a j best × (best ≤ longest) × Accurate j best (total t row b f)
    × (best ≤ 𝟘 → total t row b f ≡ 𝟘)

-- Every motion over x takes longer than the row by 2⁻¹⁰ of the row's time.
abbrev pub Slower : (x u b w f v a j : ℚ) → Bool × Words → Type 1
Slower x u b w f v a j (t, row) =
    let T = total t row (real b) (real f) in
    (s : ℝ) → Motion (real x) (real u) (real b) (real w) (real f) (real v) (real a) (real j) s → T + T * rat (1 // (2 ^ 10)) ≤ real j * s

-- The displacement e may stand for d only where all of this holds.
-- * e is that of a motion that gets further than all that take a little longer, one of the five kinds in Jump.antt,
--   rounded: that motion ends at the number of the word n or between it and its neighbour x, which lies on the side of d
--   (`jumps`, `Beside`). Nothing else may stand for d.
-- * The least time really jumps there: every motion for x takes longer than the row by 2⁻¹⁰ of its time.
-- * d lies strictly beyond the end of that motion (`jumps`), a rounding error of the two positions away, whose sizes
--   add up to o, and by at most 2⁻¹⁰ of its own size (`Rounding`).
-- * It lies within the end tolerance too, here times j.
-- * Every motion for d itself takes longer than the row by 2⁻¹⁰ of its time.
abbrev pub Aside : (d e o u b w f v a j : ℚ) → Bool × Words → Type 1
Aside d e o u b w f v a j (t, row) =
    let T = total t row (real b) (real f) in
    (jumps d e u b w f a j ≡ true)
    × Rounding d e o
    × (abs (real j * real e - real j * real d) ≤ slack * real v * (T + rat (1 // (2 ^ 1022))))
    × (𝟘 ≤ T)
    × Slower d u b w f v a j (t, row)
    × ((n : ℕ) × (x : ℕ) × (e ≡ value n) × Beside n x × (jumps (value x) e u b w f a j ≡ true) × Slower (value x) u b w f v a j (t, row))

-- `Exact` holds for such a displacement e. So here too the row takes no time when the least time for d is 0.
abbrev pub Nearby : (d o u b w f v a j : ℚ) → Bool × Words → Type 1
Nearby d o u b w f v a j p =
    (e : ℚ) × Aside d e o u b w f v a j p × Exact (real e) (real u) (real b) (real w) (real f) (real v) (real a) (real j) p

abbrev pub Fastest : (d o u b w f v a j : ℚ) → Bool × Words → Type 1
Fastest d o u b w f v a j p =
    Exact (real d) (real u) (real b) (real w) (real f) (real v) (real a) (real j) p ⊎ Nearby d o u b w f v a j p

-- Every motion takes longer than 7000 s.
abbrev pub TooLong : (d u b w f v a j : ℝ) → Type 1
TooLong d u b w f v a j = (best : ℝ) × IsLeast d u b w f v a j best × (best ≤ longest → ⊥)
```

[rattle/position_jerk_general/src/check.rt:346-349](../rattle/position_jerk_general/src/check.rt#L346-L349)

```rt
pub fn fastest<level l>(d: u64, u: u64, b: u64, w: u64, f: u64, v: u64, a: u64, j: u64)
    -> Result<(bool, (u64, u64, u64, u64, u64)), Error>
    where l >= 1, logic l
    ensures optimal { specs.Answer d u b w f v a j result }
```
