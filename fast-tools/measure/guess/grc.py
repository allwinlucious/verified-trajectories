import json,os,math
from collections import Counter
S=os.environ['S']
C=Counter(); w=[0,0]; ex=[]
for s in (1,2):
    a=json.load(open(f'{S}/gr-before-{s}.json')); b=json.load(open(f'{S}/gr-lib-{s}.json'))
    for x,y in zip(a,b):
        k='jerk' if len(x)>4 and x[4] else 'plain'
        if y[1]!=x[1]: C[k,x[1]+' -> '+y[1]]+=1; ex.append((s,k,x[:3],y[1],y[5:])); continue
        if y[1]!='ok': C[y[1]]+=1; continue
        w=[max(p,q) for p,q in zip(w,y[3])]
        g=y[2]/x[2]-1
        C[k,'same' if abs(g)<=1e-12 else 'longer 1e%d'%round(math.log10(g)) if g>0 else 'shorter']+=1
print(C,w); [print(str(e)[:400]) for e in ex[:8]]
