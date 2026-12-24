/-
The search among finitely many candidate durations, and the gaps between feasible durations
(spec/many-axes-modes.md, *Where the common duration is*; spec/limits-and-durations.md, sections 1, 3 and 4).

Each axis has a closed set `F i` of feasible durations that holds every long enough duration, and a set `C i` of
candidates that holds every boundary point of `F i`. Nothing here depends on what a motion is: the theorems are
used for symmetric limits (`MinDuration`, `SyncSearch`) and for limits per direction (`DirectionalSync`) alike.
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
import Trajectories.Durations

namespace Trajectories.Durations

open Set

variable {ι : Type*} {F C : ι → Set ℝ} {S : Set ℝ} {P : ℝ → Prop} {T tMin δ : ℝ}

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
