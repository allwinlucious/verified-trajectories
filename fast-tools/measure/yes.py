"""yes.py LIB SEED N JOBS [ask|clear|group|rest]: a known motion ends within .7495 of the errors; is a time later by more than the tolerance called
unbeaten? `ask` is the full test, `clear` the look at one stretch, and `group` that look with the errors of a joint of a group, `rest` from rest to
rest."""
import sys, ctypes, random, math, multiprocessing as mp
from collections import Counter
from decimal import Decimal as D, getcontext
getcontext().prec=50
def motion(r,group=False):
    form=r.randrange(7); k=r.choice([4,8,16,10])
    g=(lambda m: r.randint(-int(m*k),int(m*k))/k) if r.random()<.6 else (lambda m: r.uniform(-m,m))
    a=r.choice([1.,2.,4.,r.uniform(.5,5)]); j=r.choice([1.,2.,.5,5.,r.uniform(.5,50)]); s=r.choice([1,-1]); u=g(r.choice([.5,4,20]))*r.choice([1,1,0])
    b=max(-a,min(a,g(a)*r.choice([1,1,0])+0.)); f=max(-a,min(a,g(a)*r.choice([1,1,0])))
    if r.random()<.15: b=r.choice([a,-a])
    if r.random()<.15: f=r.choice([a,-a])
    if r.random()<.1: f=b
    if form<=2:                                  # one peak
        if form==1: b,f=-abs(b),-abs(f)          # it may be below 0
        lo=max(b,f); p=r.choice([a,lo,lo,0. if lo<=0 else lo,f/3 if f/3>=lo else lo,lo+(a-lo)*r.random()*r.choice([1,1e-3,1e-7]),max(lo,-10**r.uniform(-9,-2))])
        h=r.choice([0,r.random()*3,r.randint(0,16)/8]) if p==a else 0.
        P=[(D(p)-D(b),1),(D(h),0),(D(p)-D(f),-1)]
    else:
        p=r.choice([a,max(b,g(a))]); z=r.choice([a,max(-f,g(a))])
        if p+z<0: return None
        h=r.choice([0,r.random()*3,r.randint(0,16)/8]) if p==a else 0.; kk=r.choice([0,r.random()*3,r.randint(0,16)/8]) if z==a else 0.
        c=r.choice([0,0,r.random()*5]) if p>=0 and z>=0 else 0.
        P=[(D(p)-D(b),1),(D(h),0)]+([(D(p),-1),(D(c),0),(D(z),-1)] if c else [(D(p)+D(z),-1)])+[(D(kk),0),(D(z)+D(f),1)]
    x,v,q,T=D(0),D(s*u),D(s*b),D(0); J=D(j); top=abs(v)
    for t,d in P:
        t/=J; d=s*d*J
        if t<0: return None
        if d and 0<-q/d<t: top=max(top,abs(v-q*q/d/2))
        x+=v*t+q*t*t/2+d*t**3/6; v+=q*t+d*t*t/2; q+=d*t; T+=t; top=max(top,abs(v))
    if T<=D('1e-4'): return None
    b,f=s*b,s*f
    settle=max(top,abs(D(s*u)+D(b)*abs(D(b))/J/2),abs(v-D(f)*abs(D(f))/J/2))
    vm=r.choice([float(settle)*(1+1e-9)+1e-6,100.+float(settle),float(settle)*(1+1e-12)+1e-9])
    size=min(D(vm),abs(D(s*u))+abs(v)+(D(b)**2+D(f)**2)/J); row=D('.7495')*size/2**43; far=row*T
    if group:                                    # the acceleration that the time alone says, times it
        slack=min(D(a),max(abs(D(b)),abs(D(f)),2*abs(v-D(s*u))/T,4*abs(x-(D(s*u)+v)/2*T)/T**2))*T
        row=D('.7495')*min(slack,D(vm))/2**43; far=D('.7495')*min(slack/2**42+(abs(D(s*u))+abs(v))/2**50,D(vm)/2**42)*T
    e1,e2=r.choice([(1,1),(1,-1),(-1,1),(-1,-1),(0,0),(r.uniform(-1,1),1),(r.uniform(-1,1),-1),(1,r.uniform(-1,1)),(-1,r.uniform(-1,1)),(0,1),(1,0)])
    w=float(v+D(e1)*row); d=float(x+D(e2)*far)
    if not math.isfinite(w) or abs(D(w)-v)>row*D('1.0005') or abs(D(d)-x)>far*D('1.0005') : return None
    return (0.,s*u,b,d,w,f,vm,a,j),T
def rest(r):
    """From rest to rest in a group: the known motion ends with a small speed instead."""
    a=r.choice([1.,2.,r.uniform(.5,5)]); j=r.choice([1.,.5,5.,r.uniform(.5,50)]); s=r.choice([1,-1]); J=D(j)
    p=D(r.choice([a,a*r.random(),a*10**r.uniform(-4,0)])); full=p==D(a); h=D(r.choice([0,r.random()*3])) if full else D(0); c=D(r.choice([0,r.random()*5]))
    T=(4*p+2*h+c)/J; top=p*(p+h)/J; way=top*(2*p+h+c)/J; vm=float(top)*r.choice([1+1e-9,3.,100.])
    slack=min(D(a),4*way/T**2)*T; row=D('.7495')*min(slack,D(vm))/2**43; far=D('.7495')*min(slack,D(vm))/2**42*T
    e1,e2=r.choice([(1,1),(1,-1),(-1,1),(-1,-1),(0,1),(r.uniform(-1,1),1),(1,0)])
    z=p-D(e1)*row*D('.999')*J/(2*p+h)
    if z>D(a) or z<0 or T<=D('1e-4'): return None
    # Up p, h, p, on for c, down z, h, z.
    v,x,T,q=D(0),D(0),D(0),D(0)
    for t,d in ((p,1),(h,0),(p,-1),(c,0),(z,-1),(h,0),(z,1)):
        t/=J; d=d*J; x+=v*t+q*t*t/2+d*t**3/6; v+=q*t+d*t*t/2; q+=d*t; T+=t
    d=float(x+D(e2)*far)
    if abs(v)>row or abs(D(d)-x)>far*D('1.0005'): return None
    return (0.,0.,0.,s*d,0.,0.,vm,a,j),T
def job(x):
    path,seed,n,how=x; r=random.Random(seed); lib=ctypes.CDLL(path); ask=getattr(lib,{'ask':'fast_ask','clear':'fast_clear','group':'fast_group_clear','rest':'fast_group_clear'}[how]); ask.argtypes=[ctypes.c_void_p,ctypes.c_double]
    b=(ctypes.c_double*12)(); c=Counter(); bad=[]
    while c['asked']<n:
        m=rest(r) if how=='rest' else motion(r,how=='group')
        if not m: continue
        q,T=m; b[1:10]=q; late=T*(1+D(2)**-38)+D(2)**-40
        for i,extra in enumerate((D('1e-3'),D(1),D(100),D('1e8'))):
            t=float(T+(late-T)*(1+extra))
            y=ask(b,t)
            if y==256: c['refused input']+=1; break
            if y: c['WRONG']+=1; bad.append((q,float(T),t))
        else:
            c['asked']+=1
            y=ask(b,float(T)); c['yes at its own time']+=y; c['yes just below']+=ask(b,float(T*(1-D('1e-9'))))
    return c,bad[:5]
if __name__=='__main__':
    path,seed,n,jobs=sys.argv[1],sys.argv[2],int(sys.argv[3]),int(sys.argv[4]); how=(sys.argv+['ask'])[5]; c=Counter()
    with mp.Pool(jobs) as p:
        for d,bad in p.imap_unordered(job,[(path,f'{seed}.{i}',n//(4*jobs),how) for i in range(4*jobs)]):
            c.update(d); [print('WRONG',b) for b in bad]
    print(dict(c))
