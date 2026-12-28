/-
docs/math.md, chapter 3, "A window at the target": the least time at which a motion ends in a window, that is, with a
speed in `[w1, w2]` and at a position in `[d1 t, d2 t]`, which may change with the duration `t`. The limits may differ
by direction, and the window may have any size. The start has to keep the limits also while its acceleration is taken off
at full jerk (`Recovery.Within`), and `w1` and `w2` have to be end speeds that keep them (`Jerk.Target`).

At the least time one of four motions ends in the window (`Listed`):

1. one to the corner `(w2, d1)`, fast and near;
2. one to the corner `(w1, d2)`, slow and far;
3. the one with a single peak: with a jerk limit the acceleration `crest`, up at full jerk, held at its limit if it gets
   there, and down at full jerk; without one the speed goes up at the full rate, with no turn;
4. its mirror, `trough`, down and up; without a jerk limit down at the full rate.

The other two corners are not needed. In 1 and 2 the position is the furthest or the least one that the end speed allows
in that time. In 3 and 4 the motion ends on the edge of the window, or it is the first one of its kind: a single ramp from
the first acceleration to the last, or no motion at all.

- `Jerk.search`, `Plain.search`: the least time of the list is the least time of all motions.
- `Jerk.listed_finite`, `Plain.listed_finite`: the list has finitely many times, if each position bound is always on one of
  finitely many lines `p + q t` with `q` strictly between the speed limits.
- `Jerk.exists_least`, `Plain.exists_least`: if any motion ends in the window, there is a least time.
- `Plain.not_uncut`: without the condition on `w1` and `w2` the list can miss the shortest motion.
-/
import Batteries.Tactic.OpenPrivate
import Trajectories.DirectionalClosed

namespace Trajectories.Window

open Set Filter Topology

noncomputable section

/-! ### Two convex sets that meet -/

/-- `K t w d` says that some motion of the duration `t` ends with the speed `w` at the position `d`. These are the
durations of the motions that end in the window. -/
def times (K : ℝ → ℝ → ℝ → Prop) (w1 w2 : ℝ) (d1 d2 : ℝ → ℝ) : Set ℝ :=
  {t | ∃ w ∈ Icc w1 w2, ∃ d ∈ Icc (d1 t) (d2 t), K t w d}

/-- `d` is the furthest or the least position of the motions of the duration `t` to the end speed `w`. -/
def Extreme (K : ℝ → ℝ → ℝ → Prop) (t w d : ℝ) : Prop :=
  IsGreatest {e | K t w e} d ∨ IsLeast {e | K t w e} d

/-- The motions of one kind, one for each duration `t`, end with the speed `h t` at the position `g t`. The one of
duration `t` ends in the window, and on its edge if it is not the first of its kind, of duration `s`. -/
def Entry (K : ℝ → ℝ → ℝ → Prop) (w1 w2 : ℝ) (d1 d2 : ℝ → ℝ) (s : ℝ) (h g : ℝ → ℝ) (t : ℝ) : Prop :=
  K t (h t) (g t) ∧ h t ∈ Icc w1 w2 ∧ g t ∈ Icc (d1 t) (d2 t) ∧
    (t = s ∨ h t = w1 ∨ h t = w2 ∨ g t = d1 t ∨ g t = d2 t)

/-- **The list:** two corners, and two motions of a kind with one parameter. -/
def Listed (K : ℝ → ℝ → ℝ → Prop) (w1 w2 : ℝ) (d1 d2 : ℝ → ℝ) (s : ℝ) (h g h' g' : ℝ → ℝ) (t : ℝ) : Prop :=
  Extreme K t w2 (d1 t) ∨ Extreme K t w1 (d2 t) ∨ Entry K w1 w2 d1 d2 s h g t ∨ Entry K w1 w2 d1 d2 s h' g' t

section Plane

variable {K : ℝ → ℝ → ℝ → Prop} {T lo hi w1 w2 : ℝ} {d1 d2 : ℝ → ℝ}

/-- What the proof uses of the motions of the duration `T` and of slightly shorter ones. -/
structure Ends (K : ℝ → ℝ → ℝ → Prop) (T lo hi w1 w2 : ℝ) : Prop where
  mix : ∀ {t w d w' d' x}, 0 ≤ x → x ≤ 1 → K t w d → K t w' d' →
    K t ((1-x)*w + x*w') ((1-x)*d + x*d')
  range : ∀ {w d}, K T w d → w ∈ Icc lo hi
  ahead : ∀ {w d w'}, K T w d → w1 ≤ w → w ≤ w' → w' ≤ hi → w' ≤ w2 → ∃ e, d ≤ e ∧ K T w' e
  behind : ∀ {w d w'}, K T w d → w ≤ w2 → w' ≤ w → lo ≤ w' → w1 ≤ w' → ∃ e, e ≤ d ∧ K T w' e
  near : ∀ {w d η}, K T w d → w ∈ Icc w1 w2 → w ∈ Ioo lo hi → 0 < η →
    ∀ᶠ t in 𝓝[<] T, ∃ e, |e - d| < η ∧ K t w e

/-- Between a motion that ends beyond the near edge and one that ends before the far edge there is one in the window. -/
private lemma hit {t w d w' d' : ℝ}
    (mix : ∀ {x}, 0 ≤ x → x ≤ 1 → K t w d → K t w' d' → K t ((1-x)*w + x*w') ((1-x)*d + x*d'))
    (k : K t w d) (k' : K t w' d') (hw : w ∈ Icc w1 w2) (hw' : w' ∈ Icc w1 w2) (le : d1 t ≤ d2 t)
    (hd : d1 t < d) (hd' : d' < d2 t) : t ∈ times K w1 w2 d1 d2 := by
  rcases le_or_gt d (d2 t) with a | a
  · exact ⟨w, hw, d, ⟨hd.le, a⟩, k⟩
  rcases le_or_gt (d1 t) d' with b | b
  · exact ⟨w', hw', d', ⟨b, hd'.le⟩, k'⟩
  have pos : 0 < d - d' := by linarith
  have x0 : 0 ≤ (d - d2 t)/(d - d') := div_nonneg (by linarith) pos.le
  have x1 : (d - d2 t)/(d - d') ≤ 1 := (div_le_one pos).mpr (by linarith)
  have m := mix x0 x1 k k'
  rw [show (1 - (d - d2 t)/(d - d'))*d + (d - d2 t)/(d - d')*d' = d2 t by field_simp; ring] at m
  exact ⟨_, convex_Icc w1 w2 hw hw' (sub_nonneg.mpr x1) x0 (by ring), d2 t, ⟨le, le_rfl⟩, m⟩

/-- Two such motions of the duration `T` leave room for a shorter one. -/
private lemma earlier {w d w' d' : ℝ} (E : Ends K T lo hi w1 w2) (c1 : ContinuousAt d1 T)
    (c2 : ContinuousAt d2 T) (le : ∀ t, d1 t ≤ d2 t)
    (k : K T w d) (hw : w ∈ Icc w1 w2) (iw : w ∈ Ioo lo hi) (hd : d1 T < d)
    (k' : K T w' d') (hw' : w' ∈ Icc w1 w2) (iw' : w' ∈ Ioo lo hi) (hd' : d' < d2 T) :
    ∃ t < T, t ∈ times K w1 w2 d1 d2 := by
  have a := E.near k hw iw (half_pos (sub_pos.mpr hd))
  have b := E.near k' hw' iw' (half_pos (sub_pos.mpr hd'))
  have p := (c1.eventually (gt_mem_nhds (show d1 T < (d1 T + d)/2 by linarith))).filter_mono
    (nhdsWithin_le_nhds (s := Iio T))
  have q := (c2.eventually (lt_mem_nhds (show (d' + d2 T)/2 < d2 T by linarith))).filter_mono
    (nhdsWithin_le_nhds (s := Iio T))
  obtain ⟨t, ⟨⟨⟨⟨e, he, m⟩, e', he', m'⟩, p⟩, q⟩, lt⟩ :=
    ((((a.and b).and p).and q).and self_mem_nhdsWithin).exists
  rw [abs_lt] at he he'
  exact ⟨t, lt, hit E.mix m m' hw hw' (le t) (by linarith [he.1]) (by linarith [he'.2])⟩

/-- **At the least time** a corner is reached at an extreme position, or a motion that ends as fast or as slow as any
ends in the window. -/
private lemma corner_or_end (E : Ends K T lo hi w1 w2) (c1 : ContinuousAt d1 T) (c2 : ContinuousAt d2 T)
    (le : ∀ t, d1 t ≤ d2 t) (least : IsLeast (times K w1 w2 d1 d2) T) :
    Extreme K T w2 (d1 T) ∨ Extreme K T w1 (d2 T) ∨
      (hi ∈ Icc w1 w2 ∧ ∃ d ∈ Icc (d1 T) (d2 T), K T hi d) ∨
      (lo ∈ Icc w1 w2 ∧ ∃ d ∈ Icc (d1 T) (d2 T), K T lo d) := by
  obtain ⟨w, hw, d, hd, k⟩ := least.1
  obtain ⟨l, r⟩ := E.range k
  rcases r.eq_or_lt with rfl | r
  · exact .inr (.inr (.inl ⟨hw, d, hd, k⟩))
  rcases l.eq_or_lt with rfl | l
  · exact .inr (.inr (.inr ⟨hw, d, hd, k⟩))
  have none {w d w' d'} (k : K T w d) (hw : w ∈ Icc w1 w2) (iw : w ∈ Ioo lo hi) (hd : d1 T < d)
      (k' : K T w' d') (hw' : w' ∈ Icc w1 w2) (iw' : w' ∈ Ioo lo hi) (hd' : d' < d2 T) : False := by
    obtain ⟨t, lt, m⟩ := earlier E c1 c2 le k hw iw hd k' hw' iw' hd'
    exact lt.not_ge (least.2 m)
  -- A position inside those of a corner's speed would leave room.
  have extreme {w x} (k : K T w x) (hx : x ∈ Icc (d1 T) (d2 T)) (hw : w ∈ Icc w1 w2)
      (iw : w ∈ Ioo lo hi) : Extreme K T w x := by
    by_contra no
    simp only [Extreme, IsGreatest, IsLeast, upperBounds, lowerBounds, mem_ofPred_eq, not_or, not_and,
      not_forall, not_le] at no
    obtain ⟨e, me, he⟩ := no.1 k
    obtain ⟨e', me', he'⟩ := no.2 k
    exact none me hw iw (hx.1.trans_lt he) me' hw iw (he'.trans_le hx.2)
  have half {x y : ℝ} : (1 - 1/2)*x + 1/2*y = (x + y)/2 := by ring
  by_contra! no
  obtain ⟨n1, n2, n3, n4⟩ := no
  have beyond : ∃ w' d', K T w' d' ∧ w' ∈ Icc w1 w2 ∧ w' ∈ Ioo lo hi ∧ d1 T < d' := by
    rcases hd.1.lt_or_eq with s | s
    · exact ⟨w, d, k, hw, ⟨l, r⟩, s⟩
    have ww : w ≤ min w2 hi := le_min hw.2 r.le
    obtain ⟨e, de, m⟩ := E.ahead k hw.1 ww (min_le_right _ _) (min_le_left _ _)
    rcases de.lt_or_eq with de | rfl
    · have m' := E.mix (x := 1/2) (by norm_num) (by norm_num) k m
      rw [half, half] at m'
      have a := min_le_left w2 hi
      have b := min_le_right w2 hi
      exact ⟨_, _, m', ⟨by linarith [hw.1], by linarith [hw.2]⟩, ⟨by linarith, by linarith⟩, by linarith⟩
    rcases lt_or_ge w2 hi with a | a
    · rw [min_eq_left a.le] at m
      rw [← s] at m hd
      exact absurd (extreme m hd ⟨hw.1.trans hw.2, le_rfl⟩ ⟨l.trans_le hw.2, a⟩) n1
    · rw [min_eq_right a] at m
      exact absurd m (n3 ⟨hw.1.trans r.le, a⟩ d hd)
  have before : ∃ w' d', K T w' d' ∧ w' ∈ Icc w1 w2 ∧ w' ∈ Ioo lo hi ∧ d' < d2 T := by
    rcases hd.2.lt_or_eq with s | s
    · exact ⟨w, d, k, hw, ⟨l, r⟩, s⟩
    have ww : max w1 lo ≤ w := max_le hw.1 l.le
    obtain ⟨e, de, m⟩ := E.behind k hw.2 ww (le_max_right _ _) (le_max_left _ _)
    rcases de.lt_or_eq with de | rfl
    · have m' := E.mix (x := 1/2) (by norm_num) (by norm_num) k m
      rw [half, half] at m'
      have a := le_max_left w1 lo
      have b := le_max_right w1 lo
      exact ⟨_, _, m', ⟨by linarith [hw.1], by linarith [hw.2]⟩, ⟨by linarith, by linarith⟩, by linarith⟩
    rcases lt_or_ge lo w1 with a | a
    · rw [max_eq_left a.le] at m
      rw [s] at m hd
      exact absurd (extreme m hd ⟨le_rfl, hw.1.trans hw.2⟩ ⟨a, hw.1.trans_lt r⟩) n2
    · rw [max_eq_right a] at m
      exact absurd m (n4 ⟨a, l.le.trans hw.2⟩ _ hd)
  obtain ⟨_, _, k, a, b, c⟩ := beyond
  obtain ⟨_, _, k', a', b', c'⟩ := before
  exact none k a b c k' a' b' c'

/-- At the least time a motion of one kind that is not the first one is on the edge of the window. -/
private lemma on_edge {s : ℝ} {h g : ℝ → ℝ} (hc : ContinuousAt h T) (gc : ContinuousAt g T)
    (c1 : ContinuousAt d1 T) (c2 : ContinuousAt d2 T)
    (near : T ≠ s → ∀ᶠ t in 𝓝[<] T, h t ∈ Icc w1 w2 → K t (h t) (g t))
    (least : IsLeast (times K w1 w2 d1 d2) T) (k : K T (h T) (g T)) (hh : h T ∈ Icc w1 w2)
    (hg : g T ∈ Icc (d1 T) (d2 T)) : Entry K w1 w2 d1 d2 s h g T := by
  refine ⟨k, hh, hg, ?_⟩
  by_contra! no
  obtain ⟨n0, n1, n2, n3, n4⟩ := no
  have e1 := hc.eventually (Ioo_mem_nhds (hh.1.lt_of_ne' n1) (hh.2.lt_of_ne n2))
  have e2 := c1.eventually_lt gc (hg.1.lt_of_ne' n3)
  have e3 := gc.eventually_lt c2 (hg.2.lt_of_ne n4)
  obtain ⟨t, ⟨m, x, y, z⟩, lt⟩ := (((near n0).and
    ((e1.and (e2.and e3)).filter_mono nhdsWithin_le_nhds)).and self_mem_nhdsWithin).exists
  have x' : h t ∈ Icc w1 w2 := ⟨x.1.le, x.2.le⟩
  exact (not_le.mpr lt) (least.2 ⟨_, x', _, ⟨y.le, z.le⟩, m x'⟩)

/-- Every time of the list is that of a motion that ends in the window. -/
theorem Listed.mem {s t : ℝ} {h g h' g' : ℝ → ℝ} (hw : w1 ≤ w2) (le : d1 t ≤ d2 t)
    (l : Listed K w1 w2 d1 d2 s h g h' g' t) : t ∈ times K w1 w2 d1 d2 := by
  rcases l with (l | l) | (l | l) | l | l
  · exact ⟨w2, ⟨hw, le_rfl⟩, _, ⟨le_rfl, le⟩, l.1⟩
  · exact ⟨w2, ⟨hw, le_rfl⟩, _, ⟨le_rfl, le⟩, l.1⟩
  · exact ⟨w1, ⟨le_rfl, hw⟩, _, ⟨le, le_rfl⟩, l.1⟩
  · exact ⟨w1, ⟨le_rfl, hw⟩, _, ⟨le, le_rfl⟩, l.1⟩
  · exact ⟨_, l.2.1, _, l.2.2.1, l.1⟩
  · exact ⟨_, l.2.1, _, l.2.2.1, l.1⟩

/-- If the least time is on the list, the least time of the list is the least time. -/
private lemma isLeast_iff {S R : Set ℝ} (sub : R ⊆ S) (ex : S.Nonempty → ∃ t, IsLeast S t)
    (mem : ∀ t, IsLeast S t → t ∈ R) : IsLeast R T ↔ IsLeast S T := by
  refine ⟨fun h => ?_, fun h => ⟨mem T h, fun t ht => h.2 (sub ht)⟩⟩
  obtain ⟨t, ht⟩ := ex ⟨T, sub h.1⟩
  rwa [le_antisymm (h.2 (mem t ht)) (ht.2 (sub h.1))]

/-- The ends of the motions up to a duration form a closed and bounded set, so there is a least time. -/
private lemma least_of_closed {B : ℝ} (closed : IsClosed {p : ℝ × ℝ × ℝ | K p.1 p.2.1 p.2.2})
    (pos : ∀ {t w d}, K t w d → 0 ≤ t) (bound : ∀ {t w d}, K t w d → |d| ≤ B*t)
    (c1 : Continuous d1) (c2 : Continuous d2) (ne : (times K w1 w2 d1 d2).Nonempty) :
    ∃ t, IsLeast (times K w1 w2 d1 d2) t := by
  obtain ⟨M, hM⟩ := ne
  have M0 : 0 ≤ M := by obtain ⟨_, _, _, _, k⟩ := hM; exact pos k
  have B' {t : ℝ} (h0 : 0 ≤ t) (h1 : t ≤ M) : B*t ≤ |B| * M :=
    (mul_le_mul_of_nonneg_right (le_abs_self B) h0).trans (mul_le_mul_of_nonneg_left h1 (abs_nonneg B))
  let C : Set (ℝ × ℝ × ℝ) := {p | K p.1 p.2.1 p.2.2} ∩ {p | d1 p.1 ≤ p.2.2 ∧ p.2.2 ≤ d2 p.1} ∩
    (Icc 0 M ×ˢ Icc w1 w2 ×ˢ Icc (-(|B| * M)) (|B| * M))
  have hC : IsCompact C := (isCompact_Icc.prod (isCompact_Icc.prod isCompact_Icc)).inter_left
    (closed.inter ((isClosed_le (c1.comp continuous_fst) (by fun_prop)).inter
      (isClosed_le (by fun_prop) (c2.comp continuous_fst))))
  have mem {t : ℝ} (ht : t ∈ times K w1 w2 d1 d2) (tM : t ≤ M) : t ∈ Prod.fst '' C := by
    obtain ⟨w, hw, d, hd, k⟩ := ht
    exact ⟨(t, w, d), ⟨⟨k, hd⟩, ⟨pos k, tM⟩, hw, abs_le.mp ((bound k).trans (B' (pos k) tM))⟩, rfl⟩
  obtain ⟨t, ht⟩ := (hC.image continuous_fst).exists_isLeast ⟨M, mem hM le_rfl⟩
  refine ⟨t, ?_, fun s hs => ?_⟩
  · obtain ⟨⟨_, w, d⟩, ⟨⟨k, hd⟩, -, hw, -⟩, rfl⟩ := ht.1
    exact ⟨w, hw, d, hd, k⟩
  · rcases le_total s M with l | l
    · exact ht.2 (mem hs l)
    · exact (ht.2 (mem hM le_rfl)).trans l

/-- The list is finite if the corners and the edges are reached at finitely many times. -/
private lemma finite_of {s : ℝ} {h g h' g' : ℝ → ℝ} {R : Finset (ℝ × ℝ)}
    (r1 : ∀ t, ∃ l ∈ R, d1 t = l.1 + l.2*t) (r2 : ∀ t, ∃ l ∈ R, d2 t = l.1 + l.2*t)
    (start : ∀ {t w d}, K t w d → s ≤ t)
    (a : ∀ l ∈ R, {t | Extreme K t w2 (l.1 + l.2*t)}.Finite)
    (b : ∀ l ∈ R, {t | Extreme K t w1 (l.1 + l.2*t)}.Finite)
    (c : ∀ w, {t | s ≤ t ∧ h t = w}.Finite) (c' : ∀ w, {t | s ≤ t ∧ h' t = w}.Finite)
    (e : ∀ l ∈ R, {t | s ≤ t ∧ g t = l.1 + l.2*t}.Finite)
    (e' : ∀ l ∈ R, {t | s ≤ t ∧ g' t = l.1 + l.2*t}.Finite) :
    {t | Listed K w1 w2 d1 d2 s h g h' g' t}.Finite := by
  have entry {h g : ℝ → ℝ} (c : ∀ w, {t | s ≤ t ∧ h t = w}.Finite)
      (e : ∀ l ∈ R, {t | s ≤ t ∧ g t = l.1 + l.2*t}.Finite) :
      {t | Entry K w1 w2 d1 d2 s h g t}.Finite := by
    refine (((finite_singleton s).union ((c w1).union (c w2))).union (R.finite_toSet.biUnion e)).subset ?_
    rintro t ⟨k, -, -, o⟩
    have st := start k
    rcases o with o | o | o | o | o
    · exact .inl (.inl o)
    · exact .inl (.inr (.inl ⟨st, o⟩))
    · exact .inl (.inr (.inr ⟨st, o⟩))
    · obtain ⟨l, hl, q⟩ := r1 t
      exact .inr (mem_biUnion hl ⟨st, o.trans q⟩)
    · obtain ⟨l, hl, q⟩ := r2 t
      exact .inr (mem_biUnion hl ⟨st, o.trans q⟩)
  refine (((R.finite_toSet.biUnion a).union (R.finite_toSet.biUnion b)).union
    ((entry c e).union (entry c' e'))).subset ?_
  rintro t (o | o | o | o)
  · obtain ⟨l, hl, q⟩ := r1 t
    exact .inl (.inl (mem_biUnion hl (show Extreme K t w2 _ from q ▸ o)))
  · obtain ⟨l, hl, q⟩ := r2 t
    exact .inl (.inr (mem_biUnion hl (show Extreme K t w1 _ from q ▸ o)))
  · exact .inr (.inl o)
  · exact .inr (.inr o)

end Plane

/-! ### With a jerk limit of 1 -/

namespace Jerk

open MeasureTheory intervalIntegral PositionJerk1D Directional
open PositionJerkState1D (vel)
open PositionJerkGeneral1D (base offset gain area)
open Recovery (Limits Motion Within settled)
open private rigid from Trajectories.DirectionalContact
open private finite_quartic finite_quadratic from Trajectories.DirectionalRoots

section Unit

variable {D v a w f lo V P N T t w1 w2 : ℝ} {d1 d2 : ℝ → ℝ} {g : ℝ → ℝ}

private def Unit (v a f lo V P N t w d : ℝ) : Prop := ∃ g, UnitMotion d v a w f lo V P N t g

private lemma congr {L : Recovery.Bounds} {u : ℝ → ℝ} (m : Motion L D v a w f T g)
    (e : EqOn g u (Icc 0 T)) : Motion L D v a w f T u := by
  have T0 := m.time_nonneg
  have hv {t : ℝ} (h : t ∈ Icc 0 T) : vel v u t = vel v g t := by
    unfold vel velocity
    rw [integral_congr fun s hs => (e (Icc_subset_Icc le_rfl h.2 (uIcc_of_le h.1 ▸ hs))).symm]
  refine ⟨T0, (e ⟨le_rfl, T0⟩).symm.trans m.acc_start, (e ⟨T0, le_rfl⟩).symm.trans m.acc_end,
    fun s hs t ht => ?_, fun t h => e h ▸ m.acc_bound t h, fun t h => (hv h).symm ▸ m.vel_bound t h,
    (hv ⟨T0, le_rfl⟩).trans m.vel_end, ?_⟩
  · rw [← e hs, ← e ht]
    exact m.jerk s hs t ht
  · rw [integral_congr fun s hs => hv (uIcc_of_le T0 ▸ hs)]
    exact m.displacement

private lemma lowest_eq (a f N t s : ℝ) : lowest a f N t s = -highest (-a) (-f) N t s := by
  unfold lowest highest
  rw [← max_neg_neg, ← max_neg_neg]
  congr 2 <;> ring

private lemma vel_lowest (v a f N t x : ℝ) :
    vel v (lowest a f N t) x = -vel (-v) (highest (-a) (-f) N t) x := by
  unfold vel velocity
  simp only [lowest_eq, intervalIntegral.integral_neg]
  ring

private lemma way_lowest (v a f N t x : ℝ) :
    (∫ s in (0)..x, vel v (lowest a f N t) s) = -∫ s in (0)..x, vel (-v) (highest (-a) (-f) N t) s := by
  simp only [vel_lowest, intervalIntegral.integral_neg]

private lemma vel_continuous : Continuous fun q : ℝ × ℝ => vel v (highest a f P q.1) q.2 :=
  continuous_const.add (continuous_parametric_primitive_of_continuous (f := highest a f P)
    (by unfold highest; fun_prop))

private lemma speed_continuous : Continuous fun t => vel v (highest a f P t) t :=
  vel_continuous.comp (continuous_id.prodMk continuous_id)

private lemma way_continuous : Continuous fun t => ∫ s in (0)..t, vel v (highest a f P t) s :=
  (continuous_parametric_primitive_of_continuous (f := fun t => vel v (highest a f P t))
    vel_continuous).comp (continuous_id.prodMk continuous_id)

/-- Only the highest acceleration ends as fast as it does. -/
private lemma highest_unique (m : UnitMotion D v a w f lo V P N T g)
    (e : w = vel v (highest a f P T) T) : EqOn g (highest a f P T) (Icc 0 T) := by
  have T0 := m.time_nonneg
  have c : Continuous (highest a f P T) := by unfold highest; fun_prop
  rcases T0.eq_or_lt with z | pos
  · subst z
    intro t ht
    have t0 : t = 0 := le_antisymm ht.2 ht.1
    subst t0
    refine le_antisymm (m.between 0 ht).2 ?_
    rw [m.acc_start]
    exact (min_le_right _ _).trans ((min_le_left _ _).trans (by simp))
  refine rigid pos (continuousOn_of_jerk zero_le_one m.jerk) c.continuousOn
    (fun t ht => (m.between t ht).2) ?_
  have l := m.vel_end.trans e
  unfold vel velocity at l
  linarith

private lemma way_eq (m : UnitMotion D v a w f lo V P N T g) (e : w = vel v (highest a f P T) T) :
    D = ∫ s in (0)..T, vel v (highest a f P T) s :=
  (congr m (highest_unique m e)).displacement.symm

private lemma low_le (m : UnitMotion D v a w f lo V P N T g) :
    vel v (lowest a f N T) T ≤ w ∧ w ≤ vel v (highest a f P T) T := by
  obtain ⟨-, l, r⟩ := m.domain
  unfold vel velocity
  constructor <;> linarith

private lemma lowest_le (ha : -N ≤ a ∧ a ≤ P) (hf : -N ≤ f ∧ f ≤ P) (hT : |f-a| ≤ T) {s : ℝ}
    (hs : s ∈ Icc 0 T) : lowest a f N T s ≤ highest a f P T s := by
  obtain ⟨l, r⟩ := abs_le.mp hT
  obtain ⟨s0, sT⟩ := hs
  refine max_le (le_min ?_ (le_min ?_ ?_)) (max_le (le_min ?_ (le_min ?_ ?_)) (le_min ?_ (le_min ?_ ?_)))
    <;> linarith [ha.1, ha.2, hf.1, hf.2]

private lemma low_le_high (ha : -N ≤ a ∧ a ≤ P) (hf : -N ≤ f ∧ f ≤ P) (hT : |f-a| ≤ T) :
    (∫ s in (0)..T, lowest a f N T s) ≤ ∫ s in (0)..T, highest a f P T s :=
  integral_mono_on ((abs_nonneg _).trans hT)
    ((by unfold lowest; fun_prop : Continuous (lowest a f N T)).intervalIntegrable _ _)
    ((by unfold highest; fun_prop : Continuous (highest a f P T)).intervalIntegrable _ _)
    fun _ hs => lowest_le ha hf hT hs

/-- To a higher end speed there is a motion that goes at least as far. -/
private lemma ahead {w' : ℝ} (hv : Safe lo V P N v a) (hw : Safe lo V N P w' (-f))
    (m : UnitMotion D v a w f lo V P N T g) (le : w ≤ w') (hi : w' ≤ vel v (highest a f P T) T) :
    ∃ e, D ≤ e ∧ Unit v a f lo V P N T w' e := by
  obtain ⟨dur, l, -⟩ := m.domain
  unfold vel velocity at hi
  obtain ⟨U, hU⟩ := Domain.upper (w := w') ⟨dur, by linarith, by linarith⟩ hv hw
  exact ⟨U, hU.ahead hv hw m le, (hU.greatest hv hw).1⟩

private lemma behind {w' : ℝ} (hv : Safe lo V P N v a) (hw : Safe lo V N P w' (-f))
    (m : UnitMotion D v a w f lo V P N T g) (le : w' ≤ w) (hl : vel v (lowest a f N T) T ≤ w') :
    ∃ e, e ≤ D ∧ Unit v a f lo V P N T w' e := by
  obtain ⟨e, he, u, hu⟩ := ahead (safe_neg hv) (safe_neg hw) m.mirror (neg_le_neg le)
    (by rw [vel_lowest] at hl; linarith)
  have r := hu.mirror
  simp only [neg_neg] at r
  exact ⟨-e, by linarith, _, r⟩

private lemma closed : IsClosed {q : ℝ × ℝ | Unit v a f lo V P N q.1 w q.2} :=
  (Recovery.closed_motions_of_bounds ⟨lo, V, -N, P, 1⟩ zero_lt_one w f).preimage
    (by fun_prop : Continuous fun q : ℝ × ℝ => (q.1, q.2, v, a))

private lemma abs_way {L : Recovery.Bounds} (m : Motion L D v a w f T g) :
    |D| ≤ max |L.vMin| |L.vMax| * T := by
  have T0 := m.time_nonneg
  rw [← m.displacement, ← Real.norm_eq_abs]
  refine (intervalIntegral.norm_integral_le_of_norm_le_const (C := max |L.vMin| |L.vMax|)
    fun t ht => ?_).trans_eq (by rw [sub_zero, abs_of_nonneg T0])
  rw [uIoc_of_le T0] at ht
  have b := m.vel_bound t (Ioc_subset_Icc_self ht)
  exact abs_le_max_abs_abs b.1 b.2

/-- A motion that is neither the slowest nor the fastest at its end has motions beside it in every duration near its own. -/
private lemma near {η : ℝ} (hv : Safe lo V P N v a) (hw : Safe lo V N P w (-f))
    (k : Unit v a f lo V P N T w D) (l : vel v (lowest a f N T) T < w)
    (r : w < vel v (highest a f P T) T) (pos : 0 < η) :
    ∀ᶠ t in 𝓝[<] T, ∃ e, |e - D| < η ∧ Unit v a f lo V P N t w e := by
  obtain ⟨g, m⟩ := k
  have T0 := m.time_nonneg
  by_cases other : ∃ e, e ≠ D ∧ Unit v a f lo V P N T w e
  · obtain ⟨e, ne, u, mu⟩ := other
    -- Halfway to `e`, or closer, neither envelope is touched.
    obtain ⟨x, x0, x1, hx⟩ : ∃ x : ℝ, 0 < x ∧ x < 1 ∧ x * |e - D| < η := by
      have p := abs_pos.mpr (sub_ne_zero.mpr ne)
      refine ⟨min (1/2) (η/(2*|e - D|)), lt_min (by norm_num) (by positivity),
        (min_le_left _ _).trans_lt (by norm_num), ?_⟩
      calc min (1/2) (η/(2*|e - D|)) * |e - D| ≤ η/(2*|e - D|) * |e - D| :=
            mul_le_mul_of_nonneg_right (min_le_right _ _) p.le
        _ = η/2 := by field_simp
        _ < η := half_lt_self pos
    have mx := m.mix x0.le x1.le mu
    have off : (1-x)*D + x*e - D = x*(e - D) := by ring
    have small : |(1-x)*D + x*e - D| < η := by rwa [off, abs_mul, abs_of_pos x0]
    have m1 : ¬Upper ((1-x)*D + x*e) v a w f V P N T := fun up => by
      have u1 := (up.greatest hv hw).2 ⟨_, m⟩
      have u2 := (up.greatest hv hw).2 ⟨_, mu⟩
      rcases lt_or_gt_of_ne ne with s | s <;> nlinarith
    have m2 : ¬Upper (-((1-x)*D + x*e)) (-v) (-a) (-w) (-f) (-lo) N P T := fun up => by
      have u1 := (up.greatest (safe_neg hv) (safe_neg hw)).2 ⟨_, m.mirror⟩
      have u2 := (up.greatest (safe_neg hv) (safe_neg hw)).2 ⟨_, mu.mirror⟩
      rcases lt_or_gt_of_ne ne with s | s <;> nlinarith
    exact ((nearby hv hw mx m1 m2).filter_mono nhdsWithin_le_nhds).mono fun t ht => ⟨_, small, ht⟩
  -- There is one position only: the motions of the nearby durations close in on it.
  push Not at other
  have ha : -N ≤ a ∧ a ≤ P := ⟨hv.1, hv.2.1⟩
  have hf : -N ≤ f ∧ f ≤ P := ⟨by linarith [hw.2.1], by linarith [hw.1]⟩
  obtain ⟨dur, -, -⟩ := m.domain
  have strict : |f-a| < T := by
    refine dur.lt_of_ne fun e => (l.trans r).ne ?_
    unfold vel velocity
    congr 1
    refine integral_congr fun s hs => ?_
    rw [uIcc_of_le T0] at hs
    obtain ⟨s0, sT⟩ := hs
    refine le_antisymm (lowest_le ha hf dur ⟨s0, sT⟩) ?_
    rcases abs_cases (f-a) with ⟨q, -⟩ | ⟨q, -⟩
    · exact (min_le_right _ _).trans ((min_le_left _ _).trans
        (le_max_of_le_right (le_max_of_le_right (by linarith))))
    · exact (min_le_right _ _).trans ((min_le_right _ _).trans
        (le_max_of_le_right (le_max_of_le_left (by linarith))))
  have cl : Continuous fun t => vel v (lowest a f N t) t := by
    simp only [vel_lowest]
    exact speed_continuous.neg
  have dom : ∀ᶠ t in 𝓝 T, ∃ e, Unit v a f lo V P N t w e := by
    filter_upwards [lt_mem_nhds strict, cl.continuousAt.eventually (gt_mem_nhds l),
      speed_continuous.continuousAt.eventually (lt_mem_nhds r)] with t x y z
    unfold vel velocity at y z
    obtain ⟨U, hU⟩ := Domain.upper (w := w) ⟨x.le, by linarith, by linarith⟩ hv hw
    exact ⟨U, (hU.greatest hv hw).1⟩
  let B := max |lo| |V|
  have B0 : 0 ≤ B := (abs_nonneg _).trans (le_max_left _ _)
  let C : Set (ℝ × ℝ) := {q | Unit v a f lo V P N q.1 w q.2} ∩ {q | η ≤ |q.2 - D|} ∩
    (Icc 0 T ×ˢ Icc (-(B*T)) (B*T))
  have hC : IsClosed (Prod.fst '' C) := ((isCompact_Icc.prod isCompact_Icc).inter_left
    (closed.inter (isClosed_le continuous_const (by fun_prop)))).image continuous_fst |>.isClosed
  have out : T ∉ Prod.fst '' C := by
    rintro ⟨⟨t, e⟩, ⟨⟨k, far⟩, -⟩, h⟩
    simp only at h
    subst h
    have : e = D := by
      by_contra ne
      exact other e ne k
    rw [mem_ofPred_eq, this, sub_self, abs_zero] at far
    exact pos.not_ge far
  filter_upwards [(dom.and (hC.isOpen_compl.mem_nhds out)).filter_mono nhdsWithin_le_nhds,
    self_mem_nhdsWithin] with t ⟨⟨e, k⟩, no⟩ lt
  refine ⟨e, ?_, k⟩
  by_contra far
  obtain ⟨u, mu⟩ := k
  have b : |e| ≤ B*T := (abs_way mu).trans (mul_le_mul_of_nonneg_left (le_of_lt lt) B0)
  exact no ⟨(t, e), ⟨⟨⟨u, mu⟩, not_lt.mp far⟩, ⟨mu.time_nonneg, le_of_lt lt⟩, abs_le.mp b⟩, rfl⟩

private lemma safe_between (h1 : Safe lo V N P w1 (-f)) (h2 : Safe lo V N P w2 (-f)) (hw : w ∈ Icc w1 w2) :
    Safe lo V N P w (-f) := by
  obtain ⟨n1, n2, n3, -, n5, -⟩ := h1
  obtain ⟨-, -, -, m4, -, m6⟩ := h2
  obtain ⟨l, r⟩ := hw
  exact ⟨n1, n2, by linarith, by linarith, by linarith, by linarith⟩

private lemma ends (hv : Safe lo V P N v a) (h1 : Safe lo V N P w1 (-f)) (h2 : Safe lo V N P w2 (-f)) :
    Ends (Unit v a f lo V P N) T (vel v (lowest a f N T) T) (vel v (highest a f P T) T) w1 w2 where
  mix := fun x0 x1 ⟨_, m⟩ ⟨_, n⟩ => ⟨_, m.mix_ends zero_le_one x0 x1 n⟩
  range := fun ⟨_, m⟩ => low_le m
  ahead := fun ⟨_, m⟩ l le hi r => ahead hv (safe_between h1 h2 ⟨l.trans le, r⟩) m le hi
  behind := fun ⟨_, m⟩ r le lo l => behind hv (safe_between h1 h2 ⟨l, le.trans r⟩) m le lo
  near := fun k hw i pos => near hv (safe_between h1 h2 hw) k i.1 i.2 pos

private lemma highest_reached (hv : Safe lo V P N v a)
    (hw : Safe lo V N P (vel v (highest a f P t) t) (-f)) (ht : |f-a| ≤ t) :
    Unit v a f lo V P N t (vel v (highest a f P t) t) (∫ s in (0)..t, vel v (highest a f P t) s) := by
  have ha : -N ≤ a ∧ a ≤ P := ⟨hv.1, hv.2.1⟩
  have hf : -N ≤ f ∧ f ≤ P := ⟨by linarith [hw.2.1], by linarith [hw.1]⟩
  have le := low_le_high ha hf ht
  obtain ⟨U, hU⟩ := Domain.upper (w := vel v (highest a f P t) t) (T := t)
    ⟨ht, by unfold vel velocity; linarith, by unfold vel velocity; linarith⟩ hv hw
  obtain ⟨g, m⟩ := (hU.greatest hv hw).1
  rw [← way_eq m rfl]
  exact ⟨g, m⟩

private lemma lowest_reached (hv : Safe lo V P N v a)
    (hw : Safe lo V N P (vel v (lowest a f N t) t) (-f)) (ht : |f-a| ≤ t) :
    Unit v a f lo V P N t (vel v (lowest a f N t) t) (∫ s in (0)..t, vel v (lowest a f N t) s) := by
  have hw' := safe_neg hw
  rw [vel_lowest, neg_neg] at hw'
  obtain ⟨g, m⟩ := highest_reached (t := t) (safe_neg hv) hw' (by rwa [neg_sub_neg, abs_sub_comm])
  have r := m.mirror
  simp only [neg_neg] at r
  rw [vel_lowest, way_lowest]
  exact ⟨_, r⟩

/-- **At the least time a motion of the list ends in the window,** at jerk limit 1. -/
private lemma unit_listed (hv : Safe lo V P N v a) (h1 : Safe lo V N P w1 (-f))
    (h2 : Safe lo V N P w2 (-f)) (c1 : Continuous d1) (c2 : Continuous d2) (le : ∀ t, d1 t ≤ d2 t)
    (least : IsLeast (times (Unit v a f lo V P N) w1 w2 d1 d2) T) :
    Listed (Unit v a f lo V P N) w1 w2 d1 d2 |f-a|
      (fun t => vel v (highest a f P t) t) (fun t => ∫ s in (0)..t, vel v (highest a f P t) s)
      (fun t => vel v (lowest a f N t) t) (fun t => ∫ s in (0)..t, vel v (lowest a f N t) s) T := by
  have before {k : ℝ → Prop} (dur : |f-a| ≤ T) (ne : T ≠ |f-a|) (h : ∀ t, |f-a| ≤ t → k t) :
      ∀ᶠ t in 𝓝[<] T, k t :=
    ((lt_mem_nhds (dur.lt_of_ne' ne)).filter_mono nhdsWithin_le_nhds).mono fun t ht => h t (le_of_lt ht)
  rcases corner_or_end (ends hv h1 h2) c1.continuousAt c2.continuousAt le least with
    o | o | ⟨hh, d, hd, g, m⟩ | ⟨hh, d, hd, g, m⟩
  · exact .inl o
  · exact .inr (.inl o)
  · obtain rfl := way_eq m rfl
    exact .inr (.inr (.inl (on_edge speed_continuous.continuousAt way_continuous.continuousAt
      c1.continuousAt c2.continuousAt
      (fun ne => before m.domain.1 ne fun t ht hw => highest_reached hv (safe_between h1 h2 hw) ht)
      least ⟨g, m⟩ hh hd)))
  · have e := way_eq m.mirror (by rw [vel_lowest, neg_neg])
    have e' : d = ∫ s in (0)..T, vel v (lowest a f N T) s := by rw [way_lowest, ← e, neg_neg]
    subst e'
    refine .inr (.inr (.inr (on_edge ?_ ?_ c1.continuousAt c2.continuousAt
      (fun ne => before m.domain.1 ne fun t ht hw => lowest_reached hv (safe_between h1 h2 hw) ht)
      least ⟨g, m⟩ hh hd)))
    · simp only [vel_lowest]
      exact speed_continuous.neg.continuousAt
    · simp only [way_lowest]
      exact way_continuous.neg.continuousAt

/-! ### The list is finite -/

/-- A position that moves at the speed `q` is a position at rest, for an axis whose speeds are all less by `q`. -/
private lemma top_finite {p q : ℝ} (hP : 0 < P) (hN : 0 < N) (hv : Safe lo V P N v a)
    (hw : Safe lo V N P w (-f)) (hq : q < V) :
    {t | IsGreatest {e | Unit v a f lo V P N t w e} (p + q*t)}.Finite := by
  refine (root_finite (D := p) (v := v-q) (a := a) (w := w-q) (f := f) (V := V-q) hP hN).subset
    fun t ht => (root_iff_upper hP hN (sub_pos.mpr hq)).mpr ?_
  obtain ⟨_, m⟩ := ht.1
  obtain ⟨U, hU⟩ := m.domain.upper hv hw
  have e := ht.unique (hU.greatest hv hw)
  obtain ⟨x, z, h, k, c, ⟨hp, eq, cv, cap⟩, rfl⟩ := hU
  have time := hp.2.2.2.2.2.2.2.2.2.2.2
  refine ⟨x, z, h, k, c, ⟨hp, ?_, ?_, ?_⟩, ?_⟩
  · unfold base at eq ⊢; linarith
  · exact cv.imp_right fun cv => by unfold base at cv ⊢; linarith
  · exact cap.imp_right (Or.imp_right fun cap => by unfold base at cap ⊢; linarith)
  · rw [time] at e
    unfold area offset base at e ⊢
    dsimp only at e ⊢
    linear_combination e

private lemma extreme_finite {p q : ℝ} (hP : 0 < P) (hN : 0 < N) (hv : Safe lo V P N v a)
    (hw : Safe lo V N P w (-f)) (hl : lo < q) (hq : q < V) :
    {t | Extreme (Unit v a f lo V P N) t w (p + q*t)}.Finite := by
  refine ((top_finite (p := p) (q := q) hP hN hv hw hq).union (top_finite (p := -p) (q := -q) hN hP (safe_neg hv)
    (safe_neg hw) (neg_lt_neg hl))).subset ?_
  rintro t (o | ⟨⟨_, m⟩, o⟩)
  · exact .inl o
  · refine .inr ⟨?_, fun e ⟨_, u⟩ => ?_⟩
    · rw [show -p + -q*t = -(p + q*t) by ring]
      exact ⟨_, m.mirror⟩
    · have r := u.mirror
      simp only [neg_neg] at r
      have := o ⟨_, r⟩
      linarith

/-- The end of the highest acceleration, for its peak `x` and its hold `h`. -/
private lemma highest_end {x h : ℝ} (ha : -N ≤ a ∧ a ≤ P) (hf : -N ≤ f ∧ f ≤ P) (hT : |f-a| ≤ T)
    (hx : x ≤ P) (h0 : 0 ≤ h) (sat : h = 0 ∨ x = P) (time : T + a + f = 2*x + h) :
    let u := v - a^2/2 + gain x h - f^2/2
    vel v (highest a f P T) T = u ∧
      (∫ s in (0)..T, vel v (highest a f P T) s) = area v a u f x (-f) h 0 0 := by
  intro u
  obtain ⟨l, r⟩ := abs_le.mp hT
  have hp : Phases a f P N T x (-f) h 0 0 := by
    refine ⟨?_, le_rfl, ?_, hx, by linarith [hf.1], h0, le_rfl, le_rfl, sat, .inl rfl, .inl rfl,
      by linarith⟩ <;> rcases sat with s | s <;> linarith [ha.2, hf.2]
  let B := |v| + |u| + a^2 + f^2 + |base v a + gain x h| + 1
  have b1 := abs_le.mp (show |v| ≤ |v| from le_rfl)
  have b2 := abs_le.mp (show |u| ≤ |u| from le_rfl)
  have b3 := le_abs_self (base v a + gain x h)
  have b4 := abs_nonneg v
  have b5 := abs_nonneg u
  have b6 := abs_nonneg (base v a + gain x h)
  have sq (y : ℝ) : -(y^2) ≤ y*|y| ∧ y*|y| ≤ y^2 := by
    rcases abs_cases y with ⟨q, -⟩ | ⟨q, -⟩ <;> rw [q] <;> constructor <;> nlinarith [sq_nonneg y]
  have s1 := sq a
  have s2 := sq (-f)
  have s3 : (-f)^2 = f^2 := by ring
  rw [s3] at s2
  have a2 := sq_nonneg a
  have f2 := sq_nonneg f
  have m := Phases.motion (V := B) (lo := -B) (v := v) (w := u) hp (by simp only [u, base, gain]; ring)
    (.inr (.inr (by simp only [B]; linarith)))
    ⟨ha.1, ha.2, by simp only [B]; linarith, by simp only [B]; linarith, by simp only [B]; linarith,
      by simp only [B]; linarith⟩
    ⟨by linarith [hf.2], by linarith [hf.1], by simp only [B]; linarith, by simp only [B]; linarith,
      by simp only [B]; linarith, by simp only [B]; linarith⟩
  have same : EqOn (profile a f P N T (2*x+h-a) 0) (highest a f P T) (Icc 0 T) := by
    intro s hs
    have le := lowest_le ha hf hT hs
    have e : 2*x+h-a-s = f+(T-s) := by linarith
    unfold lowest at le
    unfold profile
    rw [add_zero, max_eq_left (min_le_right 0 (2*x+h-a-s)), e, min_assoc]
    exact max_eq_right ((max_le_max le_rfl (le_max_right _ _)).trans le)
  have m' := congr m same
  exact ⟨m'.vel_end, m'.displacement⟩

private lemma speed_finite (hP : 0 < P) (ha : -N ≤ a ∧ a ≤ P) (hf : -N ≤ f ∧ f ≤ P) (c : ℝ) :
    {t | |f-a| ≤ t ∧ vel v (highest a f P t) t = c}.Finite := by
  refine (((finite_quadratic (a := 1) (b := 0) (c := v - a^2/2 - f^2/2 - c) one_ne_zero).image
    fun x => 2*x - a - f).union ((finite_quadratic (a := P) (b := P^2 + v - a^2/2 - f^2/2 - c) (c := 0)
      hP.ne').image fun h => h + 2*P - a - f)).subset ?_
  rintro t ⟨ht, e⟩
  rcases le_total (t + a + f) (2*P) with s | s
  · obtain ⟨q, -⟩ := highest_end (v := v) (x := (t+a+f)/2) (h := 0) ha hf ht (by linarith) le_rfl
      (.inl rfl) (by ring)
    refine .inl ⟨(t+a+f)/2, ?_, by ring⟩
    rw [e, gain] at q
    show _ = _
    linarith
  · obtain ⟨q, -⟩ := highest_end (v := v) (x := P) (h := t+a+f-2*P) ha hf ht le_rfl (by linarith)
      (.inr rfl) (by ring)
    refine .inr ⟨t+a+f-2*P, ?_, by ring⟩
    rw [e, gain] at q
    show _ = _
    linear_combination -(t+a+f-2*P)*q

private lemma way_finite (hP : 0 < P) (ha : -N ≤ a ∧ a ≤ P) (hf : -N ≤ f ∧ f ≤ P) (p q : ℝ) :
    {t | |f-a| ≤ t ∧ (∫ s in (0)..t, vel v (highest a f P t) s) = p + q*t}.Finite := by
  let b := base v a
  refine (((finite_quartic (a := -f) (b := 2*b - 2*q)
    (c := -b*(a+f) - a^3/6 + f^3/6 - p + q*(a+f)) (d := 0)).image fun x => 2*x - a - f).union
      ((finite_quadratic (a := P/2) (b := b + 3*P^2/2 - P*f - q)
        (c := 2*b*P + P^3 - b*f - P^2*f - b*a - a^3/6 + f^3/6 - p - q*(2*P - a - f))
        (half_pos hP).ne').image fun h => h + 2*P - a - f)).subset ?_
  rintro t ⟨ht, e⟩
  rcases le_total (t + a + f) (2*P) with s | s
  · obtain ⟨-, r⟩ := highest_end (v := v) (x := (t+a+f)/2) (h := 0) ha hf ht (by linarith) le_rfl
      (.inl rfl) (by ring)
    refine .inl ⟨(t+a+f)/2, ?_, by ring⟩
    rw [e] at r
    simp only [area, offset, base, gain] at r
    show _ = _
    simp only [b, base]
    linear_combination -(t+a+f)/2*r
  · obtain ⟨-, r⟩ := highest_end (v := v) (x := P) (h := t+a+f-2*P) ha hf ht le_rfl (by linarith)
      (.inr rfl) (by ring)
    refine .inr ⟨t+a+f-2*P, ?_, by ring⟩
    rw [e] at r
    simp only [area, offset, base, gain] at r
    show _ = _
    simp only [b, base]
    linear_combination -r

end Unit

/-! ### With any jerk limit -/

variable {L : Limits} {v0 a0 af w1 w2 T : ℝ} {d1 d2 : ℝ → ℝ}

/-- A motion of the duration `t` ends with the speed `w` and the acceleration `af` at the position `d`. -/
def Reach (L : Limits) (v0 a0 af t w d : ℝ) : Prop := ∃ g, Motion L d v0 a0 w af t g

/-- `w` is a valid end speed for the end acceleration `af`: `w` is within the speed limits, and so is the speed at which a
ramp at full jerk from acceleration zero to `af` begins that ends at `w`. How the axis could go on after the end does not
matter. A motion shorter than `|af| / j` can end at another speed. -/
def Target (L : Limits) (af w : ℝ) : Prop :=
  w ∈ Icc L.vMin L.vMax ∧ w - af * |af| / (2 * L.j) ∈ Icc L.vMin L.vMax

/-- The acceleration with a single peak: up at full jerk, held at the limit if it gets there, and down at full jerk. -/
def crest (L : Limits) (a0 af t s : ℝ) : ℝ := min L.aMax (min (a0 + L.j*s) (af + L.j*(t - s)))

/-- The acceleration with a single peak downwards. -/
def trough (L : Limits) (a0 af t s : ℝ) : ℝ := max L.aMin (max (a0 - L.j*s) (af - L.j*(t - s)))

/-- The motions of the list, by their durations. -/
def listed (L : Limits) (v0 a0 af w1 w2 : ℝ) (d1 d2 : ℝ → ℝ) : Set ℝ :=
  {t | Listed (Reach L v0 a0 af) w1 w2 d1 d2 (|af - a0| / L.j)
    (fun t => vel v0 (crest L a0 af t) t) (fun t => ∫ s in (0)..t, vel v0 (crest L a0 af t) s)
    (fun t => vel v0 (trough L a0 af t) t) (fun t => ∫ s in (0)..t, vel v0 (trough L a0 af t) s) t}

private abbrev UnitOf (L : Limits) (v0 a0 af : ℝ) : ℝ → ℝ → ℝ → Prop :=
  Unit (v0/L.j) (a0/L.j) (af/L.j) (L.vMin/L.j) (L.vMax/L.j) (L.aMax/L.j) (-L.aMin/L.j)

private lemma reach_iff {t w d : ℝ} : Reach L v0 a0 af t w d ↔ UnitOf L v0 a0 af t (w/L.j) (d/L.j) :=
  ⟨fun ⟨_, m⟩ => ⟨_, unit_of_motion m⟩, fun ⟨_, m⟩ => ⟨_, motion_of_unit m⟩⟩

private lemma extreme_iff {t w d : ℝ} :
    Extreme (Reach L v0 a0 af) t w d ↔ Extreme (UnitOf L v0 a0 af) t (w/L.j) (d/L.j) := by
  have hj := L.j_pos
  have up (e : ℝ) : e = e*L.j/L.j := by field_simp
  refine or_congr (and_congr reach_iff ⟨fun h e he => ?_, fun h e he => ?_⟩)
    (and_congr reach_iff ⟨fun h e he => ?_, fun h e he => ?_⟩)
  · rw [le_div_iff₀ hj]
    exact h (reach_iff.mpr (up e ▸ he))
  · exact (div_le_div_iff_of_pos_right hj).mp (h (reach_iff.mp he))
  · rw [div_le_iff₀ hj]
    exact h (reach_iff.mpr (up e ▸ he))
  · exact (div_le_div_iff_of_pos_right hj).mp (h (reach_iff.mp he))

private lemma times_eq : times (Reach L v0 a0 af) w1 w2 d1 d2 =
    times (UnitOf L v0 a0 af) (w1/L.j) (w2/L.j) (fun t => d1 t/L.j) (fun t => d2 t/L.j) := by
  have hj := L.j_pos
  ext t
  constructor
  · rintro ⟨w, hw, d, hd, k⟩
    have le {x y : ℝ} (h : x ≤ y) : x/L.j ≤ y/L.j := div_le_div_of_nonneg_right h hj.le
    exact ⟨w/L.j, ⟨le hw.1, le hw.2⟩, d/L.j, ⟨le hd.1, le hd.2⟩, reach_iff.mp k⟩
  · rintro ⟨w, hw, d, hd, k⟩
    refine ⟨w*L.j, ⟨(div_le_iff₀ hj).mp hw.1, (le_div_iff₀ hj).mp hw.2⟩, d*L.j,
      ⟨(div_le_iff₀ hj).mp hd.1, (le_div_iff₀ hj).mp hd.2⟩, reach_iff.mpr ?_⟩
    rwa [mul_div_cancel_right₀ _ hj.ne', mul_div_cancel_right₀ _ hj.ne']

private lemma vel_scaled {u : ℝ → ℝ} (x : ℝ) :
    vel v0 (fun s => L.j * u s) x = L.j * vel (v0/L.j) u x := by
  have := L.j_pos.ne'
  unfold vel velocity
  rw [intervalIntegral.integral_const_mul]
  field_simp

private lemma crest_eq (t : ℝ) :
    crest L a0 af t = fun s => L.j * highest (a0/L.j) (af/L.j) (L.aMax/L.j) t s := by
  have hj := L.j_pos
  ext s
  unfold crest highest
  rw [mul_min_of_nonneg _ _ hj.le, mul_min_of_nonneg _ _ hj.le]
  congr 1
  · field_simp
  · congr 1 <;> field_simp

private lemma trough_eq (t : ℝ) :
    trough L a0 af t = fun s => L.j * lowest (a0/L.j) (af/L.j) (-L.aMin/L.j) t s := by
  have hj := L.j_pos
  ext s
  unfold trough lowest
  rw [mul_max_of_nonneg _ _ hj.le, mul_max_of_nonneg _ _ hj.le]
  congr 1
  · field_simp
  · congr 1 <;> field_simp

private lemma scaled_iff {x y : ℝ} : L.j * x = y ↔ x = y/L.j := by
  rw [eq_div_iff L.j_pos.ne', mul_comm]

private lemma start_eq : |af - a0| / L.j = |af/L.j - a0/L.j| := by
  rw [← sub_div, abs_div, abs_of_pos L.j_pos]

/-- **Only the motion with the single peak ends as fast as it does,** and none ends faster. -/
theorem crest_unique {d w t : ℝ} {g : ℝ → ℝ} (m : Motion L d v0 a0 w af t g) :
    w ≤ vel v0 (crest L a0 af t) t ∧
      (w = vel v0 (crest L a0 af t) t → EqOn g (crest L a0 af t) (Icc 0 t)) := by
  have hj := L.j_pos
  have u := unit_of_motion m
  rw [crest_eq, vel_scaled]
  refine ⟨(div_le_iff₀' hj).mp (low_le u).2, fun e s hs => ?_⟩
  have q := highest_unique u (by rw [e, mul_div_cancel_left₀ _ hj.ne']) hs
  simp only at q
  show g s = L.j * _
  rw [← q, mul_div_cancel₀ _ hj.ne']

/-- **Only the motion with the single peak downwards ends as slow as it does,** and none ends slower. -/
theorem trough_unique {d w t : ℝ} {g : ℝ → ℝ} (m : Motion L d v0 a0 w af t g) :
    vel v0 (trough L a0 af t) t ≤ w ∧
      (w = vel v0 (trough L a0 af t) t → EqOn g (trough L a0 af t) (Icc 0 t)) := by
  have hj := L.j_pos
  have u := unit_of_motion m
  rw [trough_eq, vel_scaled]
  refine ⟨(le_div_iff₀' hj).mp (low_le u).1, fun e s hs => ?_⟩
  have q := highest_unique u.mirror (by rw [e, mul_div_cancel_left₀ _ hj.ne', vel_lowest, neg_neg]) hs
  simp only at q
  show g s = L.j * _
  rw [lowest_eq, ← q, neg_neg, mul_div_cancel₀ _ hj.ne']

/-- **If any motion ends in the window, there is a least time.** -/
theorem exists_least (c1 : Continuous d1) (c2 : Continuous d2)
    (ne : (times (Reach L v0 a0 af) w1 w2 d1 d2).Nonempty) :
    ∃ t, IsLeast (times (Reach L v0 a0 af) w1 w2 d1 d2) t := by
  refine least_of_closed (B := max |L.vMin| |L.vMax|) ?_ (fun ⟨_, m⟩ => m.time_nonneg)
    (fun ⟨_, m⟩ => abs_way m) c1 c2 ne
  have c := (Recovery.closed_motions L.reverse v0 (-a0)).preimage
    (by fun_prop : Continuous fun p : ℝ × ℝ × ℝ => (p.1, p.2.2, p.2.1, -af))
  refine (congrArg IsClosed (Set.ext fun p => ?_)).mpr c
  exact (Set.ext_iff.mp (Recovery.durations_reverse L p.2.2 v0 a0 p.2.1 af) p.1).symm

section
variable (h : Within L v0 a0) (haf : af ∈ Icc L.aMin L.aMax) (h1 : Target L af w1) (h2 : Target L af w2)
include h haf h1 h2

/-- **At the least time a motion of the list ends in the window.** -/
theorem least_listed (c1 : Continuous d1) (c2 : Continuous d2) (le : ∀ t, d1 t ≤ d2 t)
    (least : IsLeast (times (Reach L v0 a0 af) w1 w2 d1 d2) T) : T ∈ listed L v0 a0 af w1 w2 d1 d2 := by
  have hj := L.j_pos
  rw [times_eq] at least
  have entry {h g : ℝ → ℝ} (e : Entry (UnitOf L v0 a0 af) (w1/L.j) (w2/L.j) (fun t => d1 t/L.j)
      (fun t => d2 t/L.j) |af/L.j - a0/L.j| h g T) :
      Entry (Reach L v0 a0 af) w1 w2 d1 d2 (|af - a0|/L.j) (fun t => L.j * h t) (fun t => L.j * g t) T := by
    obtain ⟨k, hh, hg, o⟩ := e
    refine ⟨reach_iff.mpr ?_, ⟨(div_le_iff₀' hj).mp hh.1, (le_div_iff₀' hj).mp hh.2⟩,
      ⟨(div_le_iff₀' hj).mp hg.1, (le_div_iff₀' hj).mp hg.2⟩, ?_⟩
    · rwa [mul_div_cancel_left₀ _ hj.ne', mul_div_cancel_left₀ _ hj.ne']
    · rw [start_eq]
      simp only [eq_div_iff hj.ne'] at o
      simpa only [mul_comm L.j] using o
  have l := unit_listed (safe_of_within h) (safe_of_target haf h1.1 h1.2) (safe_of_target haf h2.1 h2.2)
    (c1.div_const _) (c2.div_const _) (fun t => div_le_div_of_nonneg_right (le t) hj.le) least
  show Listed _ _ _ _ _ _ _ _ _ _ _
  simp only [crest_eq, trough_eq, vel_scaled, intervalIntegral.integral_const_mul]
  exact l.imp extreme_iff.mpr (Or.imp extreme_iff.mpr (Or.imp entry entry))

/-- **A search over the list finds the shortest motion:** the least time of the list is the least time of all motions
that end in the window. -/
theorem search (hw : w1 ≤ w2) (c1 : Continuous d1) (c2 : Continuous d2) (le : ∀ t, d1 t ≤ d2 t) :
    IsLeast (listed L v0 a0 af w1 w2 d1 d2) T ↔ IsLeast (times (Reach L v0 a0 af) w1 w2 d1 d2) T :=
  isLeast_iff (fun t l => Listed.mem hw (le t) l) (exists_least c1 c2)
    fun _ ht => least_listed h haf h1 h2 c1 c2 le ht

/-- **The list is finite,** if each position bound is always on one of finitely many lines `p + q t` with `q` strictly
between the speed limits. -/
theorem listed_finite {R : Finset (ℝ × ℝ)} (hR : ∀ l ∈ R, l.2 ∈ Ioo L.vMin L.vMax)
    (r1 : ∀ t, ∃ l ∈ R, d1 t = l.1 + l.2*t) (r2 : ∀ t, ∃ l ∈ R, d2 t = l.1 + l.2*t) :
    (listed L v0 a0 af w1 w2 d1 d2).Finite := by
  have hj := L.j_pos
  have hP : 0 < L.aMax/L.j := div_pos L.aMax_pos hj
  have hN : 0 < -L.aMin/L.j := div_pos (neg_pos.mpr L.aMin_neg) hj
  have hv := safe_of_within h
  have hw := safe_of_target haf h1.1 h1.2
  have ha := And.intro hv.1 hv.2.1
  have hf : -(-L.aMin/L.j) ≤ af/L.j ∧ af/L.j ≤ L.aMax/L.j := ⟨by linarith [hw.2.1], by linarith [hw.1]⟩
  have ha' : -(L.aMax/L.j) ≤ -(a0/L.j) ∧ -(a0/L.j) ≤ -L.aMin/L.j := ⟨by linarith [ha.2], by linarith [ha.1]⟩
  have hf' : -(L.aMax/L.j) ≤ -(af/L.j) ∧ -(af/L.j) ≤ -L.aMin/L.j := ⟨by linarith [hf.2], by linarith [hf.1]⟩
  have line (l : ℝ × ℝ) (t : ℝ) : (l.1 + l.2*t)/L.j = l.1/L.j + l.2/L.j*t := by ring
  have mirrored {t : ℝ} : |af/L.j - a0/L.j| = |-(af/L.j) - -(a0/L.j)| := by
    rw [neg_sub_neg, abs_sub_comm]
  have corner {w : ℝ} (hw : Target L af w) (l) (hl : l ∈ R) :
      {t | Extreme (Reach L v0 a0 af) t w (l.1 + l.2*t)}.Finite := by
    simp only [extreme_iff, line]
    exact extreme_finite hP hN hv (safe_of_target haf hw.1 hw.2)
      (div_lt_div_of_pos_right (hR l hl).1 hj) (div_lt_div_of_pos_right (hR l hl).2 hj)
  refine finite_of r1 r2 (fun ⟨_, m⟩ => ?_) (corner h2) (corner h1) (fun w => ?_) (fun w => ?_)
    (fun l _ => ?_) (fun l _ => ?_)
  · rw [start_eq]
    exact (unit_of_motion m).domain.1
  · simp only [crest_eq, vel_scaled, start_eq, scaled_iff]
    exact speed_finite hP ha hf _
  · simp only [trough_eq, vel_scaled, start_eq, scaled_iff, vel_lowest, neg_eq_iff_eq_neg]
    rw [mirrored (t := 0)]
    exact speed_finite hN ha' hf' _
  · simp only [crest_eq, vel_scaled, intervalIntegral.integral_const_mul, start_eq,
      scaled_iff, line]
    exact way_finite hP ha hf _ _
  · simp only [trough_eq, vel_scaled, intervalIntegral.integral_const_mul, start_eq,
      scaled_iff, line, way_lowest, neg_eq_iff_eq_neg, neg_add, ← neg_mul]
    rw [mirrored (t := 0)]
    exact way_finite hN ha' hf' _ _

end

end Jerk

/-! ### Without a jerk limit -/

namespace Plain

open MeasureTheory intervalIntegral Ramp
open private finite_quadratic from Trajectories.DirectionalRoots

variable {L : Limits} {v w w1 w2 t T : ℝ} {d1 d2 : ℝ → ℝ}

/-- A motion of the duration `t` from the speed `v` ends with the speed `w` at the position `d`. -/
def Reach (L : Limits) (v t w d : ℝ) : Prop := ∃ x, Moves L d v w t x

/-- The motions of the list, by their durations. Those with one parameter have the speed `v + up s`, or `v - down s`. -/
def listed (L : Limits) (v w1 w2 : ℝ) (d1 d2 : ℝ → ℝ) : Set ℝ :=
  {t | Listed (Reach L v) w1 w2 d1 d2 0 (fun t => v + L.up*t) (fun t => v*t + L.up*t^2/2)
    (fun t => v - L.down*t) (fun t => v*t - L.down*t^2/2) t}

private lemma mirror_iff {d : ℝ} : Reach L.mirror (-v) t (-w) (-d) ↔ Reach L v t w d :=
  Set.ext_iff.mp (durations_mirror L d v w) t

/-- **Only the motion at the full rate ends as fast as it does,** and none ends faster. -/
theorem rise_unique {d : ℝ} {x : ℝ → ℝ} (m : Moves L d v w T x) :
    w ≤ v + L.up*T ∧ (w = v + L.up*T → EqOn x (fun s => v + L.up*s) (Icc 0 T)) := by
  have T0 := m.time_nonneg
  have r := (m.rate 0 T le_rfl T0 le_rfl).2
  rw [m.start, m.finish] at r
  refine ⟨by linarith, fun e s hs => ?_⟩
  have a := (m.rate 0 s le_rfl hs.1 hs.2).2
  have b := (m.rate s T hs.1 hs.2 le_rfl).2
  rw [m.start] at a
  rw [m.finish] at b
  show x s = v + L.up*s
  linarith

/-- **Only the motion that falls at the full rate ends as slow as it does,** and none ends slower. -/
theorem fall_unique {d : ℝ} {x : ℝ → ℝ} (m : Moves L d v w T x) :
    v - L.down*T ≤ w ∧ (w = v - L.down*T → EqOn x (fun s => v - L.down*s) (Icc 0 T)) := by
  obtain ⟨le, eq⟩ := rise_unique m.mirror
  simp only [Limits.mirror] at le eq
  refine ⟨by linarith, fun e s hs => ?_⟩
  have := eq (by linarith) hs
  simp only at this ⊢
  linarith

private lemma rise_way (v u T : ℝ) : (∫ s in (0)..T, (v + u*s)) = v*T + u*T^2/2 := by
  rw [integral_add intervalIntegrable_const ((by fun_prop : Continuous fun s : ℝ => u*s).intervalIntegrable _ _),
    intervalIntegral.integral_const, intervalIntegral.integral_const_mul, integral_id, smul_eq_mul]
  ring

private lemma way_eq {d : ℝ} (k : Reach L v T (v + L.up*T) d) : d = v*T + L.up*T^2/2 := by
  obtain ⟨x, m⟩ := k
  rw [← m.total, ← rise_way, integral_congr (uIcc_of_le m.time_nonneg ▸ (rise_unique m).2 rfl)]

private lemma way_eq' {d : ℝ} (k : Reach L v T (v - L.down*T) d) : d = v*T - L.down*T^2/2 := by
  have k' := mirror_iff.mpr k
  rw [show -(v - L.down*T) = -v + L.mirror.up*T by simp only [Limits.mirror]; ring] at k'
  have := way_eq k'
  simp only [Limits.mirror] at this
  linarith

private lemma rise_reached (hv : v ∈ Icc L.lo L.hi) (hw : v + L.up*t ∈ Icc L.lo L.hi) (t0 : 0 ≤ t) :
    Reach L v t (v + L.up*t) (v*t + L.up*t^2/2) := by
  have u := L.up_pos
  have d := L.down_pos
  refine ⟨fun s => v + L.up*s, t0, by simp, rfl, fun s hs => ⟨?_, ?_⟩, fun r s _ h _ => ⟨?_, ?_⟩, rise_way v _ t⟩
  · have := mul_nonneg u.le hs.1
    linarith [hv.1]
  · have := mul_le_mul_of_nonneg_left hs.2 u.le
    linarith [hw.2]
  · have := mul_nonneg u.le (sub_nonneg.mpr h)
    have := mul_nonneg d.le (sub_nonneg.mpr h)
    show _ ≤ v + L.up*s - (v + L.up*r)
    linarith
  · show v + L.up*s - (v + L.up*r) ≤ _
    linarith

private lemma fall_reached (hv : v ∈ Icc L.lo L.hi) (hw : v - L.down*t ∈ Icc L.lo L.hi) (t0 : 0 ≤ t) :
    Reach L v t (v - L.down*t) (v*t - L.down*t^2/2) := by
  have e : -(v - L.down*t) = -v + L.mirror.up*t := by simp only [Limits.mirror]; ring
  have k := rise_reached (L := L.mirror) (v := -v) (t := t) ⟨neg_le_neg hv.2, neg_le_neg hv.1⟩
    (e ▸ ⟨neg_le_neg hw.2, neg_le_neg hw.1⟩) t0
  rw [← e, show -v*t + L.mirror.up*t^2/2 = -(v*t - L.down*t^2/2) by simp only [Limits.mirror]; ring] at k
  exact mirror_iff.mp k

private lemma least_le_most (hv : v ∈ Icc L.lo L.hi) (hw : w ∈ Icc L.lo L.hi) (hT : tMin L v w ≤ T) :
    least L v w T ≤ most L v w T := by
  obtain ⟨a, b⟩ := tMin_le_iff.mp hT
  have u := L.up_pos
  have d := L.down_pos
  have T0 : 0 ≤ T := by
    by_contra n
    have := mul_neg_of_pos_of_neg u (not_le.mp n)
    have := mul_neg_of_pos_of_neg d (not_le.mp n)
    linarith
  have lower_continuous : Continuous (lower L v w T) := by unfold lower; fun_prop
  rw [← integral_upper hv.2 hw.2 hT, ← integral_lower hv.1 hw.1 hT]
  refine integral_mono_on T0 (lower_continuous.intervalIntegrable _ _)
    (continuous_upper.intervalIntegrable _ _) fun s hs => ?_
  have h1 := mul_nonneg u.le hs.1
  have h2 := mul_nonneg d.le hs.1
  have h3 := mul_nonneg u.le (sub_nonneg.mpr hs.2)
  have h4 := mul_nonneg d.le (sub_nonneg.mpr hs.2)
  refine max_le (le_min ?_ (le_min ?_ ?_)) (max_le (le_min ?_ (le_min ?_ ?_)) (le_min ?_ (le_min ?_ ?_)))
    <;> linarith [hv.1, hv.2, hw.1, hw.2, L.lo_neg, L.hi_pos]

private lemma ahead {d w' : ℝ} (hv : v ∈ Icc L.lo L.hi) (hw : w' ∈ Icc L.lo L.hi) (k : Reach L v T w d)
    (le : w ≤ w') (hi : w' ≤ v + L.up*T) : ∃ e, d ≤ e ∧ Reach L v T w' e := by
  obtain ⟨x, m⟩ := k
  have T0 := m.time_nonneg
  obtain ⟨a, b⟩ := tMin_le_iff.mp m.tMin_le
  have hT : tMin L v w' ≤ T := tMin_le_iff.mpr ⟨by linarith, by linarith⟩
  have w0 : w ∈ Icc L.lo L.hi := m.finish ▸ m.bound T ⟨T0, le_rfl⟩
  refine ⟨_, ?_, (exists_moves_iff hv hw).mpr ⟨hT, least_le_most hv hw hT, le_rfl⟩⟩
  refine m.le_most.trans ?_
  rw [← integral_upper hv.2 hw.2 hT, ← integral_upper hv.2 w0.2 m.tMin_le]
  exact integral_mono_on T0 (continuous_upper.intervalIntegrable _ _)
    (continuous_upper.intervalIntegrable _ _) fun s _ =>
      min_le_min le_rfl (min_le_min le_rfl (add_le_add_left le _))

private lemma behind {d w' : ℝ} (hv : v ∈ Icc L.lo L.hi) (hw : w' ∈ Icc L.lo L.hi) (k : Reach L v T w d)
    (le : w' ≤ w) (lo : v - L.down*T ≤ w') : ∃ e, e ≤ d ∧ Reach L v T w' e := by
  obtain ⟨e, he, k'⟩ := ahead (L := L.mirror) (w' := -w') ⟨neg_le_neg hv.2, neg_le_neg hv.1⟩
    ⟨neg_le_neg hw.2, neg_le_neg hw.1⟩ (mirror_iff.mpr k) (neg_le_neg le)
    (by simp only [Limits.mirror]; linarith)
  exact ⟨-e, by linarith, mirror_iff.mp (by rwa [neg_neg])⟩

private lemma most_continuous (L : Limits) (v : ℝ) : Continuous fun q : ℝ × ℝ => most L v q.1 q.2 := by
  unfold most area peak
  fun_prop

private lemma least_continuous (L : Limits) (v : ℝ) : Continuous fun q : ℝ × ℝ => least L v q.1 q.2 := by
  unfold least
  exact ((most_continuous L.mirror (-v)).comp (by fun_prop : Continuous fun q : ℝ × ℝ => (-q.1, q.2))).neg

private lemma near {d η : ℝ} (hv : v ∈ Icc L.lo L.hi) (hw : w ∈ Icc L.lo L.hi) (k : Reach L v T w d)
    (l : v - L.down*T < w) (r : w < v + L.up*T) (pos : 0 < η) :
    ∀ᶠ t in 𝓝[<] T, ∃ e, |e - d| < η ∧ Reach L v t w e := by
  obtain ⟨-, a, b⟩ := (exists_moves_iff hv hw).mp k
  have c1 : Continuous fun t => most L v w t :=
    (most_continuous L v).comp (by fun_prop : Continuous fun t : ℝ => (w, t))
  have c2 : Continuous fun t => least L v w t :=
    (least_continuous L v).comp (by fun_prop : Continuous fun t : ℝ => (w, t))
  have c : Continuous fun t => |max (least L v w t) (min (most L v w t) d) - d| :=
    ((c2.max (c1.min continuous_const)).sub continuous_const).abs
  have small := c.continuousAt.eventually (gt_mem_nhds
    (show |max (least L v w T) (min (most L v w T) d) - d| < η by
      rwa [min_eq_right b, max_eq_right a, sub_self, abs_zero]))
  have e1 := (by fun_prop : Continuous fun t => v - L.down*t).continuousAt.eventually (gt_mem_nhds l)
  have e2 := (by fun_prop : Continuous fun t => v + L.up*t).continuousAt.eventually (lt_mem_nhds r)
  refine ((small.and (e1.and e2)).filter_mono nhdsWithin_le_nhds).mono fun t ⟨s, x, y⟩ => ⟨_, s, ?_⟩
  have hT : tMin L v w ≤ t := tMin_le_iff.mpr ⟨by linarith, by linarith⟩
  exact (exists_moves_iff hv hw).mpr
    ⟨hT, le_max_left _ _, max_le (least_le_most hv hw hT) (min_le_left _ _)⟩

private lemma between (h1 : w1 ∈ Icc L.lo L.hi) (h2 : w2 ∈ Icc L.lo L.hi) (hw : w ∈ Icc w1 w2) :
    w ∈ Icc L.lo L.hi := ⟨h1.1.trans hw.1, hw.2.trans h2.2⟩

private lemma ends (hv : v ∈ Icc L.lo L.hi) (h1 : w1 ∈ Icc L.lo L.hi) (h2 : w2 ∈ Icc L.lo L.hi) :
    Ends (Reach L v) T (v - L.down*T) (v + L.up*T) w1 w2 where
  mix := fun x0 x1 ⟨_, m⟩ ⟨_, n⟩ => ⟨_, m.mix n (sub_nonneg.mpr x1) x0 (by ring)⟩
  range := fun ⟨_, m⟩ => by
    obtain ⟨a, b⟩ := tMin_le_iff.mp m.tMin_le
    exact ⟨by linarith, by linarith⟩
  ahead := fun k l le hi r => ahead hv (between h1 h2 ⟨l.trans le, r⟩) k le hi
  behind := fun k r le lo l => behind hv (between h1 h2 ⟨l, le.trans r⟩) k le lo
  near := fun k hw i pos => near hv (between h1 h2 hw) k i.1 i.2 pos

/-- **If any motion ends in the window, there is a least time.** -/
theorem exists_least (hv : v ∈ Icc L.lo L.hi) (c1 : Continuous d1) (c2 : Continuous d2)
    (ne : (times (Reach L v) w1 w2 d1 d2).Nonempty) : ∃ t, IsLeast (times (Reach L v) w1 w2 d1 d2) t := by
  refine least_of_closed (B := max |L.lo| |L.hi|) ?_ (fun ⟨_, m⟩ => m.time_nonneg) (fun ⟨_, m⟩ => ?_) c1 c2 ne
  · have e : {p : ℝ × ℝ × ℝ | Reach L v p.1 p.2.1 p.2.2} = {p | L.lo ≤ p.2.1} ∩ {p | p.2.1 ≤ L.hi} ∩
        ({p | p.2.1 - v ≤ L.up*p.1} ∩ {p | v - p.2.1 ≤ L.down*p.1} ∩
          ({p | least L v p.2.1 p.1 ≤ p.2.2} ∩ {p | p.2.2 ≤ most L v p.2.1 p.1})) := by
      ext p
      constructor
      · intro k
        have hw : p.2.1 ∈ Icc L.lo L.hi := by
          obtain ⟨_, m⟩ := k
          exact m.finish ▸ m.bound _ ⟨m.time_nonneg, le_rfl⟩
        obtain ⟨a, b, c⟩ := (exists_moves_iff hv hw).mp k
        exact ⟨hw, tMin_le_iff.mp a, b, c⟩
      · rintro ⟨hw, a, b, c⟩
        exact (exists_moves_iff hv hw).mpr ⟨tMin_le_iff.mpr a, b, c⟩
    have c : Continuous fun p : ℝ × ℝ × ℝ => (p.2.1, p.1) := by fun_prop
    rw [e]
    exact ((isClosed_le (by fun_prop) (by fun_prop)).inter (isClosed_le (by fun_prop) (by fun_prop))).inter
      (((isClosed_le (by fun_prop) (by fun_prop)).inter (isClosed_le (by fun_prop) (by fun_prop))).inter
        ((isClosed_le ((least_continuous L v).comp c) (by fun_prop)).inter
          (isClosed_le (by fun_prop) ((most_continuous L v).comp c))))
  · have T0 := m.time_nonneg
    rw [← m.total, ← Real.norm_eq_abs]
    refine (intervalIntegral.norm_integral_le_of_norm_le_const (C := max |L.lo| |L.hi|)
      fun s hs => ?_).trans_eq (by rw [sub_zero, abs_of_nonneg T0])
    rw [uIoc_of_le T0] at hs
    have b := m.bound s (Ioc_subset_Icc_self hs)
    exact abs_le_max_abs_abs b.1 b.2

section
variable (hv : v ∈ Icc L.lo L.hi) (h1 : w1 ∈ Icc L.lo L.hi) (h2 : w2 ∈ Icc L.lo L.hi)
include hv h1 h2

/-- **At the least time a motion of the list ends in the window.** -/
theorem least_listed (c1 : Continuous d1) (c2 : Continuous d2) (le : ∀ t, d1 t ≤ d2 t)
    (least : IsLeast (times (Reach L v) w1 w2 d1 d2) T) : T ∈ listed L v w1 w2 d1 d2 := by
  have T0 : 0 ≤ T := by
    obtain ⟨_, _, _, _, _, m⟩ := least.1
    exact m.time_nonneg
  have before {k : ℝ → Prop} (ne : T ≠ 0) (h : ∀ t, 0 ≤ t → k t) : ∀ᶠ t in 𝓝[<] T, k t :=
    ((lt_mem_nhds (T0.lt_of_ne' ne)).filter_mono nhdsWithin_le_nhds).mono fun t ht => h t (le_of_lt ht)
  rcases corner_or_end (ends hv h1 h2) c1.continuousAt c2.continuousAt le least with
    o | o | ⟨hh, d, hd, k⟩ | ⟨hh, d, hd, k⟩
  · exact .inl o
  · exact .inr (.inl o)
  · obtain rfl := way_eq k
    exact .inr (.inr (.inl (on_edge (by fun_prop) (by fun_prop) c1.continuousAt c2.continuousAt
      (fun ne => before ne fun t ht hw => rise_reached hv (between h1 h2 hw) ht) least k hh hd)))
  · obtain rfl := way_eq' k
    exact .inr (.inr (.inr (on_edge (by fun_prop) (by fun_prop) c1.continuousAt c2.continuousAt
      (fun ne => before ne fun t ht hw => fall_reached hv (between h1 h2 hw) ht) least k hh hd)))

/-- **A search over the list finds the shortest motion:** the least time of the list is the least time of all motions
that end in the window. -/
theorem search (hw : w1 ≤ w2) (c1 : Continuous d1) (c2 : Continuous d2) (le : ∀ t, d1 t ≤ d2 t) :
    IsLeast (listed L v w1 w2 d1 d2) T ↔ IsLeast (times (Reach L v) w1 w2 d1 d2) T :=
  isLeast_iff (fun t l => Listed.mem hw (le t) l) (exists_least hv c1 c2)
    fun _ ht => least_listed hv h1 h2 c1 c2 le ht

omit h1 h2 in
private lemma top_finite {p q : ℝ} (hw : w ∈ Icc L.lo L.hi) (hq : q < L.hi) :
    {t | IsGreatest {e | Reach L v t w e} (p + q*t)}.Finite := by
  have u := L.up_pos
  have d := L.down_pos
  let k := L.up*L.down/(L.up + L.down)
  let m := (L.down*v + L.up*w)/(L.up + L.down)
  have lead : k - k^2/(2*L.up) - k^2/(2*L.down) ≠ 0 := by
    have : k - k^2/(2*L.up) - k^2/(2*L.down) = k/2 := by
      simp only [k]
      field_simp
      ring
    rw [this]
    positivity
  refine ((finite_quadratic (b := m - (m-v)*k/L.up - (m-w)*k/L.down - q)
    (c := -(m-v)^2/(2*L.up) - (m-w)^2/(2*L.down) - p) lead).union (finite_singleton
      ((p + (L.hi-v)^2/(2*L.up) + (L.hi-w)^2/(2*L.down))/(L.hi - q)))).subset ?_
  intro t ht
  have e : p + q*t = most L v w t := by
    obtain ⟨a, b, c⟩ := (exists_moves_iff hv hw).mp ht.1
    exact le_antisymm c (ht.2 ((exists_moves_iff hv hw).mpr ⟨a, least_le_most hv hw a, le_rfl⟩))
  have pk : peak L v w t = m + k*t := by simp only [peak, m, k]; ring
  unfold most at e
  rw [pk] at e
  rcases le_total L.hi (m + k*t) with s | s
  · rw [min_eq_left s, area] at e
    refine .inr ?_
    rw [mem_singleton_iff, eq_div_iff (sub_pos.mpr hq).ne']
    linarith
  · rw [min_eq_right s, area] at e
    refine .inl ?_
    show _ = _
    linear_combination -e

/-- **The list is finite,** if each position bound is always on one of finitely many lines `p + q t` with `q` strictly
between the speed limits. -/
theorem listed_finite {R : Finset (ℝ × ℝ)} (hR : ∀ l ∈ R, l.2 ∈ Ioo L.lo L.hi)
    (r1 : ∀ t, ∃ l ∈ R, d1 t = l.1 + l.2*t) (r2 : ∀ t, ∃ l ∈ R, d2 t = l.1 + l.2*t) :
    (listed L v w1 w2 d1 d2).Finite := by
  have u := L.up_pos
  have d := L.down_pos
  have corner {w : ℝ} (hw : w ∈ Icc L.lo L.hi) (l) (hl : l ∈ R) :
      {t | Extreme (Reach L v) t w (l.1 + l.2*t)}.Finite := by
    refine ((top_finite (p := l.1) hv hw (hR l hl).2).union (top_finite (L := L.mirror) (p := -l.1) (q := -l.2)
      ⟨neg_le_neg hv.2, neg_le_neg hv.1⟩ ⟨neg_le_neg hw.2, neg_le_neg hw.1⟩
      (neg_lt_neg (hR l hl).1))).subset ?_
    rintro t (o | ⟨k, o⟩)
    · exact .inl o
    · refine .inr ⟨?_, fun e he => ?_⟩
      · rw [show -l.1 + -l.2*t = -(l.1 + l.2*t) by ring]
        exact mirror_iff.mpr k
      · have := o (mirror_iff.mp (show Reach L.mirror (-v) t (-w) (- -e) by rwa [neg_neg]))
        linarith
  refine finite_of r1 r2 (fun ⟨_, m⟩ => m.time_nonneg) (corner h2) (corner h1) (fun w => ?_) (fun w => ?_)
    (fun l _ => ?_) (fun l _ => ?_)
  · refine (finite_singleton ((w - v)/L.up)).subset fun t ⟨_, e⟩ => ?_
    rw [mem_singleton_iff, eq_div_iff u.ne']
    linarith
  · refine (finite_singleton ((v - w)/L.down)).subset fun t ⟨_, e⟩ => ?_
    rw [mem_singleton_iff, eq_div_iff d.ne']
    linarith
  · refine (finite_quadratic (a := L.up/2) (b := v - l.2) (c := -l.1) (by positivity)).subset
      fun t ⟨_, e⟩ => ?_
    show _ = _
    linear_combination e
  · refine (finite_quadratic (a := -L.down/2) (b := v - l.2) (c := -l.1)
      (div_ne_zero (neg_ne_zero.mpr d.ne') two_ne_zero)).subset fun t ⟨_, e⟩ => ?_
    show _ = _
    linear_combination e

end

/-- **`w1` and `w2` have to keep the limits:** from rest over the distance 100, at a speed limit and a rate of 1, the
least time to a speed from 9/10 to 11/10 is 100 1/2, and no motion of the list has it. It ends at the speed 1. -/
theorem not_uncut :
    let L := Limits.symmetric 1 1 one_pos one_pos
    IsLeast (times (Reach L 0) (9/10) (11/10) (fun _ => 100) (fun _ => 100)) (201/2) ∧
      (201/2 : ℝ) ∉ listed L 0 (9/10) (11/10) (fun _ => 100) (fun _ => 100) := by
  intro L
  have v0 : (0 : ℝ) ∈ Icc L.lo L.hi := ⟨by norm_num [L, Limits.symmetric], by norm_num [L, Limits.symmetric]⟩
  have most_le {w T : ℝ} : most L 0 w T ≤ min 1 (peak L 0 w T) * T - min 1 (peak L 0 w T)^2/2
      - (min 1 (peak L 0 w T) - w)^2/2 := by
    simp only [most, area, L, Limits.symmetric]
    exact le_of_eq (by ring)
  refine ⟨⟨⟨1, by norm_num, 100, by simp, ?_⟩, ?_⟩, ?_⟩
  · refine (exists_moves_iff v0 ⟨by norm_num [L, Limits.symmetric], by norm_num [L, Limits.symmetric]⟩).mpr
      ⟨tMin_le_iff.mpr ⟨by norm_num [L, Limits.symmetric], by norm_num [L, Limits.symmetric]⟩, ?_, ?_⟩
    · norm_num [least, most, area, peak, L, Limits.symmetric, Limits.mirror]
    · norm_num [most, area, peak, L, Limits.symmetric]
  · rintro T ⟨w, -, d, hd, x, m⟩
    have T0 := m.time_nonneg
    have b := m.le_most.trans most_le
    have d0 : d = 100 := le_antisymm hd.2 hd.1
    have p1 := min_le_left 1 (peak L 0 w T)
    set p := min 1 (peak L 0 w T)
    by_contra! lt
    nlinarith [sq_nonneg (p - w), sq_nonneg (1 - p), mul_nonneg (sub_nonneg.mpr p1) T0]
  · rintro ((⟨⟨x, m⟩, -⟩ | ⟨⟨x, m⟩, -⟩) | (⟨⟨x, m⟩, -⟩ | ⟨⟨x, m⟩, -⟩) | ⟨-, o, -⟩ | ⟨-, o, -⟩)
    · have := (m.finish ▸ m.bound _ ⟨m.time_nonneg, le_rfl⟩ : (11/10 : ℝ) ∈ Icc L.lo L.hi).2
      norm_num [L, Limits.symmetric] at this
    · have := (m.finish ▸ m.bound _ ⟨m.time_nonneg, le_rfl⟩ : (11/10 : ℝ) ∈ Icc L.lo L.hi).2
      norm_num [L, Limits.symmetric] at this
    · have b := m.le_most
      norm_num [most, area, peak, L, Limits.symmetric] at b
    · have b := m.le_most
      norm_num [most, area, peak, L, Limits.symmetric] at b
    · have := o.2
      norm_num [L, Limits.symmetric] at this
    · have := o.1
      norm_num [L, Limits.symmetric] at this

end Plain

end
end Trajectories.Window
