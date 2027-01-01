# From Lean to AnTT

A minimum time needs two proofs. Some motion finishes in that time, and every admissible motion takes at least that long. Lean packages these
facts in `IsLeast` over a set of times, about real numbers. The program answers in binary64 numbers, so its contract says the same with errors:
the answer ends next to the target, and no motion that ends a little closer than that is shorter by more than a small share.

Lean uses Mathlib reals. AnTT uses Dedekind reals for motion and embeds the exact values of the binary64 inputs into them. The sections below
say why the motion models agree. Checking that correspondence still takes a human reader.

## How the planner is built

1. **[The specification](../spec/motion.md)** says in words what the planner has to do.
2. **Lean:** the theorems of [`lean/Trajectories/`](../lean/Trajectories/) are about real numbers, separately from any code.
3. **AnTT and Rattle:** every crate of [`rattle/`](../rattle/) has the same layout: `src/` (the code and its contracts), `specs/`
   (the definitions the contracts use) and `proofs/` (AnTT, checked by the build).
4. **Binary:** the compiler checks the proof and only then emits machine code.

This page is about the step from 2 to 3 for the planner, [`fast`](../rattle/fast/). What each crate promises is in
[What is proved, crate by crate](trust.md#what-is-proved-crate-by-crate), and what this step leaves to trust in
[The step from Lean to Rattle](trust.md#the-step-from-lean-to-rattle).

## With a jerk limit

Lean minimizes over all admissible accelerations. Its closed time is the minimum of the finite set of signed envelope contacts.

The theorem's hypotheses are the `variable … include` lines above it: positive limits `V`, `A`, `J`; `|v0|, |vf| ≤ V`;
`|a0|, |af| ≤ A`; and the two directional conditions, `|v0 + a0·|a0|/(2J)| ≤ V` and `|vf − af·|af|/(2J)| ≤ V`.

[lean/Trajectories/PositionJerkGeneral1D.lean:279-282](../lean/Trajectories/PositionJerkGeneral1D.lean#L279-L282)

```lean
theorem closed_isLeast :
    IsLeast {T | ∃ a, Motion D v0 a0 vf af V A J T a} (tClosed D v0 a0 vf af V A J) := by
  rw [← tStar_eq_tClosed hv ha hj h0 ha0 hf haf hs he]
  exact fastest_isLeast hv ha hj h0 ha0 hf haf hs he
```

AnTT uses two successive primitives, from acceleration to velocity and from velocity to position. Each satisfies affine integral comparison
on every subinterval, including with negative weights. The endpoint constraints include the initial and final accelerations.

The comparison with Lean uses the following argument by hand. Ordinary integrals satisfy the affine bounds by monotonicity. Conversely, use
weights 1 and −1 with constant bounds on each piece of a partition. Summing puts the primitive change between the lower and upper sums.
The acceleration is Lipschitz, so both sums converge to its integral. The resulting velocity is continuous and the same argument applies to
position.

[rattle/fast/specs/LeastTime/Motion.antt:11-28](../rattle/fast/specs/LeastTime/Motion.antt#L11-L28)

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
```

Lean's hypotheses are in `Asks`, which says what the request `q` is: finite states, positive limits in a range, a target within them, and the
condition on its speed and acceleration. A start may be past its limits by up to `10⁻¹²` of them; then the limits that count are those that it
just keeps.

[rattle/fast/specs/Clause.antt:84-92](../rattle/fast/specs/Clause.antt#L84-L92)

```antt
abbrev pub Asks : ℚ → one_check-State → one_check-State → one_check-Limits → Ask → Type 0
Asks d start target limits q =
    Finite start × Finite target × Limit limits.v_max × Limit limits.a_max × Limit limits.j_max
    × (val limits.v_min ≡ Q.𝟘) × (val limits.a_min ≡ Q.𝟘)
    × (size (val target.v) ≼ val limits.v_max) × (size (val target.a) ≼ val limits.a_max)
    × (q.d ≡ d) × (q.u ≡ val start.v) × (q.b ≡ val start.a) × (q.w ≡ val target.v) × (q.f ≡ val target.a)
    × (q.j ≡ val limits.j_max) × Counts (size q.b) (val limits.a_max) q.a
    × ((c : ℚ) × Counts (size q.u) (val limits.v_max) c × Settles q.u q.b q.j (val limits.v_max) c q.v)
    × (settled q.w (Q.neg q.f) q.j ≼ (2 // 1) ⊠ q.j ⊠ q.v) × (q.r ≡ missed start target limits) × (IsFinite limits.tolerance × (Q.𝟘 ≼ val limits.tolerance))
```

The answer is a direction and five words, the row. Driven from the start, its phases keep the limits at every instant and end at the target
within the errors of the table (`Lands`). `NoLater` is the part of `IsLeast` that compares with every motion. It is said of all motions
that end within half of what an answer may miss (`Within`), those to the exact target among them. Between two states at rest it is said of
these alone.

[rattle/fast/specs/Clause.antt:201-202](../rattle/fast/specs/Clause.antt#L201-L202)

```antt
abbrev pub later : ℝ → ℝ
later s = s + real (part 38) * s + real (part 40)
```

[rattle/fast/specs/Clause.antt:206-209](../rattle/fast/specs/Clause.antt#L206-L209)

```antt
abbrev pub NoLater : Window → Ask → ℝ → Type 1
NoLater W q T =
    (x y s : ℝ) → Motion (real q.d + x) (real q.u) (real q.b) (real q.w + y) (real q.f) (real q.v) (real q.a) (real q.j) s
    → Within q s x y → T ≤ later s
```

[rattle/fast/specs/Clause.antt:212-213](../rattle/fast/specs/Clause.antt#L212-L213)

```antt
abbrev pub Unbeaten : Window → Ask → Bool × Words → Type 1
Unbeaten W q (t, row) = (T : ℝ) × (real q.j * T ≡ total t row (real q.b) (real q.f)) × (T ≤ longest) × NoLater W q T
```

[rattle/fast/specs/Clause.antt:233-235](../rattle/fast/specs/Clause.antt#L233-L235)

```antt
abbrev pub Answers : Window → one_check-State → one_check-State → one_check-Limits → Bool → level-Row → Type 1
Answers W start target limits down r =
    (q : Ask) × Asks-for start target limits q × Right W q (down, words r)
```

So the contract does not name Lean's minimum. With `x` and `y` of 0 a motion of the least time is one of those that `NoLater` speaks of, so the answer
takes at most a `2⁻³⁸`th and `2⁻⁴⁰ s` longer. It can take much less, where the least time jumps next to the target. The planner may also
decline a request: the code it gives then says nothing about the motions there are.

[rattle/fast/src/one.rt:226-229](../rattle/fast/src/one.rt#L226-L229)

```rt
pub fn plan_raised<level l>(start: &State, target: &State, limits: &Limits, tries: &mut u32) -> Result<Plan, u32>
    where l >= 1, logic l
    ensures planned { (p : _) → result ≡ Ok p → specs.Planned-after start.now target.now limits.now tries.new p }
    ensures declines { (c : _) → result ≡ Err c → specs.Declines c }
```

`Planned-after` is `Answers` with the duration of the row, or, next to a jump, the same under limits that are raised by a hair, where that saves enough or
nothing was found under the limits as given.

## Without a jerk limit

The acceleration may jump, so a motion is a speed whose changes are bounded by the acceleration limit times the elapsed time. Speed control under a jerk
limit is the same problem one derivative lower.

[lean/Trajectories/PositionState1D.lean:277-280](../lean/Trajectories/PositionState1D.lean#L277-L280)

```lean
theorem fastest_isLeast (hv : 0 < vMax) (ha : 0 < aMax) (hv0 : |v0| ≤ vMax) (hvf : |vf| ≤ vMax) :
    IsLeast {T | ∃ v, Moves D v0 vf vMax aMax T v} (tStar D v0 vf vMax aMax) := by
  simp_rw [moves_iff hv ha, ← tStar_eq hv ha]
  exact Ramp.fastest_isLeast (abs_le.1 hv0) (abs_le.1 hvf)
```

At the target speed a motion of duration `s` counts if it misses the position by at most half of `k.0·s + k.1` plus `2⁻⁵¹·k.1`.
Here `k.0` is the rate and `k.1` is the caller's distance plus the allowance for position rounding, rounded down.
The extra term makes sure half the full sum counts. For each such motion, `Bow-Least` bounds `(1 − 2⁻³⁹)·t` by
`s + k.rate/(2·q.a)`, where `t` is the answer's duration.

[rattle/fast/specs/Parabola.antt:45-48](../rattle/fast/specs/Parabola.antt#L45-L48)

```antt
abbrev pub Counted-by : (up down : ℚ) → ℚ × ℚ → Plain-Ask → ℝ → Type 1
Counted-by up down k q s =
    (x : ℝ) × ChangesIn (C.◌+◌ (real q.d) x) (real q.u) (real q.w) (real down) (real up) (real q.a) s
    × C.◌≤◌ (C.abs x) (C.◌+◌ (C.◌*◌ (real ((1 // 2) * k.0)) s) (real (((1 // 2) + part 51) * k.1)))
```

[rattle/fast/specs/Parabola.antt:81-84](../rattle/fast/specs/Parabola.antt#L81-L84)

```antt
abbrev pub Bow-Least : (up down : Float) → parabola-Near → Plain-Ask → Float → Type 1
Bow-Least up down k q t =
    (s : ℝ) → Counted-by (val up) (val down) (missing k) q s
    → C.◌≤◌ (real ((nat 1 - part 39) * (q.a * val t))) (C.◌+◌ (C.◌*◌ (real q.a) s) (real ((1 // 2) * val k.rate)))
```

[rattle/fast/specs/ParabolaPlan.antt:32-37](../rattle/fast/specs/ParabolaPlan.antt#L32-L37)

```antt
abbrev pub Bow-Told : plain-Joint → plain-Plan → Type 1
Bow-Told x r =
    let m : plain_joint-Turn = record { time = r.ramps.time; w = r.ramps.w } in
    (y : parabola_group-Arch) × Arch-Accepted x y × Is-time m.time
    × Bow-Lands y.up y.down y.k (request y.p) m.time m × Bow-Least y.up y.down y.k (request y.p) m.time
    × Bow-Words (val y.up) (val y.down) (missing y.k) (request y.p) r.down r.ramps × (r.rate ≡ x.limits.a_max)
```
