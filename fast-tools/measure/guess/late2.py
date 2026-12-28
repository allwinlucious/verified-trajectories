import sys; sys.path[:0]=['/work/tests/checks','/work/tests/random']
import ctypes,math,random,time
from collections import Counter
from fractions import Fraction as Q
from multiprocessing import Pool
import stress_library as m
def go(a):
    seed,kind=a; rng=random.Random(seed); o,n=m.Library('/s/before/motion_shared'),m.Library('/r/motion_shared'); C=Counter(); ex=[]
    end=time.time()+50
    r=lambda x: float(f'{x:.2g}') if rng.random()<.5 else x
    while time.time()<end:
        v,a,j=r(10**rng.uniform(-.7,.7)),r(10**rng.uniform(0,1.7)),r(10**rng.uniform(1,3.3))
        if kind=='nojerk': j=math.inf
        pf=r(rng.uniform(-3,3)); vf,af=(0.,0.) if rng.random()<.3 else (r(rng.uniform(-.9,.9)*v), 0. if j==math.inf or rng.random()<.5 else r(rng.uniform(-.7,.7)*a))
        if j<math.inf and abs(vf)+af*af/2/j>v: af=0.
        c=('position',r(rng.uniform(-3,3)),0.,0.,pf,vf,af,v,a,j)
        for hop in range(4):
            k,t,_=n.plan(c)
            if k: C['refused %d'%k]+=1; ex.append(('refused',c)) ; break
            T=n.duration(t)[1]; k2,t2,_=o.plan(c); C['n']+=1
            if k2: C['old refused']+=1; break
            To=o.duration(t2)[1]
            if T>To*(1+1e-12)+1e-300:
                g=T/To-1 if To else 9
                name='>1e-3' if g>1e-3 else '>1e-6' if g>1e-6 else '>1e-9' if g>1e-9 else '>1e-11' if g>1e-11 else '>1e-12'
                C[name]+=1; ex.append((name,To,T,c))
            elif T<To*(1-1e-3): C['old longer 1e-3']+=1
            s=n.sample(t,rng.random()*T)[1]; c=(c[0],*s,*c[4:])
    return C,ex
if __name__=='__main__':
    jobs=[(s,k) for s in (1,2) for k in ('jerk','nojerk')]
    with Pool(4) as p: R=p.map(go,jobs)
    for k in ('jerk','nojerk'):
        C=sum((r[0] for r,jb in zip(R,jobs) if jb[1]==k),Counter()); print(k,dict(C))
        ex=[e for r,jb in zip(R,jobs) if jb[1]==k for e in r[1]]
        shown=Counter()
        for e in ex:
            shown[e[0]]+=1
            if shown[e[0]]<=4: print('  ',*e)
