# least.py [n] < "longer:" lines: the exact first time at which a group's joint can end within a share of its row, and the motion then
import sys,re
from mpmath import mp,mpf,sqrt
mp.prec=200
U=mpf(2)
def prob(l):
    x=[float(t) for t in l.split('request')[1].split('|')[0].split()]
    p0,v0,a0,pf,vf,af,V,A,J=x
    J=mpf(J);D=mpf(pf-p0)*J*J
    return dict(u=mpf(v0)*J,w=mpf(vf)*J,b=mpf(a0),f=mpf(af),D=D,V=mpf(V)*J,A=mpf(A),J=J)
def row(q,S):
    P=min(q['A'],max(abs(q['b']),abs(q['f']),2*abs(q['w']-q['u'])/S,4*abs(2*D(q)-(q['u']+q['w'])*S)/(S*S)))
    return min(U**-43*P*S,U**-43*q['V']),min(U**-42*P*S*S+U**-50*(abs(q['u'])+abs(q['w']))*S,U**-42*q['V']*S)
def D(q):return q['D']
def follow(u,b,ph):
    x=mpf(0);v=u;a=b
    for t,j in ph: x+=v*t+a*t*t/2+j*t**3/6;v+=a*t+j*t*t/2;a+=j*t
    return x,v,a
def far(q,S,w,s):
    # furthest in the direction s with end speed w: b -> p -> -z -> f, without a hold (short times)
    b,f,u=s*q['b'],s*q['f'],s*q['u'];w=s*w
    sm=S+b-f;l=u-b*b/2;r=w-f*f/2;e=r-l
    if sm<=0:return None
    p=sm/4+e/sm;z=sm/4-e/sm
    if p<b or z<-f: return None
    x,v,a=follow(u,b,[(p-b,1),(p+z,-1),(z+f,1)])
    return s*x,p,z
def feas(q,S,th):
    # best over the end speeds of the row
    dv,dx=row(q,S);dv*=th;dx*=th
    # range of end speeds that can be reached at all
    b,f,u=q['b'],q['f'],q['u'];d=(S-abs(f-b))/2
    if d<0:return None
    hi=u+(b+f)/2*abs(f-b)+max(b,f)*2*d+d*d;lo=u+(b+f)/2*abs(f-b)+min(b,f)*2*d-d*d
    a,c=max(lo,q['w']-dv),min(hi,q['w']+dv)
    if a>c:return (-min(abs(lo-q['w']-dv),abs(hi-q['w']+dv))/dv,None)
    def g(w):
        h=far(q,S,w,1);l=far(q,S,w,-1)
        if h is None or l is None:
            return -mpf(10)**9
        return min((h[0]-(D(q)-dx))/dx,((D(q)+dx)-l[0])/dx)
    e=(c-a)*mpf(10)**-30;x,y=a+e,c-e
    for _ in range(150):
        m1=x+(y-x)*mpf('.382');m2=x+(y-x)*mpf('.618')
        if g(m1)<g(m2):x=m1
        else:y=m2
    return g(x),x,(x-q['w'])/dv*th,(lo-q['w'])/dv*th,(hi-q['w'])/dv*th,far(q,S,x,1),far(q,S,x,-1)
def first(q,S0,th):
    lo=abs(q['f']-q['b']);
    # largest gap below S0: walk down while it lands, then bisect
    if feas(q,S0,th)[0]<0:return None
    a=S0;step=(S0-lo)*mpf(2)**-60
    bad=None
    while True:
        t=S0-step
        if t<=lo:
            t=lo*(1+mpf(10)**-40)
            if feas(q,t,th)[0]>=0:return t
            bad=t;break
        if feas(q,t,th)[0]<0:bad=t;break
        a=t;step*=2
    for _ in range(170):
        m=(a+bad)/2
        if feas(q,m,th)[0]>=0:a=m
        else:bad=m
    return a
if __name__=='__main__':
    n=int(sys.argv[1]) if len(sys.argv)>1 else 5
    N=mp.nstr
    for l in [l for l in sys.stdin if l.startswith('longer')][:n]:
        q=prob(l);S=mpf(float(re.search('drawn ([^ ]+)',l)[1]))*q['J']
        print('b',N(q['b'],8),'f',N(q['f'],8),'f-b',N(q['f']-q['b'],5),'S',N(S,10),'S/|f-b|-1',N(S/abs(q['f']-q['b'])-1,5) if q['f']!=q['b'] else '-', re.search('misses.*row',l)[0])
        for th in (mpf(3)/4,mpf(7)/8):
            t=first(q,S,th)
            if t is None: print('  share',N(th,3),'does not land at drawn time',N(feas(q,S,th)[0],5));continue
            r=feas(q,t,th)
            print('  share',N(th,3),'first',N(t,14),'t/S-1',N(t/S-1,5),'speed at',N(r[2],5),'reach',N(r[3],5),N(r[4],5),'up p,z',[N(x-c,6) for x,c in zip(r[5][1:],(q['b'],-q['f']))] if r[5] else None,'down',[N(x-c,6) for x,c in zip(r[6][1:],(-q['b'],q['f']))] if r[6] else None)
