import sys; sys.path[:0]=['/work/tests/checks','/work/tests/random']
import re
src=open('/s/scale2.py').read(); i=src.index("rng=random.Random(3)"); exec(src[:i])
rng=random.Random(int(sys.argv[1])); C=Counter(); bad=[]; import time; end=time.time()+40
while time.time()<end:
    v,a,j=10**rng.uniform(-.7,.7),10**rng.uniform(0,1.7),10**rng.uniform(1,3.3); pf=round(rng.uniform(-3,3),2)
    c=('position',rng.uniform(-3,3),0.,0.,pf,0.,0.,v,a,j); k,t,_=n.plan(c)
    if k: continue
    for hop in range(40):
        T=n.duration(t)[1]
        if not T: break
        s=n.sample(t,T*rng.random())[1]; c=(c[0],*s,*c[4:]); C['replans']+=1; k,t,_=n.plan(c)
        if k: C['refused']+=1; bad.append(c); break
for c in bad:
    r=[near(c,False)[0],near(c,True)[0]]; C['near %d scaled %d'%tuple(r)]+=1
    if C['near %d scaled %d'%tuple(r)]<4: print(r,float(m.least(c)),c)
print(C)
