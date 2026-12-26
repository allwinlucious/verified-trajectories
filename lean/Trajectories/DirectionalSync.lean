/-
spec/limits-and-durations.md, sections 1, 3 and 4, with a jerk limit: several joints, each with its own limits
per direction.

What a program can use directly is a finite set of candidate durations (`candidates`, `candidates_finite`: the
rows of the table of every joint and of its mirror) and a test of one duration with comparisons and square roots
only (`Passes`, exact by `passes_iff`).

- `tSync_isLeast`: for at least one joint, a common duration always exists and the least one is attained.
- `tSync_isLeast_search`: it is the least candidate that is at least every joint's own least duration and
  passes the test. `tSync_mem_roots`: it is a row of a joint that has infeasible durations just below it.
- `common_motion`, `common_phased`: at any duration that passes, the motion of every joint is written down, with
  at most twelve switch times.
- `search_isLeast`: with a minimum duration, the answer is the least of `tMin` and the candidates that is at
  least `tMin` and passes. `discrete_search`: in whole cycles of `δ`, the count `k` is the least of the
  counts `⌈x / δ⌉`, for `x` equal to `tMin` or a candidate, with `k δ` at least `tMin` and `k δ` passing.
- `notMem_iff`, `axis_notMem_iff`: the durations without a motion are those below the least one and those
  strictly inside a blocked interval, whose two ends are candidates that pass. `passes_or_not_between`: between
  two candidates next to each other every duration passes or none does. `passes_of_candidates_lt`: every
  duration above all candidates passes. `gaps_lt`: there are finitely many blocked intervals, and
  fewer than candidates.
- `common_perm`, `tSync_perm`: the order of the joints does not matter.
- `motion_symmetric_iff`, `common_symmetric`, `tSync_symmetric`, `valid_symmetric`: limits that are the same in
  both directions are the special case `Limits.symmetric`, so every theorem here holds for them.
-/
import Trajectories.DirectionalClosed
import Trajectories.ManyAxes
import Trajectories.DurationSearch

namespace Trajectories.DirectionalSync

open Set
open Trajectories.Durations
open Recovery (Limits Motion Within durations)

/-- The validity conditions of one joint: its state is within the limits and passes the directional condition,
and its target passes its own. -/
structure Valid (L : Limits) (v0 a0 vf af : ℝ) : Prop where
  start : Within L v0 a0
  af_mem : af ∈ Icc L.aMin L.aMax
  vf_mem : vf ∈ Icc L.vMin L.vMax
  target : vf - af * |af| / (2 * L.j) ∈ Icc L.vMin L.vMax

variable {ι : Type*} {L : ι → Limits} {D v0 a0 vf af : ι → ℝ} {T tMin δ : ℝ}

/-- The durations at which every joint has a motion. -/
def Common (L : ι → Limits) (D v0 a0 vf af : ι → ℝ) : Set ℝ :=
  ⋂ i, durations (L i) (D i) (v0 i) (a0 i) (vf i) (af i)

/-- The least common duration: the infimum, which `tSync_isLeast` shows is attained. -/
noncomputable def tSync (L : ι → Limits) (D v0 a0 vf af : ι → ℝ) : ℝ := sInf (Common L D v0 a0 vf af)

/-- The candidate durations of all the joints: the rows of the table, for each joint and for its mirror. -/
def candidates (L : ι → Limits) (D v0 a0 vf af : ι → ℝ) : Set ℝ :=
  ⋃ i, Directional.roots (L i) (D i) (v0 i) (a0 i) (vf i) (af i)

/-- The explicit test that every joint has a motion of duration `T`. -/
def Passes (L : ι → Limits) (D v0 a0 vf af : ι → ℝ) (T : ℝ) : Prop :=
  ∀ i, Directional.Feasible (L i) (D i) (v0 i) (a0 i) (vf i) (af i) T

/-- **Finitely many candidates.** -/
theorem candidates_finite [Finite ι] (L : ι → Limits) (D v0 a0 vf af : ι → ℝ) :
    (candidates L D v0 a0 vf af).Finite :=
  finite_iUnion fun i => Directional.roots_finite (L i) (D i) (v0 i) (a0 i) (vf i) (af i)

/-! ### One joint -/

section One

variable {M : Limits} {d s0 c0 sf cf : ℝ} (h : Valid M s0 c0 sf cf)
include h

theorem Valid.eventuallyAll : EventuallyAll (durations M d s0 c0 sf cf) :=
  Recovery.eventually_motion h.start h.af_mem h.vf_mem h.target d

theorem Valid.frontier_subset : frontier (durations M d s0 c0 sf cf) ⊆ Directional.roots M d s0 c0 sf cf :=
  Directional.frontier_subset_roots h.start h.af_mem h.vf_mem h.target

theorem Valid.isLeast : IsLeast (durations M d s0 c0 sf cf) (Recovery.tStar M d s0 c0 sf cf) :=
  Recovery.fastest_isLeast h.start h.af_mem h.vf_mem h.target d

/-- **The durations at which one joint has no motion, exactly:** those below its least duration, and those
strictly inside a blocked interval. Both ends of a blocked interval are rows of the table. -/
theorem axis_notMem_iff :
    T ∉ durations M d s0 c0 sf cf ↔ T < Recovery.tStar M d s0 c0 sf cf ∨
      ∃ a ∈ Directional.roots M d s0 c0 sf cf, ∃ b ∈ Directional.roots M d s0 c0 sf cf,
        Gap (durations M d s0 c0 sf cf) a b ∧ T ∈ Ioo a b := by
  rw [notMem_iff_gap (Recovery.durations_closed M d s0 c0 sf cf) h.eventuallyAll h.isLeast]
  refine or_congr_right ⟨fun ⟨a, b, g, m⟩ => ?_, fun ⟨a, _, b, _, g, m⟩ => ⟨a, b, g, m⟩⟩
  exact ⟨a, h.frontier_subset g.mem_frontier.1, b, h.frontier_subset g.mem_frontier.2, g, m⟩

/-- One joint has finitely many blocked intervals, and fewer than the durations that its rows give. -/
theorem axis_gaps_lt :
    {p : ℝ × ℝ | Gap (durations M d s0 c0 sf cf) p.1 p.2}.Finite ∧
      {p : ℝ × ℝ | Gap (durations M d s0 c0 sf cf) p.1 p.2}.ncard <
        (Directional.roots M d s0 c0 sf cf).ncard :=
  ncard_gaps_lt h.frontier_subset (Directional.roots_finite M d s0 c0 sf cf) h.isLeast

end One

/-! ### Several joints -/

/-- The durations of each joint form a closed set. -/
theorem closed (L : ι → Limits) (D v0 a0 vf af : ι → ℝ) (i : ι) :
    IsClosed (durations (L i) (D i) (v0 i) (a0 i) (vf i) (af i)) :=
  Recovery.durations_closed (L i) (D i) (v0 i) (a0 i) (vf i) (af i)

/-- No duration of a motion is negative. -/
theorem nonneg (L : ι → Limits) (D v0 a0 vf af : ι → ℝ) (i : ι) :
    durations (L i) (D i) (v0 i) (a0 i) (vf i) (af i) ⊆ Ici 0 :=
  fun _ ⟨_, m⟩ => m.time_nonneg

section
variable (h : ∀ i, Valid (L i) (v0 i) (a0 i) (vf i) (af i))
include h

/-- **The test is exact:** it holds at the common durations and nowhere else. -/
theorem passes_iff : Passes L D v0 a0 vf af T ↔ T ∈ Common L D v0 a0 vf af := by
  unfold Passes Common
  rw [mem_iInter]
  exact forall_congr' fun i =>
    (Directional.feasible_iff (h i).start (h i).af_mem (h i).vf_mem (h i).target).symm

/-- **The motions, written down,** at any duration that passes the test. -/
theorem common_motion (hT : Passes L D v0 a0 vf af T) (i : ι) :
    Motion (L i) (D i) (v0 i) (a0 i) (vf i) (af i) T
      (Directional.accel (L i) (D i) (v0 i) (a0 i) (vf i) (af i) T) :=
  Directional.accel_motion (h i).start (h i).af_mem (h i).vf_mem (h i).target (hT i)

/-- **Their phases:** each joint has at most twelve switch times, with constant jerk within its limit between
them. -/
theorem common_phased (hT : Passes L D v0 a0 vf af T) (i : ι) :
    (Directional.betweenBreaks (v0 i / (L i).j) (a0 i / (L i).j) (vf i / (L i).j) (af i / (L i).j)
        ((L i).vMin / (L i).j) ((L i).vMax / (L i).j) ((L i).aMax / (L i).j) (-(L i).aMin / (L i).j)
        T).card ≤ 12 ∧
      PositionJerkGeneral1D.Phased
        (Directional.betweenBreaks (v0 i / (L i).j) (a0 i / (L i).j) (vf i / (L i).j) (af i / (L i).j)
          ((L i).vMin / (L i).j) ((L i).vMax / (L i).j) ((L i).aMax / (L i).j) (-(L i).aMin / (L i).j) T)
        (L i).j T (Directional.accel (L i) (D i) (v0 i) (a0 i) (vf i) (af i) T) :=
  ⟨Directional.betweenBreaks_card _ _ _ _ _ _ _ _ _,
    Directional.accel_phased (h i).start (h i).af_mem (h i).vf_mem (h i).target (hT i)⟩

/-- Every boundary point of the common durations is a candidate. -/
theorem frontier_common_subset [Finite ι] :
    frontier (Common L D v0 a0 vf af) ⊆ candidates L D v0 a0 vf af :=
  (frontier_iInter_subset fun i => closed L D v0 a0 vf af i).trans
    (iUnion_mono fun i => (h i).frontier_subset)

omit h in
theorem common_closed : IsClosed (Common L D v0 a0 vf af) := isClosed_iInter (closed L D v0 a0 vf af)

theorem common_eventuallyAll [Finite ι] : EventuallyAll (Common L D v0 a0 vf af) :=
  eventuallyAll_iInter fun i => (h i).eventuallyAll

/-- **A common duration always exists, and the least one is `tSync`.** -/
theorem tSync_isLeast [Finite ι] [Nonempty ι] :
    IsLeast (Common L D v0 a0 vf af) (tSync L D v0 a0 vf af) :=
  isLeast_sInf_common (closed L D v0 a0 vf af) (fun i => (h i).eventuallyAll) (nonneg L D v0 a0 vf af)

/-- The least common duration is at least every joint's own least duration. -/
theorem tStar_le_tSync [Finite ι] [Nonempty ι] (i : ι) :
    Recovery.tStar (L i) (D i) (v0 i) (a0 i) (vf i) (af i) ≤ tSync L D v0 a0 vf af :=
  (h i).isLeast.2 (mem_iInter.mp (tSync_isLeast h).1 i)

/-- **The least common duration is a row of the table of one joint,** and that joint has infeasible durations
just below it. -/
theorem tSync_mem_roots [Finite ι] [Nonempty ι] :
    ∃ i, LeftEdge (durations (L i) (D i) (v0 i) (a0 i) (vf i) (af i)) (tSync L D v0 a0 vf af) ∧
      tSync L D v0 a0 vf af ∈ Directional.roots (L i) (D i) (v0 i) (a0 i) (vf i) (af i) :=
  sInf_common_mem (closed L D v0 a0 vf af) (fun i => (h i).eventuallyAll) (nonneg L D v0 a0 vf af)
    fun i => (h i).frontier_subset

/-- **The search for the least common duration:** `tSync` is the least of the finitely many candidates that is
at least every joint's own least duration and passes the test. -/
theorem tSync_isLeast_search [Finite ι] [Nonempty ι] :
    IsLeast {T | T ∈ candidates L D v0 a0 vf af ∧
        (∀ i, Recovery.tStar (L i) (D i) (v0 i) (a0 i) (vf i) (af i) ≤ T) ∧
        Passes L D v0 a0 vf af T} (tSync L D v0 a0 vf af) :=
  search_common (closed L D v0 a0 vf af) (fun i => (h i).eventuallyAll) (nonneg L D v0 a0 vf af)
    (fun i => (h i).frontier_subset) (fun _ => passes_iff h) fun i => (h i).isLeast

/-- When the slowest joint's own least duration passes the test, it is the common duration. -/
theorem tSync_eq_of_passes [Finite ι] [Nonempty ι] {i : ι}
    (hi : Passes L D v0 a0 vf af (Recovery.tStar (L i) (D i) (v0 i) (a0 i) (vf i) (af i))) :
    tSync L D v0 a0 vf af = Recovery.tStar (L i) (D i) (v0 i) (a0 i) (vf i) (af i) :=
  le_antisymm ((tSync_isLeast h).2 ((passes_iff h).mp hi)) (tStar_le_tSync h i)

/-! ### A minimum duration, and durations in whole cycles -/

/-- **The search with a minimum duration:** the least common duration that is at least `tMin` exists, and it is
the least of `tMin` and the finitely many candidates that is at least `tMin` and passes the test. -/
theorem search_isLeast [Finite ι] (tMin : ℝ) :
    ∃ T, IsLeast (Common L D v0 a0 vf af ∩ Ici tMin) T ∧
      IsLeast {T | T ∈ insert tMin (candidates L D v0 a0 vf af) ∧ tMin ≤ T ∧
        Passes L D v0 a0 vf af T} T :=
  let ⟨T, least, _, search⟩ := search_ge (closed L D v0 a0 vf af) (fun i => (h i).eventuallyAll)
    (fun i => (h i).frontier_subset) (fun _ => passes_iff h) tMin
  ⟨T, least, search⟩

/-- A minimum duration that passes the test is the answer. -/
theorem minDuration_of_passes (hp : Passes L D v0 a0 vf af tMin) :
    IsLeast (Common L D v0 a0 vf af ∩ Ici tMin) tMin :=
  ⟨⟨(passes_iff h).mp hp, mem_Ici.mpr le_rfl⟩, fun _ ht => ht.2⟩

/-- **The search for a duration in whole cycles:** the least cycle count `k` with `k δ` at least `tMin` that
passes the test exists. It is `⌈x / δ⌉` for `x` equal to `tMin` or one of the finitely many candidates, and it
is the least of those counts that qualifies. -/
theorem discrete_search [Finite ι] (h0 : 0 ≤ tMin) (hδ : 0 < δ) :
    ∃ k : ℕ, IsLeast {k : ℕ | Passes L D v0 a0 vf af ((k : ℝ) * δ) ∧ tMin ≤ (k : ℝ) * δ} k ∧
      (∃ x ∈ insert tMin (candidates L D v0 a0 vf af), k = ⌈x / δ⌉₊) ∧
      IsLeast {k : ℕ | (∃ x ∈ insert tMin (candidates L D v0 a0 vf af), k = ⌈x / δ⌉₊) ∧
        Passes L D v0 a0 vf af ((k : ℝ) * δ) ∧ tMin ≤ (k : ℝ) * δ} k :=
  search_cycles (closed L D v0 a0 vf af) (fun i => (h i).eventuallyAll) (fun i => (h i).frontier_subset)
    (fun _ => passes_iff h) h0 hδ

/-! ### The gaps between feasible durations -/

/-- **The durations that are not common, exactly:** those below the least common duration, and those strictly
inside a blocked interval of the group. Both ends of a blocked interval are candidates that pass the test. -/
theorem notMem_iff [Finite ι] [Nonempty ι] :
    T ∉ Common L D v0 a0 vf af ↔ T < tSync L D v0 a0 vf af ∨
      ∃ a ∈ candidates L D v0 a0 vf af, ∃ b ∈ candidates L D v0 a0 vf af,
        Gap (Common L D v0 a0 vf af) a b ∧ T ∈ Ioo a b := by
  rw [notMem_iff_gap common_closed (common_eventuallyAll h) (tSync_isLeast h)]
  refine or_congr_right ⟨fun ⟨a, b, g, m⟩ => ?_, fun ⟨a, _, b, _, g, m⟩ => ⟨a, b, g, m⟩⟩
  exact ⟨a, frontier_common_subset h g.mem_frontier.1, b, frontier_common_subset h g.mem_frontier.2, g, m⟩

/-- **Between candidates the answer does not change:** on an interval that holds no candidate, every duration
passes the test or none does. -/
theorem passes_or_not_between [Finite ι] {I : Set ℝ} (hI : IsPreconnected I)
    (hd : Disjoint I (candidates L D v0 a0 vf af)) :
    (∀ T ∈ I, Passes L D v0 a0 vf af T) ∨ ∀ T ∈ I, ¬Passes L D v0 a0 vf af T :=
  (subset_or_disjoint_of_candidates common_closed (frontier_common_subset h) hI hd).imp
    (fun s _ hT => (passes_iff h).mpr (s hT))
    fun s _ hT p => disjoint_left.mp s hT ((passes_iff h).mp p)

/-- **Every duration above all candidates passes the test.** -/
theorem passes_of_candidates_lt [Finite ι] (hT : ∀ c ∈ candidates L D v0 a0 vf af, c < T) :
    Passes L D v0 a0 vf af T :=
  (passes_iff h).mpr
    (mem_of_candidates_lt common_closed (common_eventuallyAll h) (frontier_common_subset h) hT)

/-- **Finitely many blocked intervals, and fewer than candidates.** -/
theorem gaps_lt [Finite ι] [Nonempty ι] :
    {p : ℝ × ℝ | Gap (Common L D v0 a0 vf af) p.1 p.2}.Finite ∧
      {p : ℝ × ℝ | Gap (Common L D v0 a0 vf af) p.1 p.2}.ncard < (candidates L D v0 a0 vf af).ncard :=
  ncard_gaps_lt (frontier_common_subset h) (candidates_finite L D v0 a0 vf af) (tSync_isLeast h)

end

/-! ### The order of the joints does not matter -/

/-- **Permuting the joints leaves the common durations unchanged.** -/
theorem common_perm (L : ι → Limits) (D v0 a0 vf af : ι → ℝ) (e : Equiv.Perm ι) :
    Common (L ∘ e) (D ∘ e) (v0 ∘ e) (a0 ∘ e) (vf ∘ e) (af ∘ e) = Common L D v0 a0 vf af :=
  e.surjective.iInter_comp fun i => durations (L i) (D i) (v0 i) (a0 i) (vf i) (af i)

/-- **Permuting the joints leaves the least common duration unchanged,** and each joint keeps its own motion:
the motion of a joint that is written down depends on that joint and the duration only. -/
theorem tSync_perm (L : ι → Limits) (D v0 a0 vf af : ι → ℝ) (e : Equiv.Perm ι) :
    tSync (L ∘ e) (D ∘ e) (v0 ∘ e) (a0 ∘ e) (vf ∘ e) (af ∘ e) = tSync L D v0 a0 vf af := by
  unfold tSync
  rw [common_perm]

/-! ### The same limits in both directions are a special case -/

/-- Limits that are the same in both directions. -/
def _root_.Trajectories.Recovery.Limits.symmetric (V A J : ℝ) (hV : 0 < V) (hA : 0 < A) (hJ : 0 < J) :
    Limits :=
  ⟨-V, V, -A, A, J, neg_lt_zero.mpr hV, hV, neg_lt_zero.mpr hA, hA, hJ⟩

section Symmetric

variable {d s0 c0 sf cf V A J : ℝ} {hV : 0 < V} {hA : 0 < A} {hJ : 0 < J}

/-- **A motion under symmetric limits is a motion under limits per direction that agree.** -/
theorem motion_symmetric_iff {g : ℝ → ℝ} :
    Motion (Limits.symmetric V A J hV hA hJ) d s0 c0 sf cf T g ↔
      PositionJerkGeneral1D.Motion d s0 c0 sf cf V A J T g :=
  ⟨fun m => ⟨m.time_nonneg, m.displacement, m.vel_end, m.acc_start, m.acc_end,
      fun t ht => abs_le.mpr (m.vel_bound t ht), fun t ht => abs_le.mpr (m.acc_bound t ht), m.jerk⟩,
    fun m => ⟨m.time_nonneg, m.acc_start, m.acc_end, m.jerk_bound, fun t ht => abs_le.mp (m.acc_bound t ht),
      fun t ht => abs_le.mp (m.vel_bound t ht), m.vel_end, m.displacement⟩⟩

theorem durations_symmetric :
    durations (Limits.symmetric V A J hV hA hJ) d s0 c0 sf cf =
      {T | ∃ g, PositionJerkGeneral1D.Motion d s0 c0 sf cf V A J T g} :=
  Set.ext fun _ => exists_congr fun _ => motion_symmetric_iff

/-- The validity conditions of the symmetric problem are those of the problem with limits per direction. -/
theorem valid_symmetric (h : ManyAxes.Valid s0 c0 sf cf V A J) :
    Valid (Limits.symmetric V A J h.v_pos h.a_pos h.j_pos) s0 c0 sf cf := by
  have e1 : Recovery.settled (Limits.symmetric V A J h.v_pos h.a_pos h.j_pos) s0 c0 =
      PositionJerkGeneral1D.settled s0 c0 J := by
    unfold Recovery.settled PositionJerkGeneral1D.settled Limits.symmetric
    have := h.j_pos.ne'
    field_simp
  have e2 : sf - cf * |cf| / (2 * J) = PositionJerkGeneral1D.settled sf (-cf) J := by
    unfold PositionJerkGeneral1D.settled
    have := h.j_pos.ne'
    rw [abs_neg]
    field_simp
    ring
  exact ⟨⟨abs_le.mp h.a0_le, abs_le.mp h.v0_le, e1 ▸ abs_le.mp h.start⟩, abs_le.mp h.af_le,
    abs_le.mp h.vf_le, show sf - cf * |cf| / (2 * J) ∈ Icc (-V) V from e2 ▸ abs_le.mp h.target⟩

end Symmetric

/-- **The common durations of joints with symmetric limits are those of the same joints with limits per
direction that agree.** With `valid_symmetric`, every theorem of this file holds for them. -/
theorem common_symmetric {n : ℕ} (D v0 a0 vf af V A J : Fin n → ℝ) (hV : ∀ i, 0 < V i)
    (hA : ∀ i, 0 < A i) (hJ : ∀ i, 0 < J i) :
    Common (fun i => Limits.symmetric (V i) (A i) (J i) (hV i) (hA i) (hJ i)) D v0 a0 vf af =
      SyncGeneral.Common D v0 a0 vf af V A J :=
  iInter_congr fun _ => durations_symmetric

/-- **Their least common duration is the same number.** -/
theorem tSync_symmetric {n : ℕ} (D v0 a0 vf af V A J : Fin n → ℝ) (hV : ∀ i, 0 < V i)
    (hA : ∀ i, 0 < A i) (hJ : ∀ i, 0 < J i) :
    tSync (fun i => Limits.symmetric (V i) (A i) (J i) (hV i) (hA i) (hJ i)) D v0 a0 vf af =
      SyncGeneral.tSync D v0 a0 vf af V A J := by
  unfold tSync SyncGeneral.tSync
  rw [common_symmetric]

end Trajectories.DirectionalSync
