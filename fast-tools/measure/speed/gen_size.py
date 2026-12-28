L="(looked k.args.s.now k.requires.0 _ _ _ _ _ _ k.fields_of-s-u.is k.fields_of-s-w.is k.fields_of-s-d2.is (words k.ranges-fields_of-s-u.s-u-high k.ranges-fields_of-s-u.s-u-low k.ranges-fields_of-s-w.s-w-high k.ranges-fields_of-s-w.s-w-low k.ranges-fields_of-s-d2.s-d2-high k.ranges-fields_of-s-d2.s-d2-low))"
L="(looked k.args.s.now k.requires.0 _ _ _ _ _ _ k.fields_of-s-u.is k.fields_of-s-w.is k.fields_of-s-d2.is (k.ranges-fields_of-s-u.s-u-high.0, k.ranges-fields_of-s-u.s-u-low.0, k.ranges-fields_of-s-w.s-w-high.0, k.ranges-fields_of-s-w.s-w-low.0, k.ranges-fields_of-s-d2.s-d2-high.0, k.ranges-fields_of-s-d2.s-d2-low.0))"
n0="(lin tt (reify atom) unfold follows in tt)"
steps=[ # name, power, expression
("m",30,"picked k.larger.ensures.one (size_bound L.b_top k.size.ensures.number) (size_bound L.f_top k.size-2.ensures.number)"),
("e1",233,"loosen {b = power 233} N (by_bound m T k.by.ensures.close)"),
("e2",436,"loosen {b = power 436} N (by_bound e1 T k.by-ends.ensures.close)"),
("c",65,"loosen {b = power 65} N (minus_bound L.w_top L.u_top k.minus.ensures.near)"),
("ca",65,"size_bound c k.size-3.ensures.number"),
("c2",66,"loosen {b = power 66} N (double_bound ca k.double.ensures.number)"),
("c3",269,"loosen {b = power 269} N (by_bound c2 T k.by-change.ensures.close)"),
("p",65,"loosen {b = power 65} N (sum_bound L.u_top L.w_top k.plus.ensures.near)"),
("p1",268,"loosen {b = power 268} N (by_bound p T k.by-2.ensures.close)"),
("z",270,"loosen {b = power 270} N (minus_bound p1 L.d2_top k.minus-2.ensures.near)"),
("za",270,"size_bound z k.size-4.ensures.number"),
("z2",271,"loosen {b = power 271} N (double_bound za k.double-2.ensures.number)"),
("z4",272,"loosen {b = power 272} N (double_bound z2 k.double-way.ensures.number)"),
("a1",233,"loosen {b = power 233} N (by_bound L.a_top T k.by-3.ensures.close)"),
("a2",436,"loosen {b = power 436} N (by_bound a1 T k.by-most.ensures.close)"),
]
S={n:(p,e.replace(" N "," "+n0+" ")) for n,p,e in steps}
import re
def need(n,acc):
    p,e=S[n]
    for w in re.findall(r"[a-z]\w*",e):
        if w in S and w!=n and w not in acc: need(w,acc)
    if n not in acc: acc.append(n)
def chain(ns):
    acc=[]
    for n in ns: need(n,acc)
    acc.sort(key=[s[0] for s in steps].index)
    out="    let L = "+L+" in\n    let T : Bound (power 201) k.args.time = k.requires.1 in\n"
    for n in acc:
        r=S[n][1]; v={"m":"k.larger.result","e1":"k.by.result","e2":"k.by-ends.result","c":"k.minus.result","ca":"k.size-3.result","c2":"k.double.result","c3":"k.by-change.result","p":"k.plus.result","p1":"k.by-2.result","z":"k.minus-2.result","za":"k.size-4.result","z2":"k.double-2.result","z4":"k.double-way.result","a1":"k.by-3.result","a2":"k.by-most.result"}[n]
        out+=f"    let {n} : Bound (power {S[n][0]}) {v} = {r} in\n"
    return out
F=lambda x:f"fine_bound {n0} {x}"
P=lambda x,y:f"product_of {n0} {x} {y}"
goals=[("by",["m"],P("m","T")),("by-ends",["e1"],P("e1","T")),("minus",[],f"({F('L.w_top')}, {F('L.u_top')})"),("double",["ca"],F("ca")),("by-change",["c2"],P("c2","T")),
("plus",[],f"({F('L.u_top')}, {F('L.w_top')})"),("by-2",["p"],P("p","T")),("minus-2",["p1"],f"({F('p1')}, {F('L.d2_top')})"),("double-2",["za"],F("za")),("double-way",["z2"],F("z2")),("by-3",[],P("L.a_top","T")),("by-most",["a1"],P("a1","T"))]
body=""
for g,c,e in goals:
    body+=f"pub short-size-{g}-requires {{𝓁}} : short-size-{g}-requires-goal {{𝓁}}\nshort-size-{g}-requires k =\n{chain(c)}    {e}\n\n"
names=[f"short-size-{g}-requires" for g,_,_ in goals]+["short-size-returns-clause-counted"]
open("rattle/fast/proofs/ShortSize.antt","w").write('''-- What the row for groups counts, times the square of the time: the floats are not far below it.
from RattleGenerated.Prelude use ThisTarget
mod ShortSize ⦃this_target : ThisTarget⦄ where

from Rattle.fast.crate.needs use
'''+",\n".join("    "+n+"-goal" for n in names)+'''
from Rattle.fast.crate.proofs.GroupBase use same_size
from Rattle.fast.crate.proofs.GroupTasks use by_bound, double_bound, firsts, loosen, minus_bound, product_of, sum_bound
from Rattle.fast.crate.proofs.PlainBase use Open, Word, both, parts, plain, sizes, triangle, u
from Rattle.fast.crate.proofs.PlainSide use grown, times
from Rattle.fast.crate.proofs.PlainWords use Bound, fine_bound
from Rattle.fast.specs use Counts-size, Held, Holds, Sound
from Rattle.fast.specs.Clause use Ask
from Rattle.fast.types use level-Sums
from Rattle.pairs.specs use exact, Once, OneOf, Pair, part, power, size
use Rattle.ramps.specs as R
from RattleFloats.Ieee use Float
from RattleFloats.Solve.Rat use atom, follows, lin, multiple, ◌&◌, ◌✕◌
from RattleFloats.Value use IsFinite, val
from RattleGenerated.Prelude use ◌≡◌
from reals.Rational.Rat use computes, nat, ℚ, 𝟘, ◌*◌, ◌+◌, ◌-◌, ◌//◌, ◌<◌, ◌≤◌
from reals.Rational.RatLaws use ℚ_algebra, ≤_dec
use reals.Solver.Order as O
from std.Logic use inl, inr, ◌⊎◌
from std.Path use ap, ap₂, refl, subst, sym, ◌∙◌

-- ---- Bounds

pub record Look (s : level-Sums) (u' w' d2 : Float) : Type 0 where
  pub u_top : Bound (power 62) u'
  pub w_top : Bound (power 62) w'
  pub d2_top : Bound (power 264) d2
  pub b_top : Bound (power 30) s.a0
  pub f_top : Bound (power 30) s.af
  pub a_top : Bound (power 30) s.cap

pub cap_top : (o : ℚ) (q : Ask) (s : level-Sums) → Sound q → Holds o q s → Bound (power 30) s.cap
cap_top o q s sound holds =
    let (A, is) = holds.8 in
    let a1 : q.a ≤ power 30 = sound.1.1 in
    let a0 : part 20 ≤ q.a = sound.1.0 in
    (A, lin (ap size is & plain q.a (lin a0 (reify atom) unfold follows in tt) & a1) (reify atom) unfold follows in tt)

pub looked : (s : level-Sums) → Held s → (u' ul w' wl d2 dl : Float) → s.u ≡ (u', ul) → s.w ≡ (w', wl) → s.d2 ≡ (d2, dl)
    → Word u' × Word ul × Word w' × Word wl × Word d2 × Word dl → Look s u' w' d2
looked s (o, q, sound, holds) u' ul w' wl d2 dl ui wi di words =
    let F = firsts o q s u' ul w' wl d2 dl sound holds ui wi di words in
    record { u_top = F.u_top; w_top = F.w_top; d2_top = F.d2_top; b_top = F.b_top; f_top = F.f_top; a_top = cap_top o q s sound holds; }

pub size_bound : {x r : Float} {a : ℚ} → Bound a x → IsFinite r × (val r ≡ size (val x)) → Bound a r
size_bound {x} {r} {a} (_, p) (F, is) = (F, lin (ap size is & plain (size (val x)) (O.abs_nonneg ℚ_algebra (val x)) & p) (reify atom) unfold follows in tt)

pub picked : {x y r : Float} {a : ℚ} → OneOf x y r → Bound a x → Bound a y → Bound a r
picked {a = a} (inl is) X Y = subst (Bound a) (sym is) X
picked {a = a} (inr is) X Y = subst (Bound a) (sym is) Y

'''+body+'''-- ---- A factor that is rounded, times the rounded time

pub shrunk : (X x t τ r α α' δ : ℚ) → 𝟘 ≤ X → 𝟘 ≤ τ → size (t - τ) ≤ part 45 * τ → 𝟘 ≤ α → α ≤ nat 1 → α + part 43 ≤ α' → 𝟘 ≤ δ
    → (nat 1 - α) * X - δ ≤ x → size (r - x * t) ≤ u * size (x * t) + part 1075 → (nat 1 - α') * (X * τ) - nat 3 * (δ * τ) - part 1000 ≤ r
shrunk X x t τ r α α' δ X0 τ0 tn α0 α1 more δ0 low near =
    let t-low : 𝟘 ≤ t - (nat 1 - part 45) * τ = lin (tn & sizes (t - τ)) (reify atom) unfold follows in tt in
    let t-high : 𝟘 ≤ (nat 1 + part 45) * τ - t = lin (tn & sizes (t - τ)) (reify atom) unfold follows in tt in
    let t0 : 𝟘 ≤ t = lin (t-low & τ0) (reify atom) unfold follows in tt in
    let y = x * t in
    let P0 : 𝟘 ≤ X * τ = lin (X0 ✕ τ0) (reify atom) unfold follows in tt in
    let αX : 𝟘 ≤ α * X = lin (α0 ✕ X0) (reify atom) unfold follows in tt in
    let y-low : (nat 1 - α) * X * t - δ * t ≤ y = lin (low ✕ t0) (reify atom) unfold follows in tt in
    let facts = y-low & (X0 ✕ t-low) & (X0 ✕ t0) & (αX ✕ t-high) & (αX ✕ t0) & (δ0 ✕ t-high) & (δ0 ✕ t0) & (δ0 ✕ τ0) & P0 & (α0 ✕ P0) & (α1 ✕ P0) & (more ✕ P0) & near & sizes (r - y) in
    elim (≤_dec 𝟘 y) [
      | inl up ↦ lin (facts & plain y up & up) (reify atom) unfold follows in tt
      | inr down ↦ lin (facts & down & O.abs_of_nonpos ℚ_algebra y (lin down (reify atom) unfold follows in tt)) (reify atom) unfold follows in tt
    ]

-- A value v that is not far below M.
abbrev Low : (M v sτ : ℚ) → Type 0
Low M v sτ = (nat 1 - part 42) * M ≤ v + part 41 * sτ + part 780

mod _ (t τ : ℚ) (τ0 : 𝟘 ≤ τ) (τ1 : τ ≤ power 201) (tn : size (t - τ) ≤ part 45 * τ) where

  -- An acceleration, times the square of the time.
  squared : (X m r₁ r₂ M sτ : ℚ) → 𝟘 ≤ sτ → 𝟘 ≤ X → X ≤ m → size (r₁ - m * t) ≤ u * size (m * t) + part 1075 → size (r₂ - r₁ * t) ≤ u * size (r₁ * t) + part 1075
      → M ≤ X * τ * τ → Low M r₂ sτ
  squared X m r₁ r₂ M sτ s0 X0 more n₁ n₂ top =
      let Xτ : 𝟘 ≤ X * τ = lin (X0 ✕ τ0) (reify atom) unfold follows in tt in
      let one = shrunk X m t τ r₁ 𝟘 (part 43) 𝟘 X0 τ0 tn '''+n0+''' '''+n0+''' '''+n0+''' '''+n0+''' (lin more (reify atom) unfold follows in tt) n₁ in
      let two = shrunk (X * τ) r₁ t τ r₂ (part 43) (part 42) (part 1000) Xτ τ0 tn '''+n0+''' '''+n0+''' '''+n0+''' '''+n0+''' (lin one (reify atom) unfold follows in tt) n₂ in
      lin (two & τ1 & top & s0) (reify atom) unfold follows in tt

  -- The change of the speed.
  changed : (U W u' w' c c₂ r M : ℚ) → size (u' - U) ≤ part 52 * size U → size (w' - W) ≤ part 52 * size W → size (c - (w' - u')) ≤ u * size (w' - u')
      → c₂ ≡ size c + size c → size (r - c₂ * t) ≤ u * size (c₂ * t) + part 1075 → M ≤ nat 2 * size (W - U) * τ → Low M r ((size U + size W) * τ)
  changed U W u' w' c c₂ r M un wn cn is rn top =
      let s = size U + size W in
      let X = nat 2 * size (W - U) in
      let X0 : 𝟘 ≤ X = lin (O.abs_nonneg ℚ_algebra (W - U)) (reify atom) unfold follows in tt in
      let s0 : 𝟘 ≤ s = lin (O.abs_nonneg ℚ_algebra U & O.abs_nonneg ℚ_algebra W) (reify atom) unfold follows in tt in
      let few = sizes (u' - U) & sizes (w' - W) & sizes (w' - u') & un & wn in
      let away : size (W - U) ≤ size (w' - u') + part 52 * s = both _ _ (lin few (reify atom) unfold follows in tt) (lin few (reify atom) unfold follows in tt) in
      let kept : size (w' - u') ≤ size c + u * size (w' - u') =
        both _ _ (lin (cn & sizes (c - (w' - u')) & sizes c) (reify atom) unfold follows in tt) (lin (cn & sizes (c - (w' - u')) & sizes c) (reify atom) unfold follows in tt) in
      let low : (nat 1 - part 52) * X - part 50 * s ≤ c₂ = lin (away & kept & is & s0 & X0 & O.abs_nonneg ℚ_algebra (w' - u')) (reify atom) unfold follows in tt in
      let all = shrunk X c₂ t τ r (part 52) (part 42) (part 50 * s) X0 τ0 tn '''+n0+''' '''+n0+''' '''+n0+''' (lin s0 (reify atom) unfold follows in tt) low rn in
      lin (all & top & (s0 ✕ τ0)) (reify atom) unfold follows in tt

  -- How far the way is from that of the mean speed.
  meant : (U W D u' w' d' p r z z₂ z₄ M : ℚ) → size (u' - U) ≤ part 52 * size U → size (w' - W) ≤ part 52 * size W → size (d' - D) ≤ part 52 * size D
      → size (p - (u' + w')) ≤ u * size (u' + w') → size (r - p * t) ≤ u * size (p * t) + part 1075 → size (z - (r - d')) ≤ u * size (r - d')
      → z₂ ≡ size z + size z → z₄ ≡ size z₂ + size z₂ → M ≤ nat 4 * size (D - (U + W) * τ) → Low M z₄ ((size U + size W) * τ)
  meant U W D u' w' d' p r z z₂ z₄ M un wn dn pn rn zn is₂ is₄ top =
      let s = size U + size W in
      let S = U + W in
      let sτ = s * τ in
      let s0 : 𝟘 ≤ s = lin (O.abs_nonneg ℚ_algebra U & O.abs_nonneg ℚ_algebra W) (reify atom) unfold follows in tt in
      let P0 : 𝟘 ≤ sτ = lin (s0 ✕ τ0) (reify atom) unfold follows in tt in
      let S1 : size S ≤ s = triangle U W in
      let few = sizes (u' - U) & sizes (w' - W) & sizes U & sizes W & un & wn in
      let v1 : size (u' + w') ≤ (nat 1 + part 52) * s = both _ _ (lin few (reify atom) unfold follows in tt) (lin few (reify atom) unfold follows in tt) in
      let p1 : size (p - S) ≤ part 51 * s = both _ _ (lin (few & pn & v1 & sizes (p - (u' + w')) & s0) (reify atom) unfold follows in tt) (lin (few & pn & v1 & sizes (p - (u' + w')) & s0) (reify atom) unfold follows in tt) in
      let t1 : size t ≤ nat 2 * τ = both _ _ (lin (tn & sizes (t - τ) & τ0) (reify atom) unfold follows in tt) (lin (tn & sizes (t - τ) & τ0) (reify atom) unfold follows in tt) in
      let a = times (p - S) t (part 51 * s) (nat 2 * τ) p1 t1 in
      let b = times S (t - τ) s (part 45 * τ) S1 tn in
      let c = times S τ s τ S1 (lin (plain τ τ0) (reify atom) unfold follows in tt) in
      let parts = a & b & c & sizes ((p - S) * t) & sizes (S * (t - τ)) & sizes (S * τ) & P0 in
      let pt : size (p * t) ≤ nat 2 * sτ = both _ _ (lin parts (reify atom) unfold follows in tt) (lin parts (reify atom) unfold follows in tt) in
      let r1 : size (r - S * τ) ≤ part 44 * sτ + part 1075 = both _ _ (lin (parts & rn & pt & sizes (r - p * t)) (reify atom) unfold follows in tt) (lin (parts & rn & pt & sizes (r - p * t)) (reify atom) unfold follows in tt) in
      let G = D - S * τ in
      let D1 : size D ≤ size G + sτ = both _ _ (lin (sizes G & sizes (S * τ) & c) (reify atom) unfold follows in tt) (lin (sizes G & sizes (S * τ) & c) (reify atom) unfold follows in tt) in
      let z1 : size (r - d') ≤ size z + u * size (r - d') = both _ _ (lin (zn & sizes (z - (r - d')) & sizes z) (reify atom) unfold follows in tt) (lin (zn & sizes (z - (r - d')) & sizes z) (reify atom) unfold follows in tt) in
      let G1 : size G ≤ size (r - d') + part 44 * sτ + part 1075 + part 52 * size D =
        both _ _ (lin (sizes (r - d') & sizes (r - S * τ) & r1 & sizes (d' - D) & dn) (reify atom) unfold follows in tt) (lin (sizes (r - d') & sizes (r - S * τ) & r1 & sizes (d' - D) & dn) (reify atom) unfold follows in tt) in
      let z₂0 : size z₂ ≡ z₂ = plain z₂ (lin (is₂ & O.abs_nonneg ℚ_algebra z) (reify atom) unfold follows in tt) in
      lin (top & G1 & D1 & z1 & is₂ & is₄ & z₂0 & P0 & O.abs_nonneg ℚ_algebra G & O.abs_nonneg ℚ_algebra (r - d')) (reify atom) unfold follows in tt

z2-pos : (z z₂ : ℚ) {za : ℚ} → z₂ ≡ za + za → za ≡ size z → 𝟘 ≤ z₂
z2-pos z z₂ is a = lin (is & a & O.abs_nonneg ℚ_algebra z) (reify atom) unfold follows in tt

-- The least of the two, of which one is the largest of three.
chosen : (M sτ e c w l₁ need most r : ℚ) → 𝟘 ≤ M → 𝟘 ≤ sτ → e ≤ l₁ → c ≤ l₁ → l₁ ≤ need → w ≤ need → (r ≡ need) ⊎ (r ≡ most)
    → Low M e sτ ⊎ (Low M c sτ ⊎ Low M w sτ) → Low M most sτ → M ≤ (nat 1 + part 40) * r + part 40 * sτ + part 700
chosen M sτ e c w l₁ need most r M0 s0 a b l d pick three top =
    let mid : Low M need sτ = elim three [
      | inl it ↦ lin (it & a & l) (reify atom) unfold follows in tt
      | inr (inl it) ↦ lin (it & b & l) (reify atom) unfold follows in tt
      | inr (inr it) ↦ lin (it & d) (reify atom) unfold follows in tt
    ] in
    let low : Low M r sτ = elim pick [ inl is ↦ subst (λ v. Low M v sτ) (sym is) mid | inr is ↦ subst (λ v. Low M v sτ) (sym is) top ] in
    lin (low & M0 & s0) (reify atom) unfold follows in tt

pub short-size-returns-clause-counted {𝓁} : short-size-returns-clause-counted-goal {𝓁}
short-size-returns-clause-counted k =
'''+chain(['e2','c3','z4','a2'])+'''    let least : Bound (power 436) k.smaller.result = picked k.smaller.ensures.one (picked k.larger-3.ensures.one (picked k.larger-2.ensures.one e2 (loosen {b = power 436} '''+n0+''' c3)) (loosen {b = power 436} '''+n0+''' z4)) a2 in
    ((least.0, lin least.1 (reify atom) unfold follows in tt), λ o q τ M sound holds (τ0, τ1, tn) (M0, top, which).
      let F = firsts o q k.args.s.now _ _ _ _ _ _ sound holds k.fields_of-s-u.is k.fields_of-s-w.is k.fields_of-s-d2.is '''+L[L.index('(k.ranges'):-1]+''' in
      let t = val k.args.time in
      let U = q.u * q.j in
      let W = q.w * q.j in
      let s = size U + size W in
      let s0 : 𝟘 ≤ s = lin (O.abs_nonneg ℚ_algebra U & O.abs_nonneg ℚ_algebra W) (reify atom) unfold follows in tt in
      let P0 : 𝟘 ≤ s * τ = lin (s0 ✕ τ0) (reify atom) unfold follows in tt in
      let near : size (t - τ) ≤ part 45 * τ = lin (tn & same_size (t - τ)) (reify atom) unfold follows in tt in
      let same-s : R.size U + R.size W ≡ s = ap₂ (λ x y. x + y) (same_size U) (same_size W) in
      let b1 : size q.b ≤ val k.larger.result = lin (k.larger.ensures.most.0 & k.size.ensures.number.1 & ap size holds.6.1) (reify atom) unfold follows in tt in
      let f1 : size q.f ≤ val k.larger.result = lin (k.larger.ensures.most.1 & k.size-2.ensures.number.1 & ap size holds.7.1) (reify atom) unfold follows in tt in
      let A = holds.8 in
      let a0 : 𝟘 ≤ q.a = lin sound.1.0 (reify atom) unfold follows in tt in
      let most = squared t τ τ0 τ1 near q.a (val k.args.s.now.cap) _ _ M (s * τ) P0 a0 (lin A.1 (reify atom) unfold follows in tt) k.by-3.ensures.close.1 k.by-most.ensures.close.1 top in
      let three : Low M (val k.by-ends.result) (s * τ) ⊎ (Low M (val k.by-change.result) (s * τ) ⊎ Low M (val k.double-way.result) (s * τ)) = elim which [
        | inl it ↦ inl (squared t τ τ0 τ1 near (size q.b) (val k.larger.result) _ _ M (s * τ) P0 (O.abs_nonneg ℚ_algebra q.b) b1 k.by.ensures.close.1 k.by-ends.ensures.close.1
            (subst (λ z. M ≤ z * τ * τ) (same_size q.b) it))
        | inr (inl it) ↦ inl (squared t τ τ0 τ1 near (size q.f) (val k.larger.result) _ _ M (s * τ) P0 (O.abs_nonneg ℚ_algebra q.f) f1 k.by.ensures.close.1 k.by-ends.ensures.close.1
            (subst (λ z. M ≤ z * τ * τ) (same_size q.f) it))
        | inr (inr (inl it)) ↦ inr (inl (changed t τ τ0 τ1 near U W _ _ _ _ _ M F.u_near F.w_near k.minus.ensures.near.1
            (k.double.ensures.number.1 ∙ ap (λ z. z + z) k.size-3.ensures.number.1) k.by-change.ensures.close.1 (subst (λ z. M ≤ nat 2 * z * τ) (same_size (W - U)) it)))
        | inr (inr (inr it)) ↦ inr (inr (meant t τ τ0 τ1 near U W ((2 // 1) * q.d * (q.j * q.j)) _ _ _ _ _ _ _ _ M F.u_near F.w_near F.d2_near k.plus.ensures.near.1 k.by-2.ensures.close.1 k.minus-2.ensures.near.1
            (k.double-2.ensures.number.1 ∙ ap (λ z. z + z) k.size-4.ensures.number.1) (k.double-way.ensures.number.1 ∙ ap (λ z. z + z) (sym (plain _ (z2-pos _ _ k.double-2.ensures.number.1 k.size-4.ensures.number.1))))
            (subst (λ z. M ≤ nat 4 * z) (same_size _) it)))
      ] in
      let pick : (val k.smaller.result ≡ val k.larger-3.result) ⊎ (val k.smaller.result ≡ val k.by-most.result) = elim k.smaller.ensures.one [ inl is ↦ inl (ap val is) | inr is ↦ inr (ap val is) ] in
      let all = chosen M (s * τ) (val k.by-ends.result) (val k.by-change.result) (val k.double-way.result) (val k.larger-2.result) (val k.larger-3.result) (val k.by-most.result) (val k.smaller.result) M0 P0
          k.larger-2.ensures.most.0 k.larger-2.ensures.most.1 k.larger-3.ensures.most.0 k.larger-3.ensures.most.1 pick three most in
      subst (λ z. M ≤ (nat 1 + part 40) * val k.smaller.result + part 40 * (z * τ) + part 700) (sym same-s) all)
''')
