"""beside.py LIB SECONDS SEED: targets set at 0.3 to 1.6 of the row beside the end of a short motion. No answer may be longer than a short motion that lands."""
import sys, random, time, math
sys.path.insert(0,"build/d"); sys.path.insert(0,"tests/checks")
import check_fast_group as c, declined as d
from decimal import Decimal as D
P=c.Planner(sys.argv[1]); rng=random.Random(int(sys.argv[3])); end=time.time()+float(sys.argv[2])
INF=float("inf"); n=0; T={}
def size(lo,hi): return math.exp(rng.uniform(math.log(lo),math.log(hi)))*rng.choice((-1,1))
bad=0
while time.time()<end:
    jerk=rng.random()<.75; wide=rng.random()<.5
    if wide: v,a,j=[abs(size(1e-2,1e4)) for _ in range(3)]
    else: v,a,j=rng.uniform(.5,3),rng.uniform(1,10),rng.uniform(10,100)
    if not jerk: j=INF
    pick=lambda m: rng.choice((0.0,rng.uniform(-.9,.9)*m,max(-m,min(m,size(1e-6*m,m)))))
    u,w=pick(v),pick(v); b,f=(pick(a),pick(a)) if jerk else (0.0,0.0)
    if rng.random()<.3: w=u+size(1e-9*v,1e-1*v)
    if jerk and rng.random()<.3: f=b+size(1e-6*a,1e-1*a)
    if jerk and rng.random()<.3: k=j if f>b else -j; t=abs(f-b)/j; w=u+b*t+k*t*t/2
    if max(abs(w),abs(u))>.95*v or abs(f)>a or (jerk and max(abs(u+b*abs(b)/2/j),abs(w-f*abs(f)/2/j))>.95*v): continue
    q=c.joint([0.0,u,b,0.0,w,f,v,a,j])
    # the end of each short motion, from the function that measures the miss
    best=[]
    for g in range(3):
        pass
    ends=ends_of=d.ends(q)
    if not ends: continue
    what,t,x=rng.choice(ends)
    q.target.p=float(x)
    if q.target.p==0 and x!=0: continue
    rv,rx=d.row(D(q.target.p),D(u),D(w),D(b),D(f),D(v),D(a),t) if jerk else (0,(2*abs(D(w)-D(u))+abs(D(u))+abs(D(w)))*t/2**53)
    q.target.p=float(x+rx*D(rng.choice((-1,1))*rng.uniform(.3,1.6)))
    k=rng.choice((1,2)); J=(c.Joint*k)(*[q]*k)
    for raised in (False,):
        code,A=P.plan(J,jerk,raised=raised); n+=1
        lands=[r for r in d.short(q) if r[2]<=1]; key=(jerk,bool(lands),code); T[key]=T.get(key,0)+1
        if code==0 and lands:
            s=min(r[1] for r in lands)
            if D(A[0].time)>s and D(math.nextafter(A[0].time,0))>=s:
                bad+=1
                if bad<4: print("LONGER",A[0].time,[("%s %.17g %.4g"%r) for r in lands],[getattr(z,m) for z in (q.current,q.target) for m in "pva"],v,a,j)
print(n,"asked,",bad,"answers longer than a short motion that lands;",{("jerk" if k[0] else "none","lands" if k[1] else "beside",k[2]):x for k,x in sorted(T.items())})
