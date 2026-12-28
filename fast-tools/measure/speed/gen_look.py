import re
n0="(lin tt (reify atom) unfold follows in tt)"
LT=lambda f:f"(lin ({f}) (reify atom) unfold follows in tt)"
BO=lambda f:f"both _ _ {LT(f)} {LT(f)}"
W1="k.fields_of-s-u.is k.fields_of-s-w.is k.fields_of-s-d2.is"
WD="(k.ranges-fields_of-s-u.s-u-high.0, k.ranges-fields_of-s-u.s-u-low.0, k.ranges-fields_of-s-w.s-w-high.0, k.ranges-fields_of-s-w.s-w-low.0, k.ranges-fields_of-s-d2.s-d2-high.0, k.ranges-fields_of-s-d2.s-d2-low.0)"
FU="(k.ranges-fields_of-s-u.s-u-high.0, k.ranges-fields_of-s-u.s-u-low.0)"
FWw="(k.ranges-fields_of-s-w.s-w-high.0, k.ranges-fields_of-s-w.s-w-low.0)"
HEAD={"away":f"    let L = looked k.args.s.now k.requires.0 _ _ _ _ _ _ {W1} {WD} in\n    let T : Bound (power 201) k.args.time = k.requires.1 in\n",
"past":f"    let Lu = pair_top k.args.s.now k.requires.0 true _ _ k.fields_of-s-u.is {FU} in\n    let Lw = pair_top k.args.s.now k.requires.0 false _ _ k.fields_of-s-w.is {FWw} in\n    let A = ends_top k.args.s.now k.requires.0 in\n    let T : Bound (power 201) k.args.time = k.requires.1 in\n",
"way":f"    let Lu = pair_top k.args.s.now k.requires.0 true _ _ k.fields_of-s-u.is {FU} in\n    let A = ends_top k.args.s.now k.requires.0 in\n    let T : Bound (power 201) k.args.time = k.requires.1 in\n"}
def lo(p,e): return f"loosen {{b = power {p}}} {n0} ({e})"
ST={"away":[
("v",64,"k.plus.result",lo(64,"sum_bound (size_bound L.u_top k.size.ensures.number) (size_bound L.w_top k.size-2.ensures.number) k.plus.ensures.near")),
("sp",267,"k.by-speeds.result",lo(267,"by_bound v T k.by-speeds.ensures.close")),
("f",270,"k.fused.result",lo(270,"fused_bound (const_top ends-is) sp (const_top least-is) k.fused.ensures.close")),
("m",900,"k.size-3.result","k.size-3.ensures.counted.0"),
("g",902,"k.fused-row.result",lo(902,"fused_bound (const_top way-is) m f k.fused-row.ensures.close")),
("xt",700,"k.args.x2","k.requires.2"),("yt",700,"k.args.slack","k.requires.3"),
],"past":[
("a",32,"k.plus.result",lo(32,"sum_bound A.0 A.1 k.plus.ensures.near")),
("h1",34,"k.by.result",lo(34,"by_bound (const_top half-is) a k.by.ensures.close")),
("h2",237,"k.by-half.result",lo(237,"by_bound h1 T k.by-half.ensures.close")),
("c",65,"k.minus.result",lo(65,"minus_bound Lu.0 Lw.0 k.minus.ensures.near")),
("p2",239,"k.plus-2.result",lo(239,"sum_bound c h2 k.plus-2.ensures.near")),
("l",65,"k.minus-2.result",lo(65,"minus_bound Lu.1 Lw.1 k.minus-2.ensures.near")),
("o",241,"k.plus-off.result",lo(241,"sum_bound p2 l k.plus-off.ensures.near")),
("oa",241,"k.size-3.result","size_bound o k.size-3.ensures.number"),
("y",444,"k.by-2.result",lo(444,"by_bound oa T k.by-2.ensures.close")),
("v",64,"k.plus-3.result",lo(64,"sum_bound (size_bound Lu.0 k.size.ensures.number) (size_bound Lw.0 k.size-2.ensures.number) k.plus-3.ensures.near")),
("sp",267,"k.by-speeds.result",lo(267,"by_bound v T k.by-speeds.ensures.close")),
("f",270,"k.fused.result",lo(270,"fused_bound (const_top tiny-is) sp (const_top least-is) k.fused.ensures.close")),
("m",900,"k.size-4.result","k.size-4.ensures.counted.0"),
("g",902,"k.fused-2.result",lo(902,"fused_bound (const_top speed-is) m f k.fused-2.ensures.close")),
],"way":[
("d",31,"k.double.result",lo(31,"double_bound A.0 k.double.ensures.number")),
("a",33,"k.plus.result",lo(33,"sum_bound d A.1 k.plus.ensures.near")),
("y1",236,"k.by.result",lo(236,"by_bound a T k.by.ensures.close")),
("y2",238,"k.by-bent.result",lo(238,"by_bound y1 (const_top third-is) k.by-bent.ensures.close")),
("g",63,"k.double-2.result",lo(63,"double_bound Lu.0 k.double-2.ensures.number")),
("q",240,"k.plus-2.result",lo(240,"sum_bound g y2 k.plus-2.ensures.near")),
("r",443,"k.by-2.result",lo(443,"by_bound q T k.by-2.ensures.close")),
]}
def chain(fn,ns):
    S={n:(p,v,e) for n,p,v,e in ST[fn]}; acc=[]
    def need(n):
        for w in re.findall(r"(?<![\w.-])[a-zA-Z]\w*(?![\w-]*[.])",S[n][2]):
            if w in S and w!=n and w not in acc: need(w)
        if n not in acc: acc.append(n)
    for n in ns: need(n)
    acc.sort(key=[x[0] for x in ST[fn]].index)
    return HEAD[fn]+"".join(f"    let {n} : Bound (power {S[n][0]}) {S[n][1]} = {S[n][2]} in\n" for n in acc)
F=lambda x:f"fine_bound {n0} {x}"
F2=lambda x,y:f"({F(x)}, {F(y)})"
P=lambda x,y:f"product_of {n0} {x} {y}"
PC=lambda x,y,z:f"({P(x,y)}, {F(z)})"
C=lambda c:f"(const_top {c}-is)"
sb=lambda b,i:f"(size_bound {b} k.size{i}.ensures.number)"
G={"away":[("plus",[],F2(sb("L.u_top",""),sb("L.w_top","-2"))),("by-speeds",["v"],P("v","T")),("fused",["sp"],PC(C("ends"),"sp",C("least"))),("fused-row",["m","f"],PC(C("way"),"m","f")),("minus",["xt"],F2("xt","L.d2_top")),("plus-2",["g","yt"],F2("g","yt"))],
"past":[("plus",[],F2("A.0","A.1")),("by",["a"],P(C("half"),"a")),("by-half",["h1"],P("h1","T")),("minus",[],F2("Lu.0","Lw.0")),("plus-2",["c","h2"],F2("c","h2")),("minus-2",[],F2("Lu.1","Lw.1")),("plus-off",["p2","l"],F2("p2","l")),("plus-3",[],F2(sb("Lu.0",""),sb("Lw.0","-2"))),("by-speeds",["v"],P("v","T")),("by-2",["oa"],P("oa","T")),("fused",["sp"],PC(C("tiny"),"sp",C("least"))),("fused-2",["m","f"],PC(C("speed"),"m","f"))],
"way":[("double",[],F("A.0")),("plus",["d"],F2("d","A.1")),("by",["a"],P("a","T")),("by-bent",["y1"],P("y1",C("third"))),("double-2",[],F("Lu.0")),("plus-2",["g","y2"],F2("g","y2")),("by-2",["q"],P("q","T"))]}
body=""; names=[]
for fn,gs in G.items():
    for g,c,e in gs:
        n=f"short-{fn}-{g}-requires"; names.append(n)
        body+=f"pub {n} {{𝓁}} : {n}-goal {{𝓁}}\n{n} k =\n{chain(fn,c)}    {e}\n\n"
consts=[("ends",4388757836872548352,"part 49 + part 50","nat 1"),("least",2512582389893159038,"part 466","nat 1"),("way",4422816309054537728,"part 41 * (nat 1 + (1 // 17))","nat 1"),("speed",4413809109799796736,"part 43 * (nat 1 + (1 // 17))","nat 1"),("tiny",4246894448610377728,"part 80","nat 1"),("half",4602678819172646912,"1 // 2","nat 1"),("third",4599676419421066581,"(1 // 3) - part 54","nat 1")]
cs="".join(f"abbrev {n} : Float\n{n} = bits {b}\n\n{n}-is : IsFinite {n} × ({l} ≤ val {n}) × ((𝟘 ≤ val {n}) × (val {n} ≤ {h}))\n{n}-is = (tt, unfold val computes in tt, (unfold val computes in tt, unfold val computes in tt))\n\n" for n,b,l,h in consts)
import os
extra=open("build/d/look_tail.antt").read() if os.path.exists("build/d/look_tail.antt") else ""
extra=extra.replace("NUM",n0); 
extra=re.sub(r"CHAIN\((\w+)(?:,([\w,]*))?\)\n",lambda m:chain(m[1],[x for x in (m[2] or "").split(",") if x]),extra)
extra=extra.replace("WORDS",W1+" "+WD).replace("FU",FU).replace("FW",FWw)
while True:
    t=re.sub(r"(LT|BO)\{([^{}]*)\}",lambda m: LT(m[2]) if m[1]=="LT" else "("+BO(m[2])+")",extra)
    if t==extra: break
    extra=t
names+=re.findall(r"^pub (short-\S+) ",extra,re.M)
imports=open("build/d/look_head.antt").read()
open("rattle/fast/proofs/ShortLook.antt","w").write(imports.replace("GOALS",",\n".join("    "+n+"-goal" for n in names)).replace("CONSTS",cs)+body+extra)
p="rattle/fast/proofs/Lib.antt"; s=open(p).read()
s=re.sub(r"pub from Rattle\.fast\.crate\.proofs\.ShortLook use\n(?:    .*\n)+","",s)
if "pub mod ShortLook" not in s: s=s.replace("pub mod ShortSize\n","pub mod ShortSize\npub mod ShortLook\n",1)
s=s.replace("pub from Rattle.fast.crate.proofs.ShortSize use","pub from Rattle.fast.crate.proofs.ShortLook use\n    "+",\n    ".join(names)+"\npub from Rattle.fast.crate.proofs.ShortSize use",1); open(p,"w").write(s)
