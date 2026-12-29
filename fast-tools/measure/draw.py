"""Requests of the two kinds and the ordinary ones: rows p v a P V A vm am jm least-or-0."""
import sys, random, math
sys.path[:0]=['tests/random','tests/checks']
import stress_direct as sd
from decimal import Decimal as D
def edges(n, seeds=(1,2,3)):
    out=[]
    for s in seeds:
        for k,(d,*n9),t in sd.moves(s,n,True):
            u,b,w,f,v,a,j=n9
            out.append((0.,u,b,d,w,f,v,a,j,t,k))
    return out
def still(n, seed=1):
    r=random.Random(seed); out=[]
    while len(out)<n:
        v,a,j=(r.uniform(1,10),r.uniform(.5,5),r.uniform(1,20)) if r.random()<.6 else (r.choice([1.,2.,5.,100.]),r.choice([.5,1.,2.,4.]),r.choice([1.,2.,5.,10.]))
        s=r.choice([-1,1])
        round_=r.random()<.4
        w=r.uniform(-v,v); f=r.uniform(-a,a); p=r.uniform(-10,10)
        if round_: w,f,p=round(w*8)/8,round(f*8)/8,round(p*8)/8
        if a*a/2/j>v or abs(w)+f*f/2/j>v: continue
        out.append((0.,0.,s*a,p,w,f,v,a,j,0.,'still'))
    return out
