import sys; sys.path[:0]=['/work/python','/work/tests/checks']
import motion,random,math,time,json
INF=math.inf; rng=random.Random(int(sys.argv[1])); out=[]
def joint(kind):
    v,a,j=rng.uniform(.5,3),rng.uniform(1,10),rng.uniform(10,100) if kind else INF
    p,pf=rng.uniform(-3,3),rng.uniform(-3,3); r=rng.random()
    s=rng.choice((0,rng.uniform(-.8,.8)))*v; sa=rng.choice((0,rng.uniform(-.7,.7)))*a if kind else 0
    w=0 if r<.4 else rng.uniform(-.8,.8)*v; f=0 if r<.7 or not kind else rng.uniform(-.7,.7)*a
    if kind and abs(s)+sa*sa/2/j>v: sa=0
    if kind and abs(w)+f*f/2/j>v: f=0
    return motion.Joint((p,s,sa),(pf,w,f),v,a,j)
import struct
from fractions import Fraction as F
N='kind down t j p0 v0 a0 pf vf af weight l0 l1 l2 l3 l4 h0 h1 h2 h3 h4 rp rv ra rvf raf num den'.split()
def why(q,x):
    raw=x._raw; w=list(raw.words); w=w[13:]; g=dict(zip(N,w)); d={k:(v if k in('l0','h0','kind','down') and q.j_max<INF else v if k in('kind','down') else struct.unpack('d',struct.pack('Q',v))[0]) for k,v in g.items()}
    kind=raw.row if hasattr(raw,'row') else None
    if q.j_max==INF:
        x0=F(struct.unpack('d',struct.pack('Q',w[N.index('l0')]))[0]); s=-1 if d['down'] else 1
        hold=s*F(d['rv'])+x0; gap=hold-s*F(d['rvf']); return 'plain left %.2e of %.2e gap %.2e'%(float(F(d['j'])*F(d['t'])-x0-abs(gap)),d['j']*d['t'],float(gap))
    r=[]
    for c,s in (('l',-1),('h',1)):
        nn=d[c+'0']; p,z,h,k=[F(d[c+str(i)]) for i in (1,2,3,4)]; b,f=F(d['ra']),F(d['raf']); S=F(d['j'])*F(d['t'])
        op=[]
        if nn>=3: op=[abs(b),abs(f)]; S-=abs(b)+abs(f); b=f=F(0)
        first=p-s*b; last=z+s*f; rest=S-first-h-p-z-k-last
        if 0: pass
        if 0: pass
        r.append((c,nn,[float('%.3g'%v) for v in (first,p,z,p+z,h,k,last,rest)]))
    return d['weight'],r,d['j']*d['t']
end=time.time()+float(sys.argv[2]); n=0
while n<int(sys.argv[3]):
    kind=rng.random()<.6; js=[joint(kind) for _ in range(rng.choice((2,3,6,7,16)))]
    part=rng.random(); n+=1
    try: m=motion.plan_joints(js)
    except motion.Error as e: out.append((n,str(type(e).__name__),0,0)); continue
    wrong=[]
    for q,x in zip(js,m):
        try: x.duration
        except motion.Error: wrong.append((q,x))
    if wrong:
        out.append((n,'unformed',0,0,kind,[why(q,x) for q,x in wrong])); continue
    T=max(x.duration for x in m); worst=[0,0]; row=len(js)
    bad=''
    for q,x in zip(js,m):
        try:
            for k in range(8):
                st=x.sample(T*k/7*(1-1e-15)); worst[0]=max(worst[0],abs(st.a)/q.a_max-1 if q.j_max<INF else 0); 
                if k==7: worst[1]=max(worst[1],abs(st.p-q.target[0])/(q.v_max*T+1e-9))
            ph=x.phases()
        except motion.Error as e: bad=type(e).__name__+str(e)[:60]
    out.append((n,'bad '+bad if bad else 'ok',T,worst,kind,[x.kind if 0 else 0 for x in m][:0]))
json.dump(out,open(sys.argv[4],'w'))
