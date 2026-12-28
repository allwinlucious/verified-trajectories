"""declined.py LIB REQUESTS SEED [cases]: which requests lost their answer against before/fast.so, and whether a joint's short motion
really ends within the table's row for groups (60 digits), or how far beside it."""
import sys, random
sys.path.insert(0, "tests/checks")
import check_fast_group as c
from decimal import Decimal as D, getcontext
getcontext().prec = 60
INF = float("inf")
def row(d,u,w,b,f,v,a,T):
    if T == 0: return D(0), D(0)
    P = min(a, max(abs(b), abs(f), 2*abs(w-u)/T, 4*abs(2*d-(u+w)*T)/(T*T)))
    return min(P*T, v)/2**43, min(P*T*T/2**42+(abs(u)+abs(w))*T/2**50, v*T/2**42)
def short(q):
    """(what, time, miss / allowed) of the short motions; `allowed` 0 counts as 1e-300."""
    s,t,l=q.current,q.target,q.limits
    d=D(t.p-s.p); u,b,w,f,v,a=[D(x) for x in (s.v,s.a,t.v,t.a,l.v_max,l.a_max)]; e=D("1e-300"); out=[]
    if l.j_max==INF:
        c_=abs(w-u); return [("ramp",c_/a,abs((u+w)*c_/2-a*d)/((2*c_+abs(u)+abs(w))*c_/2**53+e))]
    j=D(l.j_max); T=abs(f-b)/j; k=j if f>b else -j
    un=u+b*T+k*T*T/2; x=u*T+b*T*T/2+k*T**3/6; rv,rx=row(d,u,w,b,f,v,a,T)
    out.append(("ramp",T,max(abs(un-w)/(rv+e),abs(x-d)/(rx+e))))
    for g in (1,-1):
        U,B,W,F_,X=g*u,g*b,g*w,g*f,g*d
        G=j*(W-U)+(B*B+F_*F_)/2; m=max(B,F_)
        if G<m*m: continue
        p=min(G.sqrt(),a); h=(G/a-a)/j if G>a*a else D(0)
        x,y,z=D(0),U,B
        for n,s_ in (((p-B)/j,j),(h,D(0)),((p-F_)/j,-j)):
            x+=y*n+z*n*n/2+s_*n**3/6; y+=z*n+s_*n*n/2; z+=s_*n
        T=(2*p-B-F_)/j+h; rv,rx=row(d,u,w,b,f,v,a,T)
        out.append(("turn",T,abs(x-X)/(rx+e)))
    return out
def ends(q):
    """(what, time, way) of the short motions that keep the acceleration limit."""
    s,t,l=q.current,q.target,q.limits
    u,b,w,f,v,a=[D(x) for x in (s.v,s.a,t.v,t.a,l.v_max,l.a_max)]; out=[]
    if l.j_max==INF: T=abs(w-u)/a; return [("ramp",T,(u+w)*T/2)]
    j=D(l.j_max); T=abs(f-b)/j; k=j if f>b else -j
    if abs(u+b*T+k*T*T/2-w)<=row(u*T+b*T*T/2+k*T**3/6,u,w,b,f,v,a,T)[0]: out.append(("ramp",T,u*T+b*T*T/2+k*T**3/6))
    for g in (1,-1):
        U,B,W,F_=g*u,g*b,g*w,g*f; G=j*(W-U)+(B*B+F_*F_)/2; m=max(B,F_)
        if G<m*m: continue
        p=min(G.sqrt(),a); h=(G/a-a)/j if G>a*a else D(0); x,y,z=D(0),U,B
        for n,s_ in (((p-B)/j,j),(h,D(0)),((p-F_)/j,-j)): x+=y*n+z*n*n/2+s_*n**3/6; y+=z*n+s_*n*n/2; z+=s_*n
        out.append(("turn",(2*p-B-F_)/j+h,g*x))
    return out
def least(joints): return [min(short(q),key=lambda r:r[2]) for q in joints]
def main():
    new,old=c.Planner(sys.argv[1]),c.Planner("build/d/before/fast.so")
    if sys.argv[4:]:
        n=0
        for fault,jerk,joints,wrong,declined in c.read_cases():
            n+=1
            a,b=new.plan(joints,jerk,raised=False)[0],old.plan(joints,jerk,raised=False)[0]
            if a and not b: print("case",n,fault,"now",a,["%s T %.3g off %.3g"%r for r in least(joints)])
        return
    rng=random.Random(int(sys.argv[3])); count=int(sys.argv[2])
    for jerk in (True,False):
        for n in (2,7):
            total=both=lost=0; near=[]; asked=0
            while asked<count:
                joints=(c.Joint*n)(*(c.joint(c.fresh(rng,"through",jerk,i==0)) for i in range(n)))
                code,answers=old.plan(joints,jerk)
                if code: continue
                at=rng.random()*answers[0].time
                for q,r in zip(joints,answers): q.current=c.State(*c.along(q,r,at))
                asked+=1
                a,b=new.plan(joints,jerk)[0],old.plan(joints,jerk)[0]
                both+=b!=0
                if a and not b: lost+=1; near.append(min(r[2] for r in least(joints)))
            near=sorted(map(float,near)); lands=sum(x<=1 for x in near)
            print("jerk limit   " if jerk else "no jerk limit",n,"joints:",asked,"asked,",both,"without an answer before,",lost,"more now; of these a short motion lands in",lands,"; the others are off by",["%.3g"%x for x in near if x>1][:12],"...",["%.3g"%x for x in near[-3:]])
if __name__ == "__main__": main()
