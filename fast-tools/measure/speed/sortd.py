import re,collections,math
c=collections.Counter()
for l in open("build/d/drawn.txt"):
    m=re.match(r"longer: ours (\S+) drawn (\S+) misses.*request (.*)$",l)
    if m and len(m[3].split())==9:
        x=[float(v) for v in m[3].split()]; t=float(m[2]); r=float(m[1])/t-1
        c[("same" if x[2]*x[5]>0 else "zero" if x[2]*x[5]==0 else "opposite"),"t~1e%d"%math.floor(math.log10(t)),"far" if r>.01 else "near"]+=1
for k,v in sorted(c.items()): print(v,*k)
