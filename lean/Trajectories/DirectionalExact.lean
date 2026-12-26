/-
From the dyadic comparisons to exact fixed-duration motions. The output numbers
select closed-form rows, with 0 for a refusal. Time is scaled by J here, so all
denominators that the decision needs are powers of two.
-/
import Trajectories.DirectionalTable
import Trajectories.DirectionalFixed

namespace Trajectories.DirectionalTable
open Set Directional
open FixedDuration (Contact excess ramp)
open PositionJerkGeneral1D (area base gain offset)
open Recovery (Motion Limits Within)
open PositionJerkState1D (vel)
open intervalIntegral
open scoped Classical

noncomputable section

variable {q s t g h l r P N V Y S b f v w lo T D : ℝ}

private lemma radical_iff (hg : 0 ≤ g) : radical q s g ↔ 0 ≤ q+s*√g := by
  have sq : (s*√g)^2 = s*s*g := by rw [mul_pow, Real.sq_sqrt hg, sq]
  have hs := Real.sqrt_nonneg g
  unfold radical
  split_ifs with a c c
  · simp only [true_iff]
    exact add_nonneg a (mul_nonneg c hs)
  · have m := mul_nonpos_of_nonpos_of_nonneg (le_of_not_ge c) hs
    rw [decide_eq_true_eq, ← sq, ← pow_two, ← neg_sq (s*√g),
      sq_le_sq₀ (neg_nonneg.mpr m) a]
    constructor <;> intro <;> linarith
  · rw [decide_eq_true_eq, ← sq, ← pow_two, ← neg_sq q,
      sq_le_sq₀ (neg_nonneg.mpr (le_of_not_ge a)) (mul_nonneg c hs)]
    constructor <;> intro <;> linarith
  · have m := mul_nonpos_of_nonpos_of_nonneg (le_of_not_ge c) hs
    simp only [false_iff]
    linarith

private lemma losses_iff (hg : 0 ≤ g) (hh : 0 ≤ h) (hs : 0 ≤ s) (ht : 0 ≤ t) :
    losses q s g t h ↔ s*√g+t*√h ≤ q := by
  have m : 0 ≤ s*√g+t*√h := by positivity
  rw [losses, Bool.and_eq_true, decide_eq_true_eq, radical_iff (mul_nonneg hg hh), Real.sqrt_mul hg]
  have sq : (s*√g+t*√h)^2 = s*s*g+t*t*h+2*s*t*(√g*√h) := by
    rw [add_sq, mul_pow, mul_pow, Real.sq_sqrt hg, Real.sq_sqrt hh]
    ring
  constructor
  · rintro ⟨hq, e⟩
    rw [← sq_le_sq₀ m hq, sq]
    linarith
  · intro e
    have hq := m.trans e
    rw [← sq_le_sq₀ m hq, sq] at e
    exact ⟨hq, by linarith⟩

private lemma ramp_loss (hp : 0 < P) (hg : 0 ≤ g) :
    0 ≤ rootLoss P g ∧
    flatLoss P g + rootLoss P g * √g = P*g*(2*(ramp P g).1+(ramp P g).2) ∧
    gain (ramp P g).1 (ramp P g).2 = g := by
  unfold rootLoss flatLoss ramp gain
  by_cases a : g ≤ P*P
  · have m : √g ≤ P := Real.sqrt_le_iff.mpr ⟨hp.le, by linarith⟩
    have k : g/P-P ≤ 0 := sub_nonpos.mpr ((div_le_iff₀ hp).mpr a)
    simp only [ite_eq_left a, min_eq_right m, max_eq_left k, Real.sq_sqrt hg]
    exact ⟨by positivity, by ring, by ring⟩
  · have m : P ≤ √g := Real.le_sqrt_of_sq_le (by linarith)
    have k : 0 ≤ g/P-P := sub_nonneg.mpr ((le_div_iff₀ hp).mpr (by linarith))
    simp only [ite_eq_right a, min_eq_left m, max_eq_right k]
    exact ⟨le_rfl, by field_simp; ring, by field_simp; ring⟩

private def road (P N g h S : ℝ) : Contact :=
  let u := ramp P g
  let v := ramp N h
  ⟨u.1, v.1, u.2, v.2, S - (2*(u.1+v.1)+u.2+v.2)⟩

private def six (l r : ℝ) (x : Contact) : ℝ :=
  let m := l + gain x.p x.h
  3*((m+l)*(2*x.p+x.h)+(m+r)*(2*x.z+x.k)+2*m*x.c)

private lemma cruise_eq (hp : 0 < P) (hn : 0 < N) (hl : l ≤ V) (hr : r ≤ V) :
    cruise Y l r V P N S =
      if Y ≤ six l r (road P N (V-l) (V-r) S) then 6 else 0 := by
  have hg := sub_nonneg.mpr hl
  have hh := sub_nonneg.mpr hr
  obtain ⟨x, a, up⟩ := ramp_loss hp hg
  obtain ⟨y, c, _⟩ := ramp_loss hn hh
  unfold cruise
  dsimp only
  apply if_congr _ rfl rfl
  rw [losses_iff hg hh (by positivity) (by positivity)]
  unfold six road
  dsimp only
  rw [up, ← mul_le_mul_iff_right₀ (mul_pos hp hn) (b := Y)]
  constructor <;> intro e <;> linarith only [e, congrArg (fun z => 3*N*z) a, congrArg (fun z => 3*P*z) c]

-- What the decision for any free row has to return.
private def finish (i : ℕ) (Y l r b f V P N S p z h : ℝ) : ℕ :=
  let m := l + gain p h
  if b ≤ p ∧ -f ≤ z then
    if 0 < p ∧ 0 < z ∧ V < m then cruise Y l r V P N S
    else if Y ≤ 3*((m+r)*S-(r-l)*(2*p+h)) then i else 0
  else 0

private lemma rational_eq (i : ℕ) (Y l r b f V P N S d p z h : ℝ) (hd : 0 < d) :
    rational i Y l r b f V P N S d p z h =
      finish i Y l r b f V P N S (p/d) (z/d) (h/d) := by
  have speed : (V*d*d < l*d*d+p*(p+h)) ↔ V < l + gain (p/d) (h/d) := by
    unfold gain
    field_simp
  have distance : Y*d*d ≤ 3*((l*d*d+p*(p+h)+r*d*d)*S - (r-l)*(2*p+h)*d) ↔
      Y ≤ 3*((l + gain (p/d) (h/d)+r)*S-(r-l)*(2*(p/d)+h/d)) := by
    unfold gain
    field_simp
  simp only [rational, finish, le_div_iff₀ hd, neg_mul, lt_div_iff₀ hd, zero_mul, speed, distance]

private lemma top_eq (hp : 0 < P) (hg : 0 ≤ P*S-(r-l)) :
    top Y l r b f V P N S =
      finish 4 Y l r b f V P N S P (√(P*S-(r-l))-P) (S-2*√(P*S-(r-l))) := by
  set g := P*S-(r-l) with eg
  have sw : P*P < g ↔ 0 < √g-P := by rw [sub_pos, Real.lt_sqrt hp.le, sq]
  have start : 0 ≤ f-P+1*√g ↔ -f ≤ √g-P := by constructor <;> intro <;> linarith
  have fast : ¬ 0 ≤ V-(l+P*P+P*S)+2*P*√g ↔ V < l+gain P (S-2*√g) := by
    unfold gain
    constructor <;> intro <;> linarith
  have cover : 0 ≤ 3*((l+P*P+P*S+r)*S-(r-l)*(2*P+S))-Y+ -(6*g)*√g ↔
      Y ≤ 3*((l+gain P (S-2*√g)+r)*S-(r-l)*(2*P+(S-2*√g))) := by
    unfold gain
    constructor <;> intro e <;> linarith only [e, congrArg (fun z => z*√g) eg]
  simp only [top, ← eg, finish, Bool.not_eq_true', ← Bool.not_eq_true, radical_iff hg,
    sw, start, fast, cover]

private lemma bottom_eq (hn : 0 < N) (hg : 0 ≤ N*S+(r-l)) :
    bottom Y l r b f V P N S =
      finish 5 Y l r b f V P N S (√(N*S+(r-l))-N) N 0 := by
  set g := N*S+(r-l) with eg
  have sw : N*N < g ↔ 0 < √g-N := by rw [sub_pos, Real.lt_sqrt hn.le, sq]
  have start : 0 ≤ -(N+b)+1*√g ↔ b ≤ √g-N := by constructor <;> intro <;> linarith
  have gain_eq : gain (√g-N) 0 = g+N*N-2*N*√g := by
    rw [gain, sub_sq, Real.sq_sqrt hg]
    ring
  have fast : ¬ 0 ≤ V-(l+g+N*N)+2*N*√g ↔ V < l+gain (√g-N) 0 := by
    rw [gain_eq]
    constructor <;> intro <;> linarith
  have cover : 0 ≤ 3*((l+g+N*N+r)*S+(r-l)*(2*N))-Y+ -(6*g)*√g ↔
      Y ≤ 3*((l+gain (√g-N) 0+r)*S-(r-l)*(2*(√g-N)+0)) := by
    rw [gain_eq]
    constructor <;> intro e <;> linarith only [e, congrArg (fun z => z*√g) eg]
  simp only [bottom, ← eg, finish, Bool.not_eq_true', ← Bool.not_eq_true, radical_iff hg,
    sw, start, fast, cover]

-- The table order resolves coincidences, including a zero length hold.
def freeNumber (P N S e : ℝ) : ℕ :=
  if S = 0 then 1
  else if S^2/4-N*S ≤ e ∧ e ≤ P*S-S^2/4 then 2
  else if (P+N)^2-N*S ≤ e ∧ e ≤ P*S-(P+N)^2 then 3
  else if (P-N)*S/2 ≤ e then 4 else 5

private lemma choose_eq (hp : 0 < P) (hn : 0 < N) (hs : 0 ≤ S)
    (low : -(N*S) ≤ r-l) (high : r-l ≤ P*S) :
    choose Y l r b f V P N S =
      let q := free b P N S (r-l)
      finish (freeNumber P N S (r-l)) Y l r b f V P N S q.p q.z q.h := by
  simp only [choose, ite_eq_left (show 0 ≤ S ∧ -(N*S) ≤ r-l ∧ r-l ≤ P*S from ⟨hs, low, high⟩),
    free, freeNumber, ← pow_two]
  by_cases z : S = 0
  · simp only [ite_eq_left z, ite_eq_left z.le]
    rw [rational_eq _ _ _ _ _ _ _ _ _ _ _ _ _ _ one_pos]
    simp
  have pos := lt_of_le_of_ne hs (Ne.symm z)
  simp only [ite_eq_right z, ite_eq_right (not_le.mpr pos)]
  split
  · rw [rational_eq _ _ _ _ _ _ _ _ _ _ _ _ _ _ pos]
    congr 1 <;> field_simp
    ring
  · split
    · have h := add_pos hp hn
      rw [rational_eq _ _ _ _ _ _ _ _ _ _ _ _ _ _ h]
      congr 1 <;> field_simp
    · split
      · exact top_eq hp (sub_nonneg.mpr high)
      · exact bottom_eq hn (by linarith)

def number (v b w f V P N T : ℝ) : ℕ :=
  let x := free b P N (T+b-f) (excess v b w f)
  if 0 < x.p ∧ 0 < x.z ∧ V < base v b + gain x.p x.h then 6
  else freeNumber P N (T+b-f) (excess v b w f)

private lemma number_pos : 0 < number v b w f V P N T := by
  unfold number freeNumber
  dsimp only
  split_ifs <;> decide

private lemma six_iff (x : Contact) :
    6*D+6*base v b*b-6*base w f*f+b^2*b-f^2*f ≤ six (base v b) (base w f) x ↔
      D ≤ area v b w f x.p x.z x.h x.k x.c := by
  simp only [area, offset, six]
  constructor <;> intro <;> linarith

private lemma side_eq (hp : 0 < P) (hn : 0 < N) (hv : Safe lo V P N v b)
    (hw : Safe lo V N P w (-f)) :
    side D v b w f V P N T =
      if Joins v b w f P N T ∧ D ≤ reach v b w f V P N T then number v b w f V P N T else 0 := by
  have hl : base v b ≤ V := by unfold base; linarith [hv.2.2.2.1, sq_nonneg b]
  have hr : base w f ≤ V := by unfold base; linarith [hw.2.2.2.1, sq_nonneg f]
  have ha := And.intro hv.1 hv.2.1
  have hf : -N ≤ f ∧ f ≤ P := ⟨by linarith [hw.2.1], by linarith [hw.1]⟩
  let S := T+b-f
  let e := excess v b w f
  let x := free b P N S e
  let Y := 6*D+6*base v b*b-6*base w f*f+b^2*b-f^2*f
  simp only [side, ← pow_two b, ← pow_two f]
  change choose Y (base v b) (base w f) b f V P N S = _
  by_cases hs : 0 ≤ S ∧ -(N*S) ≤ e ∧ e ≤ P*S
  · rw [choose_eq hp hn hs.1 hs.2.1 hs.2.2]
    have ez : S = 0 → e = 0 := by
      intro z
      have m := hs.2
      rw [z] at m
      linarith
    have join : Joins v b w f P N T ↔ b ≤ x.p ∧ -f ≤ x.z :=
      ⟨fun h => h.2.2.2.2, fun h => ⟨hs.1, ez, hs.2.1, hs.2.2, h⟩⟩
    change finish (freeNumber P N S e) Y (base v b) (base w f) b f V P N S x.p x.z x.h = _
    simp only [join]
    by_cases ok : b ≤ x.p ∧ -f ≤ x.z
    · have dom := (joins_iff hp hn ha hf).mp (join.mpr ok)
      have fit := contact_fits hp hn dom hv hw
      simp only [finish, ok, true_and, ite_true]
      by_cases fast : 0 < x.p ∧ 0 < x.z ∧ V < base v b + gain x.p x.h
      · have row : contact v b w f V P N T = road P N (V-base v b) (V-base w f) S := by
          unfold contact
          exact ite_eq_left fast
        have ix : number v b w f V P N T = 6 := ite_eq_left fast
        rw [ite_eq_left fast, cruise_eq hp hn hl hr, ix, reach, row]
        exact if_congr (six_iff _) rfl rfl
      · have row : contact v b w f V P N T = x := by unfold contact; exact ite_eq_right fast
        have ix : number v b w f V P N T = freeNumber P N S e := ite_eq_right fast
        rw [row] at fit
        have zero : x.c = 0 := by
          unfold x free
          split_ifs <;> rfl
        have time : S = 2*(x.p+x.z)+x.h+x.k := by
          unfold S
          linarith [fit.1.2.2.2.2.2.2.2.2.2.2.2, zero]
        have same : 3*((base v b+gain x.p x.h+base w f)*S -
            (base w f-base v b)*(2*x.p+x.h)) = six (base v b) (base w f) x := by
          simp only [six, time, zero]
          ring
        rw [ite_eq_right fast, same, ix, reach, row]
        exact if_congr (six_iff _) rfl rfl
    · simp [finish, ok]
  · have no : ¬ Joins v b w f P N T :=
      fun h => hs ⟨h.1, h.2.2.1, h.2.2.2.1⟩
    simp only [no, false_and, ite_false]
    exact ite_eq_right hs

private lemma pair_iff (hp : 0 < P) (hn : 0 < N) (hv : Safe lo V P N v b)
    (hw : Safe lo V N P w (-f)) :
    (0 < side (-D) (-v) (-b) (-w) (-f) (-lo) N P T ∧ 0 < side D v b w f V P N T) ↔
    ∃ a, UnitMotion D v b w f lo V P N T a := by
  rw [side_eq hp hn hv hw, side_eq hn hp (safe_neg hv) (safe_neg hw), motion_iff hp hn hv hw]
  have pass (c : Prop) [Decidable c] (i : ℕ) (hi : 0 < i) : 0 < (if c then i else 0) ↔ c := by
    by_cases h : c <;> simp [h, hi]
  rw [pass _ _ number_pos, pass _ _ number_pos]
  constructor
  · rintro ⟨⟨_, low⟩, j, high⟩
    exact ⟨j, neg_le.mp low, high⟩
  · rintro ⟨j, low, high⟩
    have h := (joins_iff hp hn ⟨hv.1, hv.2.1⟩ ⟨by linarith [hw.2.1], by linarith [hw.1]⟩).mp j
    have j' := (joins_iff hn hp ⟨by linarith [hv.2.1], by linarith [hv.1]⟩
      ⟨hw.1, hw.2.1⟩).mpr (domain_neg h hv hw)
    exact ⟨⟨j', neg_le.mp low⟩, j, high⟩

/-- Where the direction of the furthest motion does not refuse `X` and the other direction does not refuse `Y`,
with `X ≤ Y`, a motion of the duration ends between the two: the least far motion does not end beyond the
furthest one. -/
private lemma pair_within (hp : 0 < P) (hn : 0 < N) (hv : Safe lo V P N v b)
    (hw : Safe lo V N P w (-f)) {X Y : ℝ} (xy : X ≤ Y)
    (near : 0 < side (-Y) (-v) (-b) (-w) (-f) (-lo) N P T) (far : 0 < side X v b w f V P N T) :
    ∃ E, X ≤ E ∧ E ≤ Y ∧ ∃ a, UnitMotion E v b w f lo V P N T a := by
  rw [side_eq hp hn hv hw] at far
  rw [side_eq hn hp (safe_neg hv) (safe_neg hw)] at near
  have pass (c : Prop) [Decidable c] (i : ℕ) (hi : 0 < i) : 0 < (if c then i else 0) ↔ c := by
    by_cases h : c <;> simp [h, hi]
  rw [pass _ _ number_pos] at far near
  obtain ⟨j, high⟩ := far
  have low : -reachBack v b w f lo P N T ≤ Y := neg_le.mp near.2
  have dom := (joins_iff hp hn ⟨hv.1, hv.2.1⟩ ⟨by linarith [hw.2.1], by linarith [hw.1]⟩).mp j
  have down' : UnitMotion (reachBack v b w f lo P N T) (-v) (-b) (-w) (-f) (-V) (-lo) N P T
      (furthest (-v) (-b) (-w) (-f) (-lo) N P T) :=
    (contact_fits hn hp (domain_neg dom hv hw) (safe_neg hv) (safe_neg hw)).motion (safe_neg hv)
      (safe_neg hw)
  have down := down'.mirror
  simp only [neg_neg] at down
  have order : -reachBack v b w f lo P N T ≤ reach v b w f V P N T :=
    (reach_isGreatest hp hn dom hv hw).2 ⟨_, down⟩
  exact ⟨max X (-reachBack v b w f lo P N T), le_max_left _ _, max_le xy low,
    (motion_iff hp hn hv hw).mpr ⟨j, le_max_right _ _, max_le high order⟩⟩

section Physical
variable {L : Limits} {a : ℝ → ℝ}

private lemma vel_scale (L : Limits) (v t : ℝ) (a : ℝ → ℝ) :
    L.j * vel v (fun x => a (L.j*x)) t = vel (L.j*v) a (L.j*t) := by
  unfold vel PositionJerk1D.velocity
  rw [integral_comp_mul_left a L.j_pos.ne', mul_zero, smul_eq_mul, mul_add,
    mul_inv_cancel_left₀ L.j_pos.ne']

private lemma area_scale (L : Limits) (v T : ℝ) (a : ℝ → ℝ) :
    L.j*L.j*(∫ t in (0)..T, vel v (fun x => a (L.j*x)) t) =
      ∫ t in (0)..(L.j*T), vel (L.j*v) a t := by
  rw [mul_assoc, ← integral_const_mul]
  simp_rw [vel_scale]
  rw [integral_comp_mul_left (vel (L.j*v) a) L.j_pos.ne', mul_zero, smul_eq_mul,
    mul_inv_cancel_left₀ L.j_pos.ne']

private lemma rescale :
    Motion L D v b w f T (fun t => a (L.j*t)) ↔
      UnitMotion (L.j*L.j*D) (L.j*v) b (L.j*w) f (L.j*L.vMin) (L.j*L.vMax)
        L.aMax (-L.aMin) (L.j*T) a := by
  have hj := L.j_pos
  have times (t : ℝ) : L.j*t ∈ Icc 0 (L.j*T) ↔ t ∈ Icc 0 T := by
    simp [mem_Icc, mul_nonneg_iff_of_pos_left hj, mul_le_mul_iff_right₀ hj]
  have pre (s : ℝ) (hs : s ∈ Icc 0 (L.j*T)) : ∃ t ∈ Icc 0 T, s = L.j*t :=
    ⟨s/L.j, (times _).mp (by rwa [mul_div_cancel₀ _ hj.ne']), (mul_div_cancel₀ _ hj.ne').symm⟩
  have distance (s t : ℝ) : |L.j*t-L.j*s| = L.j*|t-s| := by
    rw [← mul_sub, abs_mul, abs_of_pos hj]
  constructor
  · intro h
    refine ⟨mul_nonneg hj.le h.time_nonneg, by simpa using h.acc_start, h.acc_end, ?_, ?_, ?_, ?_, ?_⟩
    · intro s hs t ht
      obtain ⟨u, hu, rfl⟩ := pre s hs
      obtain ⟨x, hx, rfl⟩ := pre t ht
      rw [one_mul, distance]
      exact h.jerk u hu x hx
    · intro s hs
      obtain ⟨u, hu, rfl⟩ := pre s hs
      rw [neg_neg]
      exact h.acc_bound u hu
    · intro s hs
      obtain ⟨u, hu, rfl⟩ := pre s hs
      rw [← vel_scale, mul_le_mul_iff_right₀ hj, mul_le_mul_iff_right₀ hj]
      exact h.vel_bound u hu
    · rw [← vel_scale, h.vel_end]
    · rw [← area_scale, h.displacement]
  · intro h
    refine ⟨(mul_nonneg_iff_of_pos_left hj).mp h.time_nonneg, by simpa using h.acc_start, h.acc_end,
      ?_, ?_, ?_, ?_, ?_⟩
    · intro s hs t ht
      simpa only [one_mul, distance] using h.jerk _ ((times s).mpr hs) _ ((times t).mpr ht)
    · intro s hs
      simpa only [neg_neg, mem_Icc] using h.acc_bound _ ((times s).mpr hs)
    · intro s hs
      have m := h.vel_bound _ ((times s).mpr hs)
      rwa [← vel_scale, mul_le_mul_iff_right₀ hj, mul_le_mul_iff_right₀ hj] at m
    · exact mul_left_cancel₀ hj.ne' ((vel_scale _ _ _ _).trans h.vel_end)
    · exact mul_left_cancel₀ (mul_pos hj hj).ne' ((area_scale _ _ _ _).trans h.displacement)

private lemma scaled_safe (h : Within L v b) :
    Safe (L.j*L.vMin) (L.j*L.vMax) L.aMax (-L.aMin) (L.j*v) b := by
  have hj := L.j_pos
  have eq : L.j*v+b*|b|/2 = L.j*Recovery.settled L v b := by
    unfold Recovery.settled
    field_simp
  rw [Safe, neg_neg, eq]
  exact ⟨h.1.1, h.1.2, mul_le_mul_of_nonneg_left h.2.1.1 hj.le, mul_le_mul_of_nonneg_left h.2.1.2 hj.le,
    mul_le_mul_of_nonneg_left h.2.2.1 hj.le, mul_le_mul_of_nonneg_left h.2.2.2 hj.le⟩

private lemma scaled_target (hf : f ∈ Icc L.aMin L.aMax) (hw : w ∈ Icc L.vMin L.vMax)
    (ht : w-f*|f|/(2*L.j) ∈ Icc L.vMin L.vMax) :
    Safe (L.j*L.vMin) (L.j*L.vMax) (-L.aMin) L.aMax (L.j*w) (-f) := by
  have hj := L.j_pos
  have eq : L.j*w+(-f)*|-f|/2 = L.j*(w-f*|f|/(2*L.j)) := by
    rw [abs_neg]
    field_simp
    ring
  rw [Safe, eq]
  exact ⟨neg_le_neg hf.2, neg_le_neg hf.1, mul_le_mul_of_nonneg_left hw.1 hj.le,
    mul_le_mul_of_nonneg_left hw.2 hj.le, mul_le_mul_of_nonneg_left ht.1 hj.le,
    mul_le_mul_of_nonneg_left ht.2 hj.le⟩

def result (L : Limits) (D v b w f T : ℝ) :=
  rows D v b w f L.vMin L.vMax L.aMin L.aMax L.j T

def drive (L : Limits) (D v b w f T t : ℝ) :=
  between (L.j*L.j*D) (L.j*v) b (L.j*w) f (L.j*L.vMin) (L.j*L.vMax)
    L.aMax (-L.aMin) (L.j*T) (L.j*t)

variable (hv : Within L v b) (hf : f ∈ Icc L.aMin L.aMax) (hw : w ∈ Icc L.vMin L.vMax)
    (ht : w-f*|f|/(2*L.j) ∈ Icc L.vMin L.vMax)
include hv hf hw ht

/-- Neither direction refuses exactly when an admissible motion exists. -/
theorem result_iff :
    (0 < (result L D v b w f T).1 ∧ 0 < (result L D v b w f T).2) ↔
      ∃ a, Motion L D v b w f T a := by
  have m := pair_iff (D := L.j*L.j*D) (T := L.j*T) L.aMax_pos (neg_pos.mpr L.aMin_neg)
    (scaled_safe hv) (scaled_target hf hw ht)
  refine m.trans ⟨?_, ?_⟩
  · rintro ⟨a, h⟩
    exact ⟨_, rescale.mpr h⟩
  · rintro ⟨a, h⟩
    refine ⟨fun x => a (x/L.j), rescale.mp ?_⟩
    simpa only [mul_div_cancel_left₀ _ L.j_pos.ne'] using h

/-- On success the selected contacts and their pointwise mix realize the exact motion. -/
theorem result_motion (ok : 0 < (result L D v b w f T).1 ∧ 0 < (result L D v b w f T).2) :
    let j := L.j
    result L D v b w f T =
      (number (-(j*v)) (-b) (-(j*w)) (-f) (-(j*L.vMin)) (-L.aMin) L.aMax (j*T),
       number (j*v) b (j*w) f (j*L.vMax) L.aMax (-L.aMin) (j*T)) ∧
    Motion L D v b w f T (drive L D v b w f T) := by
  have up := scaled_safe hv
  have dn := scaled_target hf hw ht
  have hp := L.aMax_pos
  have hn := neg_pos.mpr L.aMin_neg
  have m := (pair_iff (D := L.j*L.j*D) (T := L.j*T) hp hn up dn).mp ok
  obtain ⟨j, low, high⟩ := (motion_iff hp hn up dn).mp m
  refine ⟨?_, rescale.mpr (motion_at hp hn up dn j low high)⟩
  simp only [result, rows, side_eq hp hn up dn, side_eq hn hp (safe_neg up) (safe_neg dn)] at ok ⊢
  split_ifs at * <;> simp_all only [lt_self_iff_false, and_false, false_and]

/-- A direction that refuses a target refuses every target beyond it: where the furthest motion of the duration
does not reach `X`, no motion ends at `E` or beyond. `X` is a displacement times `J²`, so that a target less an
allowance is a binary fraction where the target and the allowance times `J²` are. -/
theorem side_far {X E : ℝ}
    (no : side X (L.j*v) b (L.j*w) f (L.j*L.vMax) L.aMax (-L.aMin) (L.j*T) = 0)
    (far : X ≤ L.j*L.j*E) : ¬ ∃ a, Motion L E v b w f T a := by
  intro h
  have hp := L.aMax_pos
  have hn := neg_pos.mpr L.aMin_neg
  have up := scaled_safe hv
  have dn := scaled_target hf hw ht
  have ok : 0 < side (L.j*L.j*E) (L.j*v) b (L.j*w) f (L.j*L.vMax) L.aMax (-L.aMin) (L.j*T) :=
    ((result_iff hv hf hw ht).mpr h).2
  rw [side_eq hp hn up dn] at no
  rw [side_eq hp hn up dn] at ok
  by_cases c : Joins (L.j*v) b (L.j*w) f L.aMax (-L.aMin) (L.j*T) ∧
      L.j*L.j*E ≤ reach (L.j*v) b (L.j*w) f (L.j*L.vMax) L.aMax (-L.aMin) (L.j*T)
  · rw [ite_eq_left ⟨c.1, far.trans c.2⟩] at no
    exact number_pos.ne' no
  · rw [ite_eq_right c] at ok
    exact lt_irrefl 0 ok

/-- The same for the other direction: where the least far motion ends beyond `X`, no motion ends at `E` or
before. -/
theorem side_near {X E : ℝ}
    (no : side (-X) (-(L.j*v)) (-b) (-(L.j*w)) (-f) (-(L.j*L.vMin)) (-L.aMin) L.aMax (L.j*T) = 0)
    (near : L.j*L.j*E ≤ X) : ¬ ∃ a, Motion L E v b w f T a := by
  intro h
  have hp := L.aMax_pos
  have hn := neg_pos.mpr L.aMin_neg
  have up := scaled_safe hv
  have dn := scaled_target hf hw ht
  have ok : 0 < side (-(L.j*L.j*E)) (-(L.j*v)) (-b) (-(L.j*w)) (-f) (-(L.j*L.vMin)) (-L.aMin) L.aMax (L.j*T) :=
    ((result_iff hv hf hw ht).mpr h).1
  rw [side_eq hn hp (safe_neg up) (safe_neg dn)] at no
  rw [side_eq hn hp (safe_neg up) (safe_neg dn)] at ok
  by_cases c : Joins (-(L.j*v)) (-b) (-(L.j*w)) (-f) (-L.aMin) L.aMax (L.j*T) ∧
      -(L.j*L.j*E) ≤ reach (-(L.j*v)) (-b) (-(L.j*w)) (-f) (-(L.j*L.vMin)) (-L.aMin) L.aMax (L.j*T)
  · rw [ite_eq_left ⟨c.1, (neg_le_neg near).trans c.2⟩] at no
    exact number_pos.ne' no
  · rw [ite_eq_right c] at ok
    exact lt_irrefl 0 ok

/-- The other half of the rule: where neither direction refuses, the one asked for `X` and the other for `Y`
with `X ≤ Y`, a motion of the duration ends at a displacement between the two. `X` and `Y` are displacements
times `J²`, as in `side_far`: for a target less and plus a margin, some motion ends within the margin. -/
theorem side_within {X Y : ℝ} (xy : X ≤ Y)
    (far : 0 < side X (L.j*v) b (L.j*w) f (L.j*L.vMax) L.aMax (-L.aMin) (L.j*T))
    (near : 0 < side (-Y) (-(L.j*v)) (-b) (-(L.j*w)) (-f) (-(L.j*L.vMin)) (-L.aMin) L.aMax (L.j*T)) :
    ∃ E, X ≤ L.j*L.j*E ∧ L.j*L.j*E ≤ Y ∧ ∃ a, Motion L E v b w f T a := by
  have hj := L.j_pos
  obtain ⟨E, low, high, a, h⟩ := pair_within L.aMax_pos (neg_pos.mpr L.aMin_neg) (scaled_safe hv)
    (scaled_target hf hw ht) xy near far
  have e : L.j*L.j*(E/(L.j*L.j)) = E := by field_simp
  refine ⟨E/(L.j*L.j), by rw [e]; exact low, by rw [e]; exact high, fun t => a (L.j*t), rescale.mpr ?_⟩
  rw [e]
  exact h

end Physical
end
end Trajectories.DirectionalTable
