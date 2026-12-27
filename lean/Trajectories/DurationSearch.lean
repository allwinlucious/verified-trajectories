/-
The search among finitely many candidate durations, and the gaps between feasible durations
(docs/math.md, chapter 6).

Each axis has a closed set `F i` of feasible durations that holds every long enough duration, and a set `C i` of
candidates that holds every boundary point of `F i`. Nothing here depends on what a motion is: the theorems are
used for symmetric limits (`SyncSearch`) and for limits per direction (`DirectionalSync`) alike.
What differs between those is the candidates and the test of one duration.

- `search_common`, `search_ge`, `search_cycles`: the least common duration, the least one that is at least
  `tMin`, and the least count of whole cycles that last at least `tMin`. Each is the least of finitely many
  candidates that passes a test `P` of one duration and, for the last two, is not shorter than `tMin`.
- `notMem_iff_gap`: the infeasible durations are those below the least feasible one and those strictly inside a
  blocked interval. Both ends of a blocked interval are candidates (`Gap.mem_frontier`). There are
  finitely many blocked intervals, and fewer than candidates (`ncard_gaps_lt`).
- `subset_or_disjoint_of_candidates`: between two candidates next to each other every duration is feasible or
  none is.
-/
import Mathlib.Topology.Instances.Real.Lemmas
import Mathlib.Topology.Order.Compact
import Mathlib.Data.Set.Card
import Mathlib.Tactic.Linarith
import Mathlib.Data.Fintype.Lattice

namespace Trajectories.Durations

open Set

variable {ι : Type*} {F C : ι → Set ℝ} {S : Set ℝ} {P : ℝ → Prop} {T tMin δ : ℝ}

/-- Every long enough duration is in `S`. -/
def EventuallyAll (S : Set ℝ) : Prop := ∃ B, Ici B ⊆ S

/-- `x` is in `S`, but there are durations outside `S` arbitrarily close below it: the least duration of `S`,
or the right end of a blocked interval. -/
def LeftEdge (S : Set ℝ) (x : ℝ) : Prop := x ∈ S ∧ ∀ ε > 0, ∃ t ∈ Ioo (x - ε) x, t ∉ S

theorem LeftEdge.mem_frontier (h : LeftEdge S T) : T ∈ frontier S := by
  rw [frontier_eq_closure_inter_closure]
  refine ⟨subset_closure h.1, Metric.mem_closure_iff.mpr fun ε hε => ?_⟩
  obtain ⟨t, ht, hn⟩ := h.2 ε hε
  refine ⟨t, hn, ?_⟩
  rw [Real.dist_eq, abs_of_pos (sub_pos.mpr ht.2)]
  linarith [ht.1]

/-- **What one axis cannot do, the group cannot:** no common duration is below `a`, and one axis has none from `a`
up to `b`. With `a` below every duration, `b` is a bound of the slowest axis alone. -/
theorem common_step {i : ι} {a b : ℝ} (h : ∀ t ∈ ⋂ i, F i, a ≤ t) (hi : ∀ t ∈ F i, a ≤ t → b ≤ t) :
    ∀ t ∈ ⋂ i, F i, b ≤ t := fun t ht => hi t (mem_iInter.mp ht i) (h t ht)

/-- **A bound rounded up:** if `T` is a bound `b` of the common durations rounded up in the set `B`, such as binary64,
every common duration is above all numbers of `B` before `T`. `T` itself need not be one: the axes may arrive at it
within a tolerance only. -/
theorem before_rounded_up {B : Set ℝ} {b : ℝ} (h : ∀ t ∈ ⋂ i, F i, b ≤ t) (up : IsLeast (B ∩ Ici b) T) :
    ∀ x ∈ B, x < T → ∀ t ∈ ⋂ i, F i, x < t := by
  refine fun x hx lt t ht => ?_
  by_contra! c
  exact lt.not_ge (up.2 ⟨hx, (h t ht).trans c⟩)

/-- **The common duration as a number of `B`:** if every axis has a motion of exactly this duration `T`, it is the least
common duration in `B`. -/
theorem rounded_up_isLeast {B : Set ℝ} {b : ℝ} (h : ∀ t ∈ ⋂ i, F i, b ≤ t) (up : IsLeast (B ∩ Ici b) T)
    (all : ∀ i, T ∈ F i) : IsLeast (B ∩ ⋂ i, F i) T :=
  ⟨⟨up.1.1, mem_iInter.mpr all⟩, fun t ht => up.2 ⟨ht.1, h t ht.2⟩⟩

/-- With finitely many axes, the all-long-durations property survives intersection. -/
theorem eventuallyAll_iInter [Finite ι] (h : ∀ i, EventuallyAll (F i)) : EventuallyAll (⋂ i, F i) := by
  choose B hB using h
  obtain ⟨M, hM⟩ := (Set.finite_range B).bddAbove
  exact ⟨M, fun t ht => mem_iInter.mpr fun i => hB i ((hM ⟨i, rfl⟩).trans ht)⟩

/-- **The least duration that is at least `tMin` exists** when `S` is closed and has all long durations. -/
theorem exists_isLeast_ge (hc : IsClosed S) (h : EventuallyAll S) (tMin : ℝ) :
    ∃ T, IsLeast (S ∩ Ici tMin) T := by
  obtain ⟨B, hB⟩ := h
  have hne : (S ∩ Ici tMin).Nonempty :=
    ⟨max B tMin, hB (le_max_left B tMin), le_max_right B tMin⟩
  exact ⟨_, (hc.inter isClosed_Ici).isLeast_csInf hne ⟨tMin, fun _ h => h.2⟩⟩

theorem isLeast_of_nonempty [Nonempty ι] (hc : ∀ i, IsClosed (F i)) (h0 : ∀ i, F i ⊆ Ici 0)
    (hne : (⋂ i, F i).Nonempty) : IsLeast (⋂ i, F i) (sInf (⋂ i, F i)) :=
  let i := Classical.arbitrary ι
  (isClosed_iInter hc).isLeast_csInf hne ⟨0, fun _ ht => h0 i (mem_iInter.mp ht i)⟩

theorem le_common {x : ℝ} {i : ι} (hi : IsLeast (F i) x) (ht : T ∈ ⋂ i, F i) : x ≤ T :=
  hi.2 (mem_iInter.mp ht i)

/-- **A common duration exists, and there is a least one,** when every axis's set is closed, nonnegative
and has all long durations. -/
theorem exists_isLeast_common [Finite ι] [Nonempty ι] (hc : ∀ i, IsClosed (F i)) (h : ∀ i, EventuallyAll (F i))
    (h0 : ∀ i, F i ⊆ Ici 0) : ∃ T, IsLeast (⋂ i, F i) T := by
  obtain ⟨B, hB⟩ := eventuallyAll_iInter h
  exact ⟨_, isLeast_of_nonempty hc h0 ⟨B, hB (mem_Ici.mpr le_rfl)⟩⟩

/-- **Where the common duration is:** the least common duration that is at least `tMin` is `tMin` itself, or
for some axis there are infeasible durations arbitrarily close below it. -/
theorem eq_tMin_or_leftEdge [Finite ι] (h : IsLeast ((⋂ i, F i) ∩ Ici tMin) T) :
    T = tMin ∨ ∃ i, LeftEdge (F i) T := by
  rcases (show tMin ≤ T from h.1.2).eq_or_lt with he | hlt
  · exact Or.inl he.symm
  right
  by_contra hn
  have key : ∀ i, ∃ ε > 0, Ioo (T - ε) T ⊆ F i := by
    intro i
    by_contra hi
    refine hn ⟨i, mem_iInter.mp h.1.1 i, fun ε hε => ?_⟩
    by_contra ht
    refine hi ⟨ε, hε, fun t htm => ?_⟩
    by_contra hF
    exact ht ⟨t, htm, hF⟩
  choose ε hε hsub using key
  have : ∃ d > 0, d ≤ T - tMin ∧ ∀ i, d ≤ ε i := by
    rcases isEmpty_or_nonempty ι with he | hne
    · exact ⟨T - tMin, sub_pos.mpr hlt, le_rfl, fun i => (he.false i).elim⟩
    obtain ⟨i, hi⟩ := Finite.exists_min ε
    exact ⟨min (ε i) (T - tMin), lt_min (hε i) (sub_pos.mpr hlt), min_le_right _ _,
      fun k => (min_le_left _ _).trans (hi k)⟩
  obtain ⟨d, hd, hdT, hdi⟩ := this
  have hm : T - d / 2 ∈ (⋂ i, F i) ∩ Ici tMin := by
    refine ⟨mem_iInter.mpr fun i => hsub i ⟨?_, by linarith⟩, ?_⟩
    · linarith [hdi i]
    · rw [mem_Ici]; linarith
  linarith [h.2 hm]

/-- With no minimum duration, the least common duration has an axis with infeasible durations just below. -/
theorem exists_leftEdge_of_isLeast_common [Finite ι] [Nonempty ι] (h0 : ∀ i, F i ⊆ Ici 0)
    (h : IsLeast (⋂ i, F i) T) : ∃ i, LeftEdge (F i) T := by
  have i : ι := Classical.arbitrary ι
  have hT : 0 ≤ T := h0 i (mem_iInter.mp h.1 i)
  have h' : IsLeast ((⋂ i, F i) ∩ Ici (-1)) T :=
    ⟨⟨h.1, show (-1 : ℝ) ≤ T by linarith⟩, fun t ht => h.2 ht.1⟩
  exact (eq_tMin_or_leftEdge h').resolve_left (by intro e; linarith)

/-- Between an infeasible duration and a later feasible one there is a left edge of a closed set. -/
theorem exists_leftEdge_between (hc : IsClosed S) {a b : ℝ} (ha : a ∉ S) (hb : b ∈ S) (hab : a ≤ b) :
    ∃ x ∈ Ioc a b, LeftEdge S x := by
  have hl : IsLeast (S ∩ Ici a) (sInf (S ∩ Ici a)) :=
    (hc.inter isClosed_Ici).isLeast_csInf ⟨b, hb, hab⟩ ⟨a, fun _ h => h.2⟩
  set x := sInf (S ∩ Ici a)
  have hax : a < x := (show a ≤ x from hl.1.2).lt_of_ne fun e => ha (e ▸ hl.1.1)
  refine ⟨x, ⟨hax, hl.2 ⟨hb, hab⟩⟩, hl.1.1, fun ε hε => ?_⟩
  have hm : max a (x - ε) < x := max_lt hax (by linarith)
  obtain ⟨t, ht1, ht2⟩ := exists_between hm
  refine ⟨t, ⟨(le_max_right _ _).trans_lt ht1, ht2⟩, fun hS => ?_⟩
  exact absurd (hl.2 ⟨hS, (le_max_left _ _).trans ht1.le⟩) (not_le.mpr ht2)

/-- **A least cycle count exists** when all long enough durations are feasible (no closedness needed). -/
theorem exists_isLeast_cycles (h : EventuallyAll S) (hδ : 0 < δ) (tMin : ℝ) :
    ∃ k : ℕ, IsLeast {k : ℕ | (k : ℝ) * δ ∈ S ∧ tMin ≤ (k : ℝ) * δ} k := by
  obtain ⟨B, hB⟩ := h
  obtain ⟨n, hn⟩ := exists_nat_ge (max B tMin / δ)
  rw [div_le_iff₀ hδ] at hn
  have hne : {k : ℕ | (k : ℝ) * δ ∈ S ∧ tMin ≤ (k : ℝ) * δ}.Nonempty :=
    ⟨n, hB ((le_max_left _ _).trans hn), (le_max_right _ _).trans hn⟩
  exact ⟨_, Nat.sInf_mem hne, fun _ h => Nat.sInf_le h⟩

/-- **The finite search for the cycle count:** `k = ⌈x / δ⌉` where `x` is `tMin` or a left edge of one axis's set
(its least duration or the right end of a blocked interval). -/
theorem cycles_eq_ceil (hc : ∀ i, IsClosed (F i)) (h0 : 0 ≤ tMin) (hδ : 0 < δ) {k : ℕ}
    (hk : IsLeast {k : ℕ | (k : ℝ) * δ ∈ ⋂ i, F i ∧ tMin ≤ (k : ℝ) * δ} k) :
    ∃ x, (x = tMin ∨ ∃ i, LeftEdge (F i) x) ∧ k = ⌈x / δ⌉₊ := by
  cases k with
  | zero =>
    have : tMin = 0 := le_antisymm (by simpa using hk.1.2) h0
    exact ⟨tMin, Or.inl rfl, by simp [this]⟩
  | succ m =>
    have ceil {x : ℝ} (hlo : (m : ℝ) * δ < x) (hhi : x ≤ ((m + 1 : ℕ) : ℝ) * δ) :
        m + 1 = ⌈x / δ⌉₊ := by
      symm
      rw [Nat.ceil_eq_iff (Nat.succ_ne_zero m)]
      simp only [Nat.succ_eq_add_one, Nat.add_sub_cancel]
      exact ⟨(lt_div_iff₀ hδ).mpr hlo, (div_le_iff₀ hδ).mpr hhi⟩
    have hmk : (m : ℝ) * δ ≤ ((m + 1 : ℕ) : ℝ) * δ :=
      mul_le_mul_of_nonneg_right (by exact_mod_cast Nat.le_succ m) hδ.le
    by_cases hm : (m : ℝ) * δ < tMin
    · exact ⟨tMin, Or.inl rfl, ceil hm hk.1.2⟩
    have hm' : (m : ℝ) * δ ∉ ⋂ i, F i := fun h => by
      have := hk.2 ⟨h, not_lt.mp hm⟩
      omega
    obtain ⟨i, hi⟩ := not_forall.mp (mt mem_iInter.mpr hm')
    obtain ⟨x, hx, he⟩ := exists_leftEdge_between (hc i) hi (mem_iInter.mp hk.1.1 i) hmk
    exact ⟨x, Or.inr ⟨i, he⟩, ceil hx.1 hx.2⟩

/-- With `δ ≥ 1e-6` and `k δ ≤ 7e3 s`, the count stays far below `2 ^ 53`. -/
theorem cycles_lt_two_pow {k : ℕ} (hδ : 1 / 1000000 ≤ δ) (h : (k : ℝ) * δ ≤ 7000) : k < 2 ^ 53 := by
  have h1 : (k : ℝ) * (1 / 1000000) ≤ 7000 :=
    (mul_le_mul_of_nonneg_left hδ (Nat.cast_nonneg k)).trans h
  have h2 : (k : ℝ) < 2 ^ 53 := by
    have : (7000000000 : ℝ) < 2 ^ 53 := by norm_num
    linarith
  exact_mod_cast h2

/-- A boundary point of a finite intersection of closed sets is a boundary point of one of them. -/
theorem frontier_iInter_subset [Finite ι] (hc : ∀ i, IsClosed (F i)) :
    frontier (⋂ i, F i) ⊆ ⋃ i, frontier (F i) := by
  intro x hx
  rw [(isClosed_iInter hc).frontier_eq, interior_iInter_of_finite] at hx
  obtain ⟨i, hi⟩ := not_forall.mp (mt mem_iInter.mpr hx.2)
  refine mem_iUnion.mpr ⟨i, ?_⟩
  rw [(hc i).frontier_eq]
  exact ⟨mem_iInter.mp hx.1 i, hi⟩

/-! ### The search

`P` is the test of one duration: it holds exactly at the common durations (`hP`). -/

/-- **A common duration always exists, and the infimum of the common durations is the least one.** -/
theorem isLeast_sInf_common [Finite ι] [Nonempty ι] (hc : ∀ i, IsClosed (F i))
    (ha : ∀ i, EventuallyAll (F i)) (h0 : ∀ i, F i ⊆ Ici 0) : IsLeast (⋂ i, F i) (sInf (⋂ i, F i)) := by
  obtain ⟨T, hT⟩ := exists_isLeast_common hc ha h0
  rw [hT.csInf_eq]
  exact hT

/-- **Where the least common duration is:** it is a candidate of an axis that has infeasible durations just
below it. -/
theorem sInf_common_mem [Finite ι] [Nonempty ι] (hc : ∀ i, IsClosed (F i))
    (ha : ∀ i, EventuallyAll (F i)) (h0 : ∀ i, F i ⊆ Ici 0) (hC : ∀ i, frontier (F i) ⊆ C i) :
    ∃ i, LeftEdge (F i) (sInf (⋂ i, F i)) ∧ sInf (⋂ i, F i) ∈ C i := by
  obtain ⟨i, hi⟩ := exists_leftEdge_of_isLeast_common h0 (isLeast_sInf_common hc ha h0)
  exact ⟨i, hi, hC i hi.mem_frontier⟩

/-- **The search for the least common duration:** it is the least candidate that is at least every axis's own
least duration `t i` and passes the test. -/
theorem search_common [Finite ι] [Nonempty ι] (hc : ∀ i, IsClosed (F i))
    (ha : ∀ i, EventuallyAll (F i)) (h0 : ∀ i, F i ⊆ Ici 0) (hC : ∀ i, frontier (F i) ⊆ C i)
    (hP : ∀ T, P T ↔ T ∈ ⋂ i, F i) {t : ι → ℝ} (ht : ∀ i, IsLeast (F i) (t i)) :
    IsLeast {T | T ∈ ⋃ i, C i ∧ (∀ i, t i ≤ T) ∧ P T} (sInf (⋂ i, F i)) := by
  have least := isLeast_sInf_common hc ha h0
  obtain ⟨i, -, hi⟩ := sInf_common_mem hc ha h0 hC
  exact ⟨⟨mem_iUnion.mpr ⟨i, hi⟩, fun k => (ht k).2 (mem_iInter.mp least.1 k), (hP _).mpr least.1⟩,
    fun T hT => least.2 ((hP T).mp hT.2.2)⟩

/-- **The search with a minimum duration:** the least common duration that is at least `tMin` exists, it is `tMin`
or a candidate of one axis, and it is the least of `tMin` and the candidates that is at least `tMin` and passes
the test. -/
theorem search_ge [Finite ι] (hc : ∀ i, IsClosed (F i)) (ha : ∀ i, EventuallyAll (F i))
    (hC : ∀ i, frontier (F i) ⊆ C i) (hP : ∀ T, P T ↔ T ∈ ⋂ i, F i) (tMin : ℝ) :
    ∃ T, IsLeast ((⋂ i, F i) ∩ Ici tMin) T ∧ (T = tMin ∨ ∃ i, T ∈ C i) ∧
      IsLeast {T | T ∈ insert tMin (⋃ i, C i) ∧ tMin ≤ T ∧ P T} T := by
  obtain ⟨T, hT⟩ := exists_isLeast_ge (isClosed_iInter hc) (eventuallyAll_iInter ha) tMin
  have cand : T = tMin ∨ ∃ i, T ∈ C i :=
    (eq_tMin_or_leftEdge hT).imp_right fun ⟨i, hi⟩ => ⟨i, hC i hi.mem_frontier⟩
  exact ⟨T, hT, cand,
    ⟨cand.imp_right fun ⟨i, hi⟩ => mem_iUnion.mpr ⟨i, hi⟩, hT.1.2, (hP T).mpr hT.1.1⟩,
    fun t ht => hT.2 ⟨(hP t).mp ht.2.2, ht.2.1⟩⟩

/-- **The search for a duration in whole cycles:** the least cycle count `k` with `k δ` at least `tMin` that
passes the test exists, it is `⌈x / δ⌉` for `x` equal to `tMin` or a candidate, and it is the least of those
finitely many counts that qualifies. -/
theorem search_cycles [Finite ι] (hc : ∀ i, IsClosed (F i)) (ha : ∀ i, EventuallyAll (F i))
    (hC : ∀ i, frontier (F i) ⊆ C i) (hP : ∀ T, P T ↔ T ∈ ⋂ i, F i) (h0 : 0 ≤ tMin) (hδ : 0 < δ) :
    ∃ k : ℕ, IsLeast {k : ℕ | P ((k : ℝ) * δ) ∧ tMin ≤ (k : ℝ) * δ} k ∧
      (∃ x ∈ insert tMin (⋃ i, C i), k = ⌈x / δ⌉₊) ∧
      IsLeast {k : ℕ | (∃ x ∈ insert tMin (⋃ i, C i), k = ⌈x / δ⌉₊) ∧ P ((k : ℝ) * δ) ∧
        tMin ≤ (k : ℝ) * δ} k := by
  obtain ⟨k, hk⟩ := exists_isLeast_cycles (eventuallyAll_iInter ha) hδ tMin
  obtain ⟨x, hx, e⟩ := cycles_eq_ceil hc h0 hδ hk
  have cand : ∃ x ∈ insert tMin (⋃ i, C i), k = ⌈x / δ⌉₊ :=
    ⟨x, hx.imp_right fun ⟨i, hi⟩ => mem_iUnion.mpr ⟨i, hC i hi.mem_frontier⟩, e⟩
  have pass : P ((k : ℝ) * δ) := (hP _).mpr hk.1.1
  exact ⟨k, ⟨⟨pass, hk.1.2⟩, fun m hm => hk.2 ⟨(hP _).mp hm.1, hm.2⟩⟩, cand, ⟨cand, pass, hk.1.2⟩,
    fun m hm => hk.2 ⟨(hP _).mp hm.2.1, hm.2.2⟩⟩

/-! ### The gaps between feasible durations -/

/-- A blocked interval of `S`: both ends are in `S` and no duration between them is. -/
def Gap (S : Set ℝ) (a b : ℝ) : Prop := a < b ∧ a ∈ S ∧ b ∈ S ∧ ∀ t ∈ Ioo a b, t ∉ S

/-- The right end of a blocked interval has infeasible durations just below it. -/
theorem Gap.leftEdge {a b : ℝ} (h : Gap S a b) : LeftEdge S b := by
  obtain ⟨hab, -, hb, hn⟩ := h
  refine ⟨hb, fun ε hε => ⟨b - min ε (b - a) / 2, ⟨?_, ?_⟩, hn _ ⟨?_, ?_⟩⟩⟩ <;>
    have := min_le_left ε (b - a) <;> have := min_le_right ε (b - a) <;>
    have := lt_min hε (sub_pos.mpr hab) <;> linarith

/-- Both ends of a blocked interval are boundary points. -/
theorem Gap.mem_frontier {a b : ℝ} (h : Gap S a b) : a ∈ frontier S ∧ b ∈ frontier S := by
  refine ⟨?_, h.leftEdge.mem_frontier⟩
  obtain ⟨hab, ha, -, hn⟩ := h
  rw [frontier_eq_closure_inter_closure]
  refine ⟨subset_closure ha, Metric.mem_closure_iff.mpr fun ε hε => ?_⟩
  have := min_le_left ε (b - a)
  have := min_le_right ε (b - a)
  have := lt_min hε (sub_pos.mpr hab)
  refine ⟨a + min ε (b - a) / 2, hn _ ⟨by linarith, by linarith⟩, ?_⟩
  rw [Real.dist_eq, abs_of_neg (by linarith)]
  linarith

/-- A blocked interval is determined by its right end. -/
theorem Gap.left_unique {a a' b : ℝ} (h : Gap S a b) (h' : Gap S a' b) : a = a' := by
  by_contra ne
  rcases lt_or_gt_of_ne ne with lt | lt
  · exact h.2.2.2 a' ⟨lt, h'.1⟩ h'.2.1
  · exact h'.2.2.2 a ⟨lt, h.1⟩ h.2.1

/-- **The infeasible durations, exactly:** a duration is infeasible when it is below the least feasible one or
strictly inside a blocked interval, and in no other case. -/
theorem notMem_iff_gap {T₀ : ℝ} (hc : IsClosed S) (ha : EventuallyAll S) (h0 : IsLeast S T₀) :
    T ∉ S ↔ T < T₀ ∨ ∃ a b, Gap S a b ∧ T ∈ Ioo a b := by
  constructor
  swap
  · rintro (lt | ⟨a, b, g, m⟩)
    · exact fun h => not_le.mpr lt (h0.2 h)
    · exact g.2.2.2 T m
  intro hT
  rcases lt_or_ge T T₀ with lt | ge
  · exact Or.inl lt
  right
  obtain ⟨B, hB⟩ := ha
  have down : IsGreatest (S ∩ Iic T) (sSup (S ∩ Iic T)) :=
    (hc.inter isClosed_Iic).isGreatest_csSup ⟨T₀, h0.1, ge⟩ ⟨T, fun _ h => h.2⟩
  have up : IsLeast (S ∩ Ici T) (sInf (S ∩ Ici T)) :=
    (hc.inter isClosed_Ici).isLeast_csInf ⟨max B T, hB (le_max_left B T), le_max_right B T⟩
      ⟨T, fun _ h => h.2⟩
  set a := sSup (S ∩ Iic T)
  set b := sInf (S ∩ Ici T)
  have aT : a < T := (show a ≤ T from down.1.2).lt_of_ne fun e => hT (e ▸ down.1.1)
  have Tb : T < b := (show T ≤ b from up.1.2).lt_of_ne fun e => hT (e ▸ up.1.1)
  refine ⟨a, b, ⟨aT.trans Tb, down.1.1, up.1.1, fun t ht hS => ?_⟩, aT, Tb⟩
  rcases le_total t T with le | le
  · exact not_le.mpr ht.1 (down.2 ⟨hS, le⟩)
  · exact not_le.mpr ht.2 (up.2 ⟨hS, le⟩)

/-- **Between candidates the answer does not change:** an interval, or any connected set of durations, that
holds no candidate is all feasible or all infeasible. One test of one of its durations decides it. -/
theorem subset_or_disjoint_of_candidates {K I : Set ℝ} (hc : IsClosed S) (hK : frontier S ⊆ K)
    (hI : IsPreconnected I) (h : Disjoint I K) : I ⊆ S ∨ Disjoint I S := by
  have cover : I ⊆ interior S ∪ Sᶜ := fun x hx => by
    by_cases hS : x ∈ S
    · refine Or.inl (by_contra fun hi => h.le_bot ⟨hx, hK ?_⟩)
      rw [hc.frontier_eq]
      exact ⟨hS, hi⟩
    · exact Or.inr hS
  refine (hI.subset_or_subset isOpen_interior hc.isOpen_compl
    (disjoint_compl_right.mono_left interior_subset) cover).imp (fun h => h.trans interior_subset)
    fun h => ?_
  exact disjoint_left.mpr fun x hx hS => h hx hS

/-- **Above every candidate all durations are feasible.** -/
theorem mem_of_candidates_lt {K : Set ℝ} (hc : IsClosed S) (ha : EventuallyAll S) (hK : frontier S ⊆ K)
    (hT : ∀ c ∈ K, c < T) : T ∈ S := by
  obtain ⟨B, hB⟩ := ha
  have hd : Disjoint (Ici T) K := disjoint_left.mpr fun x hx hk => not_le.mpr (hT x hk) hx
  rcases subset_or_disjoint_of_candidates hc hK isPreconnected_Ici hd with s | s
  · exact s (mem_Ici.mpr le_rfl)
  · exact (disjoint_left.mp s (mem_Ici.mpr (le_max_right B T)) (hB (le_max_left B T))).elim

/-- **Finitely many blocked intervals:** each has a candidate at its right end, a different one for each, and
none of them is the least feasible duration. So there are fewer blocked intervals than candidates. That there
are finitely many is stated too, because `ncard` is `0` for an infinite set. -/
theorem ncard_gaps_lt {K : Set ℝ} {T₀ : ℝ} (hK : frontier S ⊆ K) (hf : K.Finite) (h0 : IsLeast S T₀) :
    {p : ℝ × ℝ | Gap S p.1 p.2}.Finite ∧ {p : ℝ × ℝ | Gap S p.1 p.2}.ncard < K.ncard := by
  have first : T₀ ∈ K := by
    refine hK ?_
    rw [frontier_eq_closure_inter_closure]
    refine ⟨subset_closure h0.1, Metric.mem_closure_iff.mpr fun ε hε => ⟨T₀ - ε / 2, fun h => ?_, ?_⟩⟩
    · linarith [h0.2 h]
    · rw [Real.dist_eq, abs_of_pos (by linarith)]
      linarith
  have maps : MapsTo Prod.snd {p : ℝ × ℝ | Gap S p.1 p.2} (K \ {T₀}) := fun p hp => by
    refine ⟨hK hp.mem_frontier.2, fun e => ?_⟩
    have e' : p.2 = T₀ := e
    exact not_le.mpr hp.1 (e' ▸ h0.2 hp.2.1)
  have inj : InjOn Prod.snd {p : ℝ × ℝ | Gap S p.1 p.2} := fun p hp q hq e => by
    have e' : p.2 = q.2 := e
    exact Prod.ext (Gap.left_unique (b := q.2) (e' ▸ hp) hq) e'
  have fin : (K \ {T₀}).Finite := hf.subset sdiff_subset
  refine ⟨Finite.of_injOn maps inj fin, ?_⟩
  have := ncard_le_ncard_of_injOn Prod.snd maps inj fin
  have := ncard_sdiff_singleton_add_one first hf
  omega

end Trajectories.Durations
