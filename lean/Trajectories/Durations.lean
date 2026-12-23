/-
Facts about sets of feasible durations, shared by spec/many-axes-modes.md (the common duration of many axes) and
spec/limits-and-durations.md (minimum and discrete durations).

Each axis has a set `F i ⊆ ℝ` of durations at which it has a motion. Nothing here depends on what a motion is.
-/
import Mathlib

namespace Trajectories.Durations

open Set

variable {ι : Type*} {F : ι → Set ℝ} {S : Set ℝ} {T tMin δ : ℝ}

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

/-- **A common duration exists, and there is a least one,** when every axis's set is closed, nonnegative
and has all long durations. -/
theorem exists_isLeast_common [Finite ι] [Nonempty ι] (hc : ∀ i, IsClosed (F i)) (h : ∀ i, EventuallyAll (F i))
    (h0 : ∀ i, F i ⊆ Ici 0) : ∃ T, IsLeast (⋂ i, F i) T := by
  obtain ⟨B, hB⟩ := eventuallyAll_iInter h
  refine ⟨_, (isClosed_iInter hc).isLeast_csInf ⟨B, hB (mem_Ici.mpr le_rfl)⟩ ?_⟩
  have i : ι := Classical.arbitrary ι
  exact ⟨0, fun t ht => h0 i (mem_iInter.mp ht i)⟩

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

end Trajectories.Durations
