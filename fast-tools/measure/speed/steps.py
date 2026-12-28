# writes the answers of the `requires` goals of a straight line of rounded steps
T="(lin tt (reify atom) unfold follows in tt)"
def var(n): return n.replace('-','_')+"'"
def gen(fn, base, steps):
    """base: list of (var, term) that open the proof; steps: (name, op, a, b, bits)"""
    d={s[0]:s for s in steps}; out=[]
    def deps(n,acc):
        if n in d:
            for x in d[n][2:4]:
                if x: deps(x,acc)
            if n not in acc: acc.append(n)
        return acc
    ref=lambda x: var(x) if x in d else x
    def bound(n):
        _,op,a,b,bits=d[n]; A=ref(a); B=ref(b) if b else None
        if op=='pick': return f"    let {var(n)} = (chosen _ _ {A} (elim k.if-c-gt0.branch [ inl way ↦ inl (way.if-c-gt0.is, way.c-is) | inr way ↦ inr (way.if-c-gt0.is, way.c-is) ])).0 in\n"
        t={'sum':f"sum_bound {A} {B} k.{n}.ensures.near",'minus':f"minus_bound {A} {B} k.{n}.ensures.near",'by':f"by_bound {A} {B} k.{n}.ensures.close",'double':f"double_bound {A} k.{n}.ensures.number",'size':f"size_bound {A} k.{n}.ensures.number"}[op]
        return f"    let {var(n)} = loosen {{b = power {bits}}} {T} ({t}) in\n"
    for n,op,a,b,bits in steps:
        if op in ('size','pick'): continue
        need=[]
        for x in (a,b):
            if x: deps(x,need)
        need=[s[0] for s in steps if s[0] in need]
        s=f"pub {fn}-{n}-requires {{𝓁}} : {fn}-{n}-requires-goal {{𝓁}}\n{fn}-{n}-requires k =\n"+base+"".join(bound(m) for m in need)
        A=ref(a);B=ref(b) if b else None
        if op in('sum','minus'): s+=f"    (fine_bound {T} {A}, fine_bound {T} {B})\n"
        elif op=='double': s+=f"    fine_bound {T} {A}\n"
        else: s+=f"    product_of {T} {A} {B}\n"
        out.append(s)
    return "\n".join(out)
if __name__=='__main__':
    r=gen("group_check-roomy","    let (seen, Y) = k.requires in\n    let (B, F', E, e0, M, m0) = read_words k.args.s.now k.args.v.now seen in\n",
     [("by-square","by","B","B",202),("plus","sum","by-square","M",204),("by-loss","by","plus","small-48",254),("plus-2","sum","by-square","by-loss",256),("by","by","Y","Y",202),("plus-3","sum","by","E",204)])
    base="    let (seen, Y, S) = k.requires in\n    let (B, F', E, e0, M, m0) = read_words k.args.s.now k.args.v.now seen in\n    let P = (between k.args.p k.args.v.now.cap (inputs k.args.s.now k.args.v.now seen).2 k.if-not-p-p.is).0 in\n"
    o=gen("group_check-outlasts",base,
     [("by","by","P","P",82),("by-2","by","Y","Y",202),("plus","sum","by-2","E",204),("plus-square","sum","by","plus",206),
      ("plus-2","sum","S","B",102),("double","double","Y",None,101),("plus-3","sum","double","F'",103),("minus-left","minus","plus-2","plus-3",105),
      ("size","size","B",None,100),("plus-4","sum","S","size",102),("double-2","double","Y",None,101),("size-2","size","F'",None,100),("plus-5","sum","double-2","size-2",103),("plus-sizes","sum","plus-4","plus-5",105),
      ("by-3","by","P","plus-sizes",147),("plus-6","sum","plus-square","by-3",208),("plus-7","sum","plus-6","M",210),("by-loss","by","plus-7","small-48",260),("plus-8","sum","plus-square","by-loss",262),("by-4","by","P","minus-left",147)])
    base="    let (seen, S) = k.requires in\n    let (B, F', E, e0, M, m0) = read_words k.args.s.now k.args.v.now seen in\n"
    g=gen("group_check-outlasts_gap",base,
     [("size","size","B",None,100),("size-2","size","F'",None,100),("plus","sum","size","size-2",102),("plus-sizes","sum","plus","S",104),("plus-2","sum","B","F'",102),("minus","minus","plus-2","S",104),
      ("by","by","plus-sizes","small-48",153),("plus-c","sum","minus","by",155),("by-square","by","B","B",202),("plus-3","sum","by-square","E",204),("plus-4","sum","plus-3","M",206),("by-loss","by","plus-4","small-48",256),
      ("chosen","pick","plus-c",None,155),("by-2","by","chosen","chosen",312),("by-3","by","quarter","by-2",316),("plus-5","sum","by-3","E",318),("plus-6","sum","plus-5","by-loss",320)])
    print(r+"\n"+o+"\n"+g)
