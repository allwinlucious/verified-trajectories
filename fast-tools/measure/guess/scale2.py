import sys; sys.path[:0]=['/work/tests/checks','/work/tests/random']
import ctypes, math, random, stress_library as m
from collections import Counter
from fractions import Fraction as Q
class Req(ctypes.Structure): _fields_=[('control',ctypes.c_uint32),('s',ctypes.c_double*3),('t',ctypes.c_double*3),('l',ctypes.c_double*5)]
class Mo(ctypes.Structure): _fields_=[('row',ctypes.c_uint32),('flip',ctypes.c_uint32),('w',ctypes.c_double*13),('lead',ctypes.c_uint32),('down',ctypes.c_uint32),('way',ctypes.c_double*6)]
f=ctypes.CDLL('/r/fast_shared'); o=m.Library('/s/before/motion_shared'); n=m.Library('/r/motion_shared')
def ask(d,v0,a0,vf,af,v,a,j):
    q=Req(0,(ctypes.c_double*3)(0,v0,a0),(ctypes.c_double*3)(d,vf,af),(ctypes.c_double*5)(v,a,j,0,0)); r=Mo(); k=ctypes.c_uint32()
    c=f.fast_raised_plan(ctypes.byref(q),ctypes.byref(r),ctypes.byref(k)); w=list(r.w); s=-1 if r.flip else 1
    return c,(2*w[8]+2*w[9]+w[10]+w[11]+w[12]-s*a0+s*af)/w[6] if not c else None
def near(c,unit):
    _,p,v0,a0,pf,vf,af,v,a,j=c; d=pf-p; t=4*((abs(d)/j)**(1/3)+math.sqrt((abs(v0)+abs(vf))/j)+(abs(a0)+abs(af))/j)
    if not t: return ask(d,v0,a0,vf,af,v,a,j)
    A=min(a,max((abs(a0)+abs(af)+j*t)*.5*1.000001,1e-6 if not unit else 0)); V=min(v,max((abs(v0)+abs(vf)+A*t)*.5*1.000001,1e-6 if not unit else 0))
    if not unit: return ask(d,v0,a0,vf,af,V,A,j)
    T=2.**round(math.log2(t/4)); L=2.**round(math.log2(j*T**3))
    r=ask(d/L,v0*T/L,a0*T*T/L,vf*T/L,af*T*T/L,V*T/L,A*T*T/L,j*T**3/L); return r[0],r[1]*T if r[1] is not None else None
rng=random.Random(3); C=Counter(); shown=Counter(); import time; end=time.time()+45
def judge(name,c,T,least):
    if T is None: C[name,'refused']+=1; return 1
    g=T/least-1; w='ok' if g<=1e-12 else 'longer 1e%d'%math.ceil(math.log10(g)); C[name,w]+=1; return w!='ok'
while time.time()<end:
    v,a,j=10**rng.uniform(-.7,.7),10**rng.uniform(0,1.7),10**rng.uniform(1,3.3); pf=round(rng.uniform(-3,3),2)
    kind=rng.choice(('to rest','moving')); vf=0. if kind=='to rest' else rng.uniform(-.8,.8)*v
    c=('position',rng.uniform(-3,3),0.,0.,pf,vf,0.,v,a,j)
    k,t,_=o.plan(c)
    if k: continue
    T=o.duration(t)[1]; s=o.sample(t,T-10**rng.uniform(-9,-2)*min(T,1))[1]; c=(c[0],*s,*c[4:])
    k,t,_=o.plan(c); 
    if k: continue
    L=m.least(c)
    if not L or L==m.INF: continue
    L=float(L); x=ask(c[4]-c[1],*c[2:4],*c[5:])[1]; y=near(c,True)[1]; z=near(c,False)[1]
    judge(kind+' plain',c,x,L); judge(kind+' near',c,z,L)
    if judge(kind+' near+scaled',c,y,L):
        shown[kind]+=1
        if shown[kind]<4: print(y,L,c)
for k,n_ in sorted(C.items()): print(n_,*k)
