"""survey.py LIB.. -- SEED N JOBS: each kind of request, refusals by code, answers longer than the least time of the exact solver or wrong words."""
from fractions import Fraction as F
import sys, ctypes, random, math, subprocess, multiprocessing as mp, os
from collections import Counter
sys.path[:0]=['fast-tools/measure','tests/random','tests/checks']
import stress_direct as sd, draw
KINDS=('edge','ends','still','eighths','tenths','phases','ordinary','tiny','at limit','steep','turning','library','way','far','scaled')
def grid(r,m,k=8): return r.randint(-m*k,m*k)/k
ASK=[]; LIB=[]
def library(r):
    import stress_library as m
    while not LIB: LIB.extend(x[1:] for x in m.draw(r,64) if x[0]=='position' and all(map(math.isfinite,x[1:])) and min(x[7:])>1e-6 and max(x[7:])<1e9 and abs(x[1])<1e12 and abs(x[4])<1e12)
    p,u,b,d,w,f,v,a,j=LIB.pop(); return p,u,b,d,w,f,v,a,j
def way(r):   # a rounded state on the way of the answer to an ordinary or a round request
    q=make(r,r.choice(('ordinary','eighths','edge','turning')))
    if not q or not valid(q): return None
    q=tuple(map(float,q)); code,t=ASK[0](q)
    if code or not t: return None
    o=ASK[0].o; p,z,h,k,c=o[9:14]; s=-1 if ctypes.cast(o,ctypes.POINTER(ctypes.c_uint32))[1] else 1; j=q[8]
    P=[((p-s*q[2])/j,s*j),(h/j,0.)]+([(p/j,-s*j),(c/j,0.),(z/j,-s*j)] if c else [((p+z)/j,-s*j)])+[(k/j,0.),((z+s*q[5])/j,s*j)]
    left=t*r.choice((r.random(),r.random(),10**r.uniform(-6,0))); at=t-left; x,u,b=q[:3]
    if r.random()<.3: at=sum(e for e,_ in P[:r.randrange(1,len(P))])    # where a phase ends
    for e,g in P:
        e=max(0.,min(e,at)); at-=e; x+=u*e+b*e*e/2+g*e**3/6; u+=b*e+g*e*e/2; b+=g*e
    return x,max(-q[6],min(q[6],u)),max(-q[7],min(q[7],b)),*q[3:]
def make(r,kind):
    if kind=='library': return library(r)
    if kind=='way': return way(r)
    if kind in('far','scaled'):
        q=make(r,r.choice(('ordinary','eighths','edge','turning','at limit','phases')))
        if not q: return None
        if kind=='far': x=r.choice((-1,1))*10**r.uniform(0,6); return (q[0]+x,*q[1:3],q[3]+x,*q[4:])
        m,t=2.**r.randint(-12,12)*r.choice((1,r.uniform(1,2))),r.choice((1.,2.**r.randint(-4,4)))
        return tuple(x*m*t**e for x,e in zip(q,(0,1,2,0,1,2,1,2,3)))
    if kind=='edge': 
        u,b,w,f,v,a,j=map(float,sd.edge(r)); return ends_of(r,u,b,w,f,v,a,j,True)
    if kind=='ends':
        return ends_of(r,*map(float,sd.state(r,False)),False)
    if kind=='still': return draw.still(1,r.random())[0][:9]
    if kind in('eighths','tenths'):
        k=8 if kind=='eighths' else 10
        a=r.choice([.5,1.,2.,3.,4.,5.]); j=r.choice([.5,1.,2.,5.,10.,20.]); v=r.choice([1.,2.,3.,5.,10.,100.])
        z=lambda x:x if r.random()<.75 else 0.
        w=min(v,4)
        return 0.,z(grid(r,int(w),k)),z(r.choice([a,-a,grid(r,int(a) or 1,k)])),grid(r,r.choice([1,5,40]),k),z(r.choice([v,-v,grid(r,int(w),k)]) if r.random()<.3 else grid(r,int(w),k)),z(r.choice([a,-a,grid(r,int(a) or 1,k)])),v,a,j
    if kind=='phases':   # a motion of round phases, so its end is round and it keeps all limits with equality at times
        a=r.choice([1.,2.,4.]); j=r.choice([1.,2.,4.]); s=r.choice([1,-1]); k=r.choice([4,8,16])
        b=grid(r,int(a),k); f=grid(r,int(a),k); p=r.choice([a,max(b,f,grid(r,int(a),k))]); z=r.choice([a,-min(b,f),max(-b,-f,-p,grid(r,int(a),k))])
        if p<max(b,-z) or z<-f or z>a or p>a: return None
        h=r.choice([0,r.randint(0,16)/8]) if p==a else 0.; kk=r.choice([0,r.randint(0,16)/8]) if z==a else 0.; c=r.choice([0,0,r.randint(0,40)/8]) if p>=0 and z>=0 else 0.
        u=grid(r,4,8); x,vv,aa=0.,u,b; top=abs(u)
        P=[((p-b)/j,j),(h/j,0)]+([(p/j,-j),(c/j,0),(z/j,-j)] if c else [((p+z)/j,-j)])+[(kk/j,0),((z+f)/j,j)]
        for t,q in P:
            if q and 0<-aa/q<t: top=max(top,abs(vv-aa*aa/q/2))
            x+=vv*t+aa*t*t/2+q*t**3/6; vv+=aa*t+q*t*t/2; aa+=q*t; top=max(top,abs(vv))
        v=r.choice([top,100.,top]) or 1.
        return 0.,s*u,s*b,s*x,s*vv,s*f,v,a,j
    if kind=='ordinary':
        v,a,j=10**r.uniform(-1,1.5),10**r.uniform(-1,1.5),10**r.uniform(-1,3); z=lambda x:x if r.random()<.7 else 0.
        return 0.,z(r.uniform(-v,v)),z(r.uniform(-a,a)),r.uniform(-1,1)*10**r.uniform(-3,2),z(r.uniform(-v,v)),z(r.uniform(-a,a)),v,a,j
    if kind=='tiny':
        v,a,j=r.uniform(1,10),r.uniform(1,10),r.uniform(1,50); t=10**r.uniform(-9,-2); u=r.uniform(-v,v)*r.choice([0,1,t]); b=r.uniform(-a,a)*r.choice([0,1,t]); q=r.uniform(-j,j)*r.choice([0,1])
        return 0.,u,b,u*t+b*t*t/2+q*t**3/6,u+b*t+q*t*t/2,b+q*t,v,a,j
    if kind=='at limit':
        v,a,j=r.uniform(1,10),r.uniform(1,10),r.uniform(1,50); s=r.choice([1,-1]); e=r.choice([1,-1])
        return 0.,s*v*r.choice([1,r.random()]),0.,r.uniform(-1,1)*10**r.uniform(-2,2),e*v*r.choice([1,r.random()]),0.,v,a,j
    if kind=='steep':
        v,a,j=r.uniform(1,10),10**r.uniform(-3,1),10**r.uniform(5,8.9); u=r.uniform(-v,v)
        return 0.,u,0.,u*abs(u)/2/a*r.choice([1,1+r.uniform(-1e-9,1e-9),r.uniform(-1,2)]),r.choice([0.,r.uniform(-v,v)]),0.,v,a,j
    if kind=='turning':  # from the limit of the acceleration, and a speed next to 0
        a=r.choice([1.,2.,3.,r.uniform(.5,5)]); j=r.choice([1.,2.,5.,r.uniform(1,50)]); v=r.choice([100.,r.uniform(5,20)]); s=r.choice([1,-1]); t=r.choice([0,1e-15,-1e-12,1e-9,-1e-6])
        w=[t*r.random(),s*a,r.uniform(-4,4),r.choice([a,-a,0.,r.uniform(-a,a)])]
        if r.random()<.5: w=[w[2],-w[3],w[0],-w[1]]
        return 0.,w[0],w[1],r.uniform(-20,20),w[2],w[3],v,a,j
def ends_of(r,u,b,w,f,v,a,j,edges):
    D=sd.D; e=tuple(map(D,(u,b,w,f,v,a,j)))
    if not sd.valid(*e): return None
    m=[x for x in sd.arcs(*e[:4],*e[5:])+[y for _,y in sd.turns(*e[:4],*e[5:])] if x[2]<=e[4] and 1e-3<x[1]<6000]
    if not m: return None
    d=float(r.choice(m)[0])
    for _ in range(r.randrange(3)): d=math.nextafter(d,r.choice([-9e9,9e9]))
    return 0.,u,b,d,w,f,v,a,j
def valid(q):
    p,u,b,d,w,f,v,a,j=q
    if min(v,a,j)<1e-6 or max(v,a,j)>=1e9: return False
    return abs(b)<=a and abs(f)<=a and all(abs(x)<=v and abs(x+c*abs(c)/j/2)<=v for x,c in((u,b),(w,-f)))
class Ask:
    def __init__(s,path):
        s.lib=ctypes.CDLL(path); s.b=(ctypes.c_double*12)(); s.o=(ctypes.c_double*32)()
    def __call__(s,q):
        s.b[1:10]=q; c=s.lib.fast_plan(s.b,s.o)
        if c: return c,None
        p,z,h,k,cc=s.o[9:14]; g=-1 if ctypes.cast(s.o,ctypes.POINTER(ctypes.c_uint32))[1] else 1
        return 0,((p-g*q[2])+(p+z)+(z+g*q[5])+h+k+cc)/q[8]
def job(x):
    libs,kind,seed,n=x; r=random.Random(f'{seed} {kind}'); rows=[]; ASK[:]=[Ask(libs[-1])]; LIB.clear(); way_of=lambda q:float(F(q[3])-F(q[0]))
    while len(rows)<n:
        q=make(r,kind)
        if q and valid(q) and all(map(math.isfinite,q)): rows.append(tuple(map(float,q)))
    t=''.join(f"{i} pjgeneral {' '.join(map(repr,(way_of(q),q[1],q[2],q[4],q[5],q[6],q[7],q[8])))}\n" for i,q in enumerate(rows))
    ex=[l.split() for l in subprocess.run(['build/q/pjg'],input=t,capture_output=True,text=True).stdout.splitlines()]
    if len(ex)!=len(rows): return kind,None,[('exact rows',len(ex))]
    out={}; bad=[]
    for lib in libs:
        a=Ask(lib); c=Counter()
        for q,e in zip(rows,ex):
            code,time=a(q); case=(way_of(q),q[1],q[2],q[4],q[5],q[6],q[7],q[8]); least=sd.duration(case,e)
            if code:
                c[f'code {code}' + ('' if least is not None else ' (exact: none)')]+=1
                if code not in(3,) and least is not None and least<6999: bad.append((lib,'refused',code,q,least))
            else:
                if least is None: c['ok, exact none']+=1
                elif time>least*(1+2**-38)+2**-40+1e-15*least: c['too long']+=1; bad.append((lib,'long',time,q,least))
                elif time<least*(1-1e-3): c['much shorter']+=1
                else: c['ok']+=1
        out[lib]=c
    return kind,out,bad
if __name__=='__main__':
    k=sys.argv.index('--'); libs=sys.argv[1:k]; seed,n,jobs=map(int,sys.argv[k+1:k+4]); only=sys.argv[k+4:] or KINDS
    part=max(1,n//10); work=[(libs,kind,f'{seed}.{i}',part) for i in range(10) for kind in only]
    tot={}; bads=[]
    with mp.Pool(jobs) as pool:
        for kind,out,bad in pool.imap_unordered(job,work,1):
            bads+=[(kind,)+b for b in bad]
            for l,c in (out or {}).items(): tot.setdefault((kind,l),Counter()).update(c)
    for kind in only:
        for l in libs: print(f'{kind:9} {os.path.basename(l):14}',dict(sorted(tot[kind,l].items())))
    open(f'build/q/survey{seed}.bad','w').write('\n'.join(map(repr,bads)))
    seen=Counter()
    for b in bads:
        if b[1]==libs[-1]:
            seen[b[0],b[2]]+=1
            if seen[b[0],b[2]]<=3: print(b)
