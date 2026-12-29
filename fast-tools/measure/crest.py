"""The turn that crest_closely says, beside the convex waiting speed in 80 digits."""
import sys, ctypes, random, math
from decimal import Decimal as D, getcontext
from collections import Counter
getcontext().prec=80
sys.path[:0]=['fast-tools/measure','tests/random']
import draw, stress_direct as sd
lib=ctypes.CDLL(sys.argv[1]); seed=int(sys.argv[2]); n=int(sys.argv[3]); r=random.Random(seed)
def ask(q):
    b=(ctypes.c_double*12)()
    for i,x in enumerate(q[:9]): b[i+1]=x
    o=(ctypes.c_double*200)(); c=lib.fast_crest(b,o); return c,list(o)
def shake(x,k):
    return x*(1+r.choice([0,0,1,-1,3,-3,1e3,-1e4,1e6])*2.0**-52) if k else x
def one():
    k=r.random()
    if k<.45: q=sd.edge(r); u,b,w,f,v,a,j=map(float,q)
    elif k<.6:
        a=r.choice([1.,2.,4.]); j=r.choice([1.,2.,.5]); v=1000.; f=r.choice([a,a/4,a/2,r.randint(1,16)*a/16]); b=r.uniform(-a,a) if r.random()<.5 else round(r.uniform(-a,a)*8)/8
        # the waiting speed at -f is next to 0, with a hold
        ra=a*f/2-f*f; w=(ra+f*f/2)/j; u=w-r.choice([r.uniform(0,3)*a*a,r.randint(0,40)/8])/j
        if r.random()<.5: u,b,w,f=w,-f,u,-b
        if r.random()<.5: u,b,w,f=-u,-b,-w,-f
    else:
        a=10**r.uniform(-3,3); j=10**r.uniform(-3,5); v=1e5; b=r.uniform(-a,a); f=r.uniform(-a,a); m=a*a/j*10**r.uniform(-3,2); u=r.uniform(-m,m); w=r.uniform(-m,m)
        v=max(min(1e8,100*(m+a*a/j)),1e-3)
    s=r.random()<.7
    return 0.,shake(u,s),shake(b,s),r.uniform(-10,10),shake(w,s),shake(f,s),v,max(a,abs(shake(b,0)),abs(f))*(1+2**-40 if s else 1),j
c=Counter(); worst=D(0)
for _ in range(n):
    q=one(); code,o=ask(q)
    if code: c['code',code]+=1; continue
    P,U,B,PF,W,F,V,A,J=map(D,q)
    for i,sg in ((0,1),(8,-1)):
        if o[i]==-5: continue
        x,sure,x2,sure2,back,lens=o[i:i+6]
        l,b,rr,f=sg*U*J-B*B/2,sg*B,sg*W*J-F*F/2,sg*F
        if back: l,rr,b,f=rr,l,-f,-b
        e=rr-l
        if e<0: c['e<0']+=1; continue
        end=(b*b-e).sqrt() if lens else D(0)
        def g(z):
            t=e+z*z; p=A if t>A*A else t.sqrt()
            return rr+z*z-p*z/2
        def slope(z):
            t=e+z*z
            if t>A*A: return 2*z-A/2
            p=t.sqrt(); return 2*z-(p+z*z/p)/2 if p else z
        mass=abs(U*J)+abs(W*J)+B*B/2+F*F/2
        size=4*abs(PF-P)*J*J+3*mass*(abs(B)+abs(F)); slack=D('1e-21')*(size+mass*(A+e/A))
        if not sure and not sure2 and c['shown']<4: c['shown']+=1; print('unsure',q,sg,'x',x,'g(f)',float(g(f)),'slope',float(slope(f)),'end',float(end),'r',float(rr),'e',float(e))
        if not sure: c['unsure', 'old sure' if sure2 else 'old unsure']+=1; continue
        # the last root z of g at most f, by bisection above the least g
        lo,hi=D(0),f
        if slope(f)>0:
            for _ in range(200):
                m=(lo+hi)/2
                if slope(m)>0: hi=m
                else: lo=m
            least=hi
        else: least=f
        root=None
        if g(least)<0 and g(f)>0:
            lo,hi=least,f
            for _ in range(230):
                m=(lo+hi)/2
                if g(m)>0: hi=m
                else: lo=m
            root=hi
        if x<=0:
            ok = root is None or root<=end
            c['none',ok, bool(sure2)]+=1
            if not ok: print('WRONG none',q,sg,root,end,g(f),x2,sure2)
        else:
            z=D(x); ok=z<f and z>=end
            # what grows after -z or falls before it: doubled, 4 times the area
            m0=min(z,root) if root is not None else (z if g(f)>0 else z); 
            pos=D(0)
            if root is not None: area=abs(z-root)*max(abs(g(z)),abs(g((z+root)/2)))
            elif g(f)<=0: area=(f-z)*max(abs(g(f)),abs(g(z)))+ (max(g(z),D(0)))*f
            else: area=D(0) if g(least)>=0 else D(1)
            # a dip below the root that is no more than the slack counts as well
            if root is None and g(f)>0 and g(least)>=0: area=D(0)
            worst=max(worst,4*area/slack); ok=ok and 4*area<=slack
            c['turn',ok,bool(sure2)]+=1
            if not ok: print('WRONG turn',q,sg,x,root,end,float(4*area/slack),x2,sure2)
print(dict(c)); print('worst share of the slack',float(worst))
