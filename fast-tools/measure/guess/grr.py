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
ex=[]
from collections import Counter
def plan(js):
    try: return motion.plan_joints(js)
    except motion.Error as e: return type(e).__name__
C=Counter(); worst=[0,0,0,0]
while time.time()<end:
    kind=rng.random()<.6; js=[joint(kind) for _ in range(rng.choice((1,2,3,6,7,16)))]; ms=plan(js); 
    if isinstance(ms,str): C['fresh',ms]+=1; continue
    C['fresh ok']+=1
    for hop in range(5):
        try: T=ms[0].duration
        except motion.Error: C[kind,'unformed']+=1; ex.append(('unformed',[why(q,x) for q,x in zip(js,ms)])); break
        try:
            for q,x in zip(js,ms):
                for t in (rng.random()*T,rng.random()*T):
                    st=x.sample(t); worst[0]=max(worst[0],abs(st.v)/q.v_max-1); 
                    if kind: worst[1]=max(worst[1],abs(st.a)/q.a_max-1)
                st=x.sample(math.nextafter(T,0)); worst[2]=max(worst[2],abs(st.p-q.target[0])/(q.v_max*T+1e-15)); worst[3]=max(worst[3],abs(st.v-q.target[1])/q.v_max)
        except motion.Error as e: C[kind,'sample '+str(e)[:50]]+=1; break
        t=rng.random()*T; js=[q._replace(current=tuple(x.sample(t))) for q,x in zip(js,ms)]
        ms=plan(js); C[kind,'replan']+=1
        if isinstance(ms,str): C[kind,'replan',ms]+=1; ex.append((ms,T-t,[tuple(q)[:5] for q in js])); break
        try: T2=ms[0].duration
        except motion.Error: continue
        if T2>(T-t)*(1+2**-10)+1e-12: C[kind,'detour']+=1
json.dump([[[str(k),v] for k,v in C.items()],worst,[str(e)[:6000] for e in ex[:60]]],open(sys.argv[4],'w'))
