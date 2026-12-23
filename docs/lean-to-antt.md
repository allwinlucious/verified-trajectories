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

[lean/Trajectories/Velocity1D.lean:64-65](../lean/Trajectories/Velocity1D.lean#L64-L65)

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

[rattle/velocity/specs/Lib.antt:106-113](../rattle/velocity/specs/Lib.antt#L106-L113)

```antt
abbrev pub Accurate : ℚ → Float → Type 0
Accurate best t = abs (val t - best) ≤ 1 // (2 ^ 51) * best + 1 // (2 ^ 1074)

abbrev pub Optimal : Float → Float → Float → Float → Float → Type 1
Optimal v0 vf hi lo t =
    let best = t_star v0 vf hi lo in
    (t ≡ fast_time v0 vf hi lo) × Accurate best t
    × Motion.IsLeast (real v0) (real vf) (real hi) (real lo) (rat best)
```

[rattle/velocity/src/motion.rt:83-83](../rattle/velocity/src/motion.rt#L83-L83)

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

[rattle/position/specs/Lib.antt:159-171](../rattle/position/specs/Lib.antt#L159-L171)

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

[rattle/position/src/motion.rt:92-92](../rattle/position/src/motion.rt#L92-L92)

```rt
    ensures optimal { specs.OnOk1 (λ p. specs.Optimal d v a p.0) result }
```

[rattle/position/src/motion.rt:133-133](../rattle/position/src/motion.rt#L133-L133)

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

[rattle/scurve/specs/Lib.antt:79-80](../rattle/scurve/specs/Lib.antt#L79-L80)

```antt
abbrev pub Least : Float → Float → Float → Float → ℝ → Type 1
Least v0 vf a j best = Motion.IsLeast (rat (change v0 vf)) (rat (val a)) (rat (val j)) best
```

[rattle/scurve/specs/Lib.antt:124-127](../rattle/scurve/specs/Lib.antt#L124-L127)

```antt
abbrev pub Optimal : Float → Float → Float → Float → Float → Type 1
Optimal v0 vf a j t =
    (best : ℝ) × Least v0 vf a j best × Motion.Accurate best (rat (val t))
    × (change v0 vf ≤ capacity t_hi a j)
```

[rattle/scurve/specs/Lib.antt:135-137](../rattle/scurve/specs/Lib.antt#L135-L137)

```antt
abbrev pub OptimalResult : Float → Float → Float → Float → Result (Float × Float × Float) motion-Error → Type 1
OptimalResult v0 vf a j (Ok p) = Optimal v0 vf a j p.0
OptimalResult v0 vf a j (Err e) = Refused v0 vf a j e
```

[rattle/scurve/src/motion.rt:164-164](../rattle/scurve/src/motion.rt#L164-L164)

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

[lean/Trajectories/PositionJerk1D.lean:721-722](../lean/Trajectories/PositionJerk1D.lean#L721-L722)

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

[rattle/position_jerk/specs/Lib.antt:148-156](../rattle/position_jerk/specs/Lib.antt#L148-L156)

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
`|a0| ≤ aMax` and `a0 ^ 2 ≤ 2 * j * (vMax - |v0|)` all become
`specs.Inputs v0 a0 v_max a_max j`, where the limits are also finite and in
`[1e-6, 1e9)`. `stop` has no `requires`: it returns an error for other inputs,
and for a stop longer than `7e3 s`, so `Optimal` holds of every profile it
does return (`specs.OnOk1`). `Optimal` also bounds `best` and the returned
duration by `7e3 s`, which the Lean theorem, having no cap, does not.

[lean/Trajectories/Brake.lean:455-458](../lean/Trajectories/Brake.lean#L455-L458)

```lean
theorem optimal_stop (hv : 0 < vMax) (ha : 0 < aMax) (hj : 0 < j) (hv0 : |v0| ≤ vMax)
    (ha0 : |a0| ≤ aMax) (hstate : a0 ^ 2 ≤ 2 * j * (vMax - |v0|)) :
    ∃ Topt, IsLeast {T | ∃ a, Stops v0 a0 vMax aMax j T a} Topt ∧
      IsLeast {T | Allowed v0 a0 aMax j T} Topt := by
```

[lean/Trajectories/Brake.lean:25-27](../lean/Trajectories/Brake.lean#L25-L27)

```lean
theorem exists_stop (hv : 0 < vMax) (ha : 0 < aMax) (hj : 0 < j) (hv0 : |v0| ≤ vMax)
    (ha0 : |a0| ≤ aMax) (hstate : a0 ^ 2 ≤ 2 * j * (vMax - |v0|)) :
    ∃ T a, Stops v0 a0 vMax aMax j T a ∧ T ≤ vMax / aMax + 2 * aMax / j := by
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

[rattle/brake/specs/Lib.antt:239-251](../rattle/brake/specs/Lib.antt#L239-L251)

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

[rattle/brake/src/motion.rt:68-68](../rattle/brake/src/motion.rt#L68-L68)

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
and a profile only when it is at most 7000 s. `F` embeds their values into the
reals. In `Fastest`, `⊖` and `⊡` denote real subtraction and addition.
The exact sum of the three returned durations is compared with the
same attained minimum as in `VelocityState1D.fastest_isLeast`.

[lean/Trajectories/VelocityState1D.lean:442-444](../lean/Trajectories/VelocityState1D.lean#L442-L444)

```lean
theorem fastest_isLeast (ha : 0 < aMax) (hj : 0 < j)
    (ha0 : |a0| ≤ aMax) (haf : |af| ≤ aMax) :
    IsLeast {T | ∃ a, Motion v0 a0 vf af aMax j T a} (tStar v0 a0 vf af aMax j) := by
```

[rattle/velocity_state/specs/Motion.antt:24-35](../rattle/velocity_state/specs/Motion.antt#L24-L35)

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

[rattle/velocity_state/specs/Motion.antt:9-10](../rattle/velocity_state/specs/Motion.antt#L9-L10)

```antt
abbrev pub Accurate : ℝ → ℝ → Type 0
Accurate best t = abs (t - best) ≤ rat (1 // (2 ^ 52)) * best + rat (3 // (2 ^ 1074))
```

[rattle/velocity_state/specs/Lib.antt:60-62](../rattle/velocity_state/specs/Lib.antt#L60-L62)

```antt
abbrev pub Fastest : ℕ → ℕ → ℕ → ℕ → ℕ → ℕ → Profile → Type 1
Fastest v0 a0 vf af a j p =
    Optimal (F vf ⊖ F v0) (F a0) (F af) (F a) (F j) (F p.0 ⊡ F p.1 ⊡ F p.2)
```

[rattle/velocity_state/src/check.rt:55-59](../rattle/velocity_state/src/check.rt#L55-L59)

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
together with finiteness and numerical ranges. The total solver takes binary64
words, which `F` embeds into the reals. In `Fastest`, `⊡` denotes real
addition. The exact sum of the seven phase durations of the returned profile is
compared with the attained minimum of `PositionJerkState1D.fastest_isLeast`.

AnTT proves attainment and the lower bound itself: `Optimum.antt` gives the
two-ramp profile with a cruise and shows that no admissible motion is shorter,
and `Bridge.antt` places the solver's words next to it.

[lean/Trajectories/PositionJerkState1D.lean:435-437](../lean/Trajectories/PositionJerkState1D.lean#L435-L437)

```lean
theorem fastest_isLeast (hv : 0 < vMax) (ha : 0 < aMax) (hj : 0 < jMax)
    (h0 : |v0| ≤ vMax) (hf : |vf| ≤ vMax) :
    IsLeast {T | ∃ a, Motion D v0 vf vMax aMax jMax T a} (tStar D v0 vf vMax aMax jMax) := by
```

[rattle/position_jerk_state/specs/Motion.antt:28-41](../rattle/position_jerk_state/specs/Motion.antt#L28-L41)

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
Optimal d v0 vf v a j t = (best : ℝ) × IsLeast d v0 vf v a j best × Accurate best t
```

[rattle/position_jerk_state/specs/Motion.antt:8-9](../rattle/position_jerk_state/specs/Motion.antt#L8-L9)

```antt
abbrev pub Accurate : ℝ → ℝ → Type 0
Accurate best t = abs (t - best) ≤ rat (1 // (2 ^ 52)) * best + rat (4 // (2 ^ 1074))
```

[rattle/position_jerk_state/specs/Lib.antt:62-65](../rattle/position_jerk_state/specs/Lib.antt#L62-L65)

```antt
abbrev pub Fastest : ℕ → ℕ → ℕ → ℕ → ℕ → ℕ → Profile → Type 1
Fastest d v0 vf v a j p =
    Optimal (F d) (F v0) (F vf) (F v) (F a) (F j)
        (F p.0 ⊡ F p.0 ⊡ F p.1 ⊡ F p.2 ⊡ F p.3 ⊡ F p.3 ⊡ F p.4)
```

[rattle/position_jerk_state/src/check.rt:5-11](../rattle/position_jerk_state/src/check.rt#L5-L11)

```rt
#[total]
pub fn fastest<level l>(d: u64, v0: u64, vf: u64, v: u64, a: u64, j: u64) -> (u64, u64, u64, u64, u64, bool)
    where l >= 1, logic l
    ensures optimal {
        specs.Inputs d v0 vf v a j →
        specs.Safe d v0 vf v a j result × specs.Fastest d v0 vf v a j result
    }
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
and a profile only when it is at most 7000 s. `F` embeds their values into the
reals. In `Fastest`, `⊡` denotes real addition.
The exact sum of the three returned durations is compared with the
same attained minimum as in `PositionState1D.fastest_isLeast`.

[lean/Trajectories/PositionState1D.lean:751-752](../lean/Trajectories/PositionState1D.lean#L751-L752)

```lean
theorem fastest_isLeast (hv : 0 < vMax) (ha : 0 < aMax) (hv0 : |v0| ≤ vMax) (hvf : |vf| ≤ vMax) :
    IsLeast {T | ∃ v, Moves D v0 vf vMax aMax T v} (tStar D v0 vf vMax aMax) :=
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

[rattle/position_state/specs/Lib.antt:60-62](../rattle/position_state/specs/Lib.antt#L60-L62)

```antt
abbrev pub Fastest : ℕ → ℕ → ℕ → ℕ → ℕ → Profile → Type 1
Fastest d v0 vf a j p =
    Optimal (F d) (F v0) (F vf) (F a) (F j) (F p.0 ⊡ F p.1 ⊡ F p.2)
```

[rattle/position_state/src/check.rt:55-59](../rattle/position_state/src/check.rt#L55-L59)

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

[lean/Trajectories/PositionJerkGeneral1D.lean:530-533](../lean/Trajectories/PositionJerkGeneral1D.lean#L530-L533)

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

[rattle/position_jerk_general/specs/Motion.antt:24-30](../rattle/position_jerk_general/specs/Motion.antt#L24-L30)

```antt
abbrev pub IsLeast : ℝ → ℝ → ℝ → ℝ → ℝ → ℝ → ℝ → ℝ → ℝ → Type 1
IsLeast d u b w f v a j best =
    Motion d u b w f v a j best
    × ((t : ℝ) → Motion d u b w f v a j t → best ≤ t)

abbrev pub Accurate : ℝ → ℝ → ℝ → Type 0
Accurate j best t = abs (t - j * best) ≤ rat (1 // (2 ^ 52)) * j * best + rat (1 // (2 ^ 1074))
```

**Proved with no premise: the inputs that need no search.** Identical states,
one rising line and travel at the speed limit, each in either direction, form
this class. `flip` negates a word and keeps zero canonical.

[rattle/position_jerk_general/specs/Lib.antt:213-220](../rattle/position_jerk_general/specs/Lib.antt#L213-L220)

```antt
-- Identical states, one rising line, or travel at the speed limit, in either direction.
abbrev pub Direct : ℕ → ℕ → ℕ → ℕ → ℕ → ℕ → ℕ → Type 0
Direct d u b w f v j =
    ((d ≡ 0) × (u ≡ w) × (b ≡ f))
    ⊎ Rise d u b w f j
    ⊎ Rise (flip d) (flip u) (flip b) (flip w) (flip f) j
    ⊎ Cruise d u b w f v
    ⊎ Cruise (flip d) (flip u) (flip b) (flip w) (flip f) v
```

For every valid input in the class, `closed_form` returns a row, so there is
no fallback. The row satisfies `Contact` and `Timed`, its exact real optimum
exists, nothing is faster, and the time bound holds (`Certified`, on the
reflected inputs when the second component is true). The binary takes this
function first.

[rattle/position_jerk_general/src/direct.rt:104-115](../rattle/position_jerk_general/src/direct.rt#L104-L115)

```rust
// The solutions that need no search, as (found, mirrored, p, z, c). Holds are zero.
#[total]
pub fn closed_form<level l>(d: u64, u: u64, b: u64, w: u64, f: u64, v: u64, a: u64, j: u64)
    -> (bool, bool, u64, u64, u64)
    where l >= 1, logic l
    ensures accepts {
        specs.Inputs d u b w f v a j → specs.Direct d u b w f v j → result.0 ≡ true
    }
    ensures solved {
        specs.Inputs d u b w f v a j → result.0 ≡ true
        → specs.Solved d u b w f v a j result.1 result.2 result.3 result.4
    }
```

For every other input, each candidate word n represents the interval from
F(n) to F(n+1) in units of J times seconds. The following **premise remains
unproved for the search**. Each listed interval must contain a feasible
time for the exact input. The representatives must include a time no
later than any competitor. For several roots in one interval choose the
earliest one.

[rattle/position_jerk_general/specs/Lib.antt:105-118](../rattle/position_jerk_general/specs/Lib.antt#L105-L118)

```antt
-- For coincident words take the earliest represented real contact.
abbrev pub Cover : ℕ → ℕ → ℕ → ℕ → ℕ → ℕ → ℕ → ℕ → List ℕ → Type 1
Cover d u b w f v a j words =
    let path = Motion.Motion (F d) (F u) (F b) (F w) (F f) (F v) (F a) (F j) in
    (time : ℕ → ℝ)
    × ((n : ℕ) → Listed n words → (n < top) × path (time n)
        × (F n ≤ℝ F j ⊛ time n) × (F j ⊛ time n ≤ℝ F (n + 1)))
    × ((t : ℝ) → path t → (n : ℕ) × Listed n words × (time n ≤ℝ t))

abbrev pub Optimal : ℕ → ℕ → ℕ → ℕ → ℕ → ℕ → ℕ → ℕ → ℕ → ℕ → ℕ → ℕ → ℕ → Type 1
Optimal d u b w f v a j p z h k c =
    (best : ℝ) × Motion.IsLeast (F d) (F u) (F b) (F w) (F f) (F v) (F a) (F j) best
    × Motion.IsLeast (neg (F d)) (neg (F u)) (neg (F b)) (neg (F w)) (neg (F f)) (F v) (F a) (F j) best
    × Motion.Accurate (F j) best (rat (Scaled b f p z h k c))
```

[Minimum.antt](../rattle/position_jerk_general/proofs/Minimum.antt)
shows that the least word belongs to any accepted list. Its representative
is no later than any other representative, since successive intervals
share just one endpoint. Applying the second part of `Cover` gives
`IsLeast`. Negating both integrands and their primitives carries the result
back through reflection. The time check puts the exact duration sum
in the same interval as the real minimum. The
[word spacing proof](../rattle/position_jerk_general/proofs/Words.antt)
bounds the width by 2⁻⁵² times the lower endpoint plus 2⁻¹⁰⁷⁴,
even when the switches nearly cancel.

For the reserved phase, [the rounding proof](../rattle/position_jerk_general/proofs/Residual.antt)
uses the monotonicity of the gaps between consecutive words. If the
other phases sum to a value between zero and the upper endpoint,
`fill` puts the total inside the interval by rounding the remaining
time up. The validator accepts every profile satisfying both the
algebraic safety checks and the time interval check.

[rattle/position_jerk_general/src/motion.rt:237-250](../rattle/position_jerk_general/src/motion.rt#L237-L250)

```rust
#[total]
pub fn run_case<level l>(d: u64, u: u64, b: u64, w: u64, f: u64, v: u64, a: u64, j: u64,
                p: u64, z: u64, h: u64, k: u64, c: u64, words: &[u64]) -> bool
    where l >= 1, logic l
    ensures { specs.Inputs d u b w f v a j → specs.Safe d u b w f v a j p z h k c result }
    ensures accepts {
        specs.Inputs d u b w f v a j → specs.Contact d u b w f v a j p z h k c
        → specs.Timed b f p z h k c (specs.shortest words.now) → result ≡ true
    }
    ensures timing { result ≡ true → specs.Timed b f p z h k c (specs.shortest words.now) }
    ensures optimal {
        specs.Inputs d u b w f v a j → result ≡ true → specs.Cover d u b w f v a j words.now
        → specs.Optimal d u b w f v a j p z h k c
    }
```

The safety conclusion needs no search premise. The optimality conclusion
also needs `Cover`. The binary still lacks an AnTT proof that a valid input
outside the class above produces a list satisfying `Cover` and an accepted
profile. See the [binary64 spec](../spec/position-jerk-general-1dof.md#binary64-solver)
for the scaled units and the fallback spline.
