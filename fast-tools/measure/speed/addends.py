import re
p="$HOME/pc-sessions/speed/design/build/d/ends.antt"; s=open(p).read()
s=s.replace("ap real (O.abs_of_nonpos","ap real {y = q.b ⊟ q.f} (O.abs_of_nonpos")
i=s.find("\n  -- The ramp itself."); s=s[:i] if i>0 else s.rstrip("\n")+"\n"
t='''
  -- The ramp itself.
  mod _ (x u' P : ℝ) (ti : t ≡ j * T) (T0 : 𝟘 ≤ T) (P0 : 𝟘 ≤ P) where

    abbrev N : ℝ
    N = P * (T * T) * (j * j)

    abbrev gap : ℝ
    gap = real ((2 // 1) ⊠ q.d) - real (q.u ⊞ q.w) * T

    abbrev G : ℚ
    G = D ⊟ (q.u ⊠ q.j ⊞ q.w ⊠ q.j) ⊠ τ

    tt : ℝ
    tt = t

    N-is : N ≡ P * t * t
    N-is = rw ti (ring (reify atom) (unfold alike in tt_))

    square : 𝟘 ≤ t * t
    square = LT{t0 ✕ t0}

    by_acceleration : (x : ℚ) → P ≤ real x → N ≤ real (x ⊠ τ ⊠ τ)
    by_acceleration x le = LT{(le ✕ square) & of_≡ N-is & of_≡ (rat-mul (x ⊠ τ) τ) & multiple t (of_≡ (rat-mul x τ))}

    jt : 𝟘 ≤ j * t
    jt = LT{j0 ✕ t0}

    by_change : P * T ≤ real ((2 // 1) ⊠ R.size (q.w ⊟ q.u)) → N ≤ real ((2 // 1) ⊠ size (q.w ⊠ q.j ⊟ q.u ⊠ q.j) ⊠ τ)
    by_change le =
        let apart : q.w ⊠ q.j ⊟ q.u ⊠ q.j ≡ (q.w ⊟ q.u) ⊠ q.j = QR.ring (reify QR.atom) unfold QR.alike in tt_ in
        let is : size (q.w ⊠ q.j ⊟ q.u ⊠ q.j) ≡ R.size (q.w ⊟ q.u) ⊠ q.j =
          ap size apart ∙ O.abs-mul ℚ_algebra (q.w ⊟ q.u) q.j ∙ ap₂ (λ x y. x ⊠ y) (sym (same_size (q.w ⊟ q.u))) (plain q.j j0q) in
        let to : real ((2 // 1) ⊠ size (q.w ⊠ q.j ⊟ q.u ⊠ q.j) ⊠ τ) ≡ real (2 // 1) * (real (R.size (q.w ⊟ q.u)) * j) * t =
          rat-mul _ _ ∙ ap (λ x. x * t) (rat-mul _ _ ∙ ap (λ x. real (2 // 1) * x) (ap real is ∙ rat-mul _ _)) in
        let Nj : N ≡ P * T * (j * t) = rw ti (ring (reify atom) (unfold alike in tt_)) in
        LT{(le ✕ jt) & of_≡ Nj & of_≡ to & multiple (j * t) (of_≡ (rat-mul (2 // 1) (R.size (q.w ⊟ q.u))))}

    G-is : real G ≡ gap * (j * j)
    G-is =
        let U = rat-mul q.u q.j in
        let W = rat-mul q.w q.j in
        let whole : real G ≡ real (2 // 1) * real q.d * (j * j) - (real q.u * j + real q.w * j) * t =
          rat-sub _ _ ∙ ap₂ (λ x y. x - y) D-as (rat-mul _ _ ∙ ap (λ x. x * t) (rat-add _ _ ∙ ap₂ (λ x y. x + y) U W)) in
        let gap-as : gap ≡ real (2 // 1) * real q.d - (real q.u + real q.w) * T = ap₂ (λ x y. x - y * T) (rat-mul _ _) (rat-add _ _) in
        whole ∙ rw (gap-as, ti) (ring (reify atom) (unfold alike in tt_))

    by_way : P * (T * T) ≤ real (Q.nat 4) * abs gap → N ≤ real ((4 // 1) ⊠ size G)
    by_way le =
        let jj : 𝟘 ≤ j * j = LT{j0 ✕ j0} in
        let is : real (size G) ≡ abs gap * (j * j) = rat-abs ℝ_algebra G ∙ ap abs G-is ∙ O.abs-mul ℝ_algebra gap (j * j) ∙ ap (λ x. abs gap * x) (O.abs_of_nonneg ℝ_algebra (j * j) jj) in
        LT{(le ✕ jj) & of_≡ (rat-mul (4 // 1) (size G)) & of_≡ is}
    mod _ (M : ℚ) (more : N ≤ real M) (K : ℝ) (ends : real q.f - real q.b ≡ K * T) where

      f-is : real q.f ≡ real q.b + K * T
      f-is = to_≡ LT{of_≡ ends}

      T-jt : 𝟘 ≤ j * t
      T-jt = jt

      speed_lands : u' ≡ real q.u + real q.b * T + ½ * K * T * T → abs (u' - real q.w) ≤ real (part 43) * (P * T) → R.size (over-speed q τ) ⊠ τ ≼ part 43 ⊠ M
      speed_lands ui land =
          let (low, high) = of_abs_le _ _ land in
          let is : real (over-speed q τ) ≡ j * (u' - real q.w) = over-as ∙ speed_as (real q.u) (real q.w) (real q.b) (real q.f) j T K u' t ti f-is ui in
          let product : real (over-speed q τ ⊠ τ) ≡ (u' - real q.w) * (j * t) = rat-mul _ _ ∙ ap (λ x. x * t) is ∙ ring (reify atom) (unfold alike in tt_) in
          let Nj : N ≡ P * T * (j * t) = rw ti (ring (reify atom) (unfold alike in tt_)) in
          let row = of_≡ product & of_≡ Nj & more & of_≡ (rat-mul (part 43) M) in
          let up : over-speed q τ ⊠ τ ≼ part 43 ⊠ M = back _ _ LT{row & (high ✕ jt)} in
          let down : Q.neg (part 43 ⊠ M) ≼ over-speed q τ ⊠ τ = back _ _ LT{row & (low ✕ jt) & of_≡ (rat-sub (0 // 1) (part 43 ⊠ M)) & of_≡ (ap real (neg-as (part 43 ⊠ M)))} in
          let all : size (over-speed q τ ⊠ τ) ≼ part 43 ⊠ M = both _ _ up QL{down} in
          let split : size (over-speed q τ ⊠ τ) ≡ R.size (over-speed q τ) ⊠ τ = O.abs-mul ℚ_algebra (over-speed q τ) τ ∙ ap₂ (λ x y. x ⊠ y) (sym (same_size (over-speed q τ))) (plain τ τ0) in
          subst (λ x. x ≼ part 43 ⊠ M) split all

      way_lands : x ≡ real q.u * T + ½ * real q.b * T * T + rat (1 // 6) * K * T * T * T
          → abs (x - real q.d) ≤ real (part 42) * (P * (T * T)) + real (part 50 ⊠ (R.size q.u ⊞ R.size q.w)) * T
          → R.size (ramp-way q τ ⊟ D) ≼ part 41 ⊠ M ⊞ part 49 ⊠ ((R.size (q.u ⊠ q.j) ⊞ R.size (q.w ⊠ q.j)) ⊠ τ)
      way_lands xi land =
          let (low, high) = of_abs_le _ _ land in
          let is : real (ramp-way q τ) ≡ rat (2 // 1) * (j * j) * x = ramp-as ∙ way_as (real q.u) (real q.b) (real q.f) j T K x t ti f-is xi in
          let jj : 𝟘 ≤ j * j = LT{j0 ✕ j0} in
          let E = ramp-way q τ ⊟ D in
          let E-is : real E ≡ rat (2 // 1) * (j * j) * x - real (2 // 1) * real q.d * (j * j) = rat-sub _ _ ∙ ap₂ (λ x y. x - y) is D-as in
          let S = R.size (q.u ⊠ q.j) ⊞ R.size (q.w ⊠ q.j) in
          let s = R.size q.u ⊞ R.size q.w in
          let grown_ : (y : ℚ) → R.size (y ⊠ q.j) ≡ R.size y ⊠ q.j = λ y. same_size (y ⊠ q.j) ∙ O.abs-mul ℚ_algebra y q.j ∙ ap₂ (λ x y. x ⊠ y) (sym (same_size y)) (plain q.j j0q) in
          let S-is : S ≡ s ⊠ q.j = ap₂ (λ x y. x ⊞ y) (grown_ q.u) (grown_ q.w) ∙ QR.ring (reify QR.atom) unfold QR.alike in tt_ in
          let S-real : real (S ⊠ τ) ≡ real s * T * (j * j) = rat-mul _ _ ∙ ap (λ x. x * t) (ap real S-is ∙ rat-mul _ _) ∙ rw ti (ring (reify atom) (unfold alike in tt_)) in
          let R-is : real (part 41 ⊠ M ⊞ part 49 ⊠ (S ⊠ τ)) ≡ real (part 41) * real M + real (part 49) * real (S ⊠ τ) = rat-add _ _ ∙ ap₂ (λ x y. x + y) (rat-mul _ _) (rat-mul _ _) in
          let row = of_≡ E-is & of_≡ R-is & of_≡ S-real & more & multiple (T * (j * j)) (of_≡ (rat-mul (part 50) s)) in
          let up : E ≼ part 41 ⊠ M ⊞ part 49 ⊠ (S ⊠ τ) = back _ _ LT{row & (high ✕ jj)} in
          let Z = part 41 ⊠ M ⊞ part 49 ⊠ (S ⊠ τ) in
          let down : Q.neg Z ≼ E = back _ _ LT{row & (low ✕ jj) & of_≡ (rat-sub (0 // 1) Z) & of_≡ (ap real (neg-as Z))} in
          subst (λ x. x ≼ Z) (sym (same_size E)) (both _ _ up QL{down})

  pub hits : Single T q → Hits q τ
  hits (x, u', P, motion, ramp, (P0, Pa, needs), (L0, _, L2, _)) =
      let ti = timed ramp in
      let (K, ends, way) = signed ti in
      let (ui, xi) = ramp_ends x (real q.u) (real q.b) u' (real q.f) (real q.v) (real q.a) j T K j0 motion ends way in
      let T0 = motion.3 in
      let n = N x u' P ti T0 P0 in
      let by = by_acceleration x u' P ti T0 P0 in
      let D0 = O.abs_nonneg ℚ_algebra in
      let to : (y : ℚ) → P ≤ real (R.size y) → P ≤ real (size y) = λ y le. subst (λ z. P ≤ real z) (same_size y) le in
      let c : Chosen n = elim needs [
        | inl it ↦ choose n bτ (by q.a Pa) (by _ (to q.b it)) (squares _ (D0 q.b)) (λ M le. inl le)
        | inr (inl it) ↦ choose n fτ (by q.a Pa) (by _ (to q.f it)) (squares _ (D0 q.f)) (λ M le. inr (inl le))
        | inr (inr (inl it)) ↦ choose n ((2 // 1) ⊠ size (q.w ⊠ q.j ⊟ q.u ⊠ q.j) ⊠ τ) (by q.a Pa) (by_change x u' P ti T0 P0 it) QL{QR.◌✕◌ (D0 (q.w ⊠ q.j ⊟ q.u ⊠ q.j)) τ0} (λ M le. inr (inr (inl le)))
        | inr (inr (inr it)) ↦ choose n ((4 // 1) ⊠ size (D ⊟ (q.u ⊠ q.j ⊞ q.w ⊠ q.j) ⊠ τ)) (by q.a Pa) (by_way x u' P ti T0 P0 it) QL{D0 (D ⊟ (q.u ⊠ q.j ⊞ q.w ⊠ q.j) ⊠ τ)} (λ M le. inr (inr (inr le)))
      ] in
      let same : (y : ℚ) → size y ⊠ τ ⊠ τ ≼ c.M → R.size y ⊠ τ ⊠ τ ≼ c.M = λ y le. subst (λ z. z ⊠ τ ⊠ τ ≼ c.M) (sym (same_size y)) le in
      record {
        M = c.M;
        row = (c.nonneg, c.most, elim c.some [
          | inl it ↦ inl (subst (λ z. c.M ≼ z ⊠ τ ⊠ τ) (sym (same_size q.b)) it)
          | inr (inl it) ↦ inr (inl (subst (λ z. c.M ≼ z ⊠ τ ⊠ τ) (sym (same_size q.f)) it))
          | inr (inr (inl it)) ↦ inr (inr (inl (subst (λ z. c.M ≼ (2 // 1) ⊠ z ⊠ τ) (sym (same_size (q.w ⊠ q.j ⊟ q.u ⊠ q.j))) it)))
          | inr (inr (inr it)) ↦ inr (inr (inr (subst (λ z. c.M ≼ (4 // 1) ⊠ z) (sym (same_size (D ⊟ (q.u ⊠ q.j ⊞ q.w ⊠ q.j) ⊠ τ))) it)))
        ]);
        start = same q.b c.start;
        end = same q.f c.end;
        speed = speed_lands x u' P ti T0 P0 c.M c.more K ends ui L0;
        way = way_lands x u' P ti T0 P0 c.M c.more K ends xi L2;
      }
'''
def lt(x):
    while True:
        def f(m): return "(lin ("+m[2]+") (reify atom) unfold follows in tt_)" if m[1]=="LT" else "(QR.lin ("+m[2]+") (reify QR.atom) unfold QR.follows in tt_)"
        y=re.sub(r"(LT|QL)\{([^{}]*)\}",f,x)
        if y==x: return x.replace("tt_","tt")
        x=y
t=t.replace("""    tt : ℝ
    tt = t

""","")
s=s.replace("back : (p q : ℚ)","neg-as : (x : ℚ) → (0 // 1) ⊟ x ≡ Q.neg x\nneg-as x = QR.ring (reify QR.atom) unfold QR.alike in tt\n\nback : (p q : ℚ)") if "neg-as :" not in s else s
s+=lt(t); open(p,"w").write(s)
open("$HOME/pc-sessions/speed/design/rattle/fast/proofs/ShortEnds.antt","w").write(s)
