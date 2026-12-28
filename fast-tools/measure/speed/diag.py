p='rattle/fast/src/group.rt';s=open(p).read()
s=s.replace("            None => Err(why::CHECK),\n        };\n    }\n    if m.fit != 0 {","            None => Err(alone_why(k, time, span)),\n        };\n    }\n    if m.fit != 0 {")
s=s.replace("    let Some((v, at)) = past_wait(&k.s, m, span) else {\n        return Err(why::BLOCKED);","    let Some((v, at)) = past_wait(&k.s, m, span) else {\n        return Err(100 + m.side * 10 + m.fit);")
s=s.replace("(at.why != 0) | (at.ends != 0) {\n        return Err(why::TIE);","(at.why != 0) | (at.ends != 0) {\n        return Err(200);")
s=s.replace("Err(why::BLOCKED) },\n        Err(code)","Err(300 + m.fit) },\n        Err(code)")
s+='''
fn alone_why(k: &Known, time: f64, span: f64) -> u32 {
    let r = row(k);
    let r = turned(k.v.back, &if k.at.ends == 2 { r } else { settled(&k.v, span, &r) });
    let q = Move { time, cap: 0.0, mix: if k.v.down { 0.0 } else { 1.0 }, low: r, high: r, apart: 0, kinds: 2 };
    16 + strays_alone(&k.s, &k.v, time, span, &q) + 16 * k.at.ends
}
'''
open(p,'w').write(s)
