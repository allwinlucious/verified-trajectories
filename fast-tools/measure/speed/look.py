import sys; sys.path.insert(0,"build/d"); sys.path.insert(0,"tests/checks")
import math, check_fast_group as c, declined as d
from decimal import Decimal as D
from fractions import Fraction as F
def pair(x): h=float(x); return h,float(x-F(h))
def go(q):
    p,v,a,P,V,A,vm,am,j=q; J=F(j); u=pair(F(v)*J); w=pair(F(V)*J); d2=pair(2*F(P-p)*J*J)
    R=2**-51
    f_=c.joint([p,v,a,P,V,A,vm,am,j]); print("exact:",[("%s %.6g off %.4g"%r) for r in d.short(f_)])
    def size(t): return min(am*t*t,max(max(abs(a),abs(A))*t*t,2*abs(w[0]-u[0])*t,4*abs(d2[0]-(u[0]+w[0])*t)))
    def away(t,x2,slack,name):
        off=abs((x2-d2[0])-d2[1]); row=2**-41*17/16*size(t); r2=(2**-49+R)*(abs(u[0])+abs(w[0]))*t
        print("  %s T %.17g off %.4g row %.4g ends %.4g slack %.4g -> away %s"%(name,t/j,off,row,r2,slack,off>row+r2+slack))
    t=abs(A-a); bent=(abs(a)+abs(A))*t; past=abs(((u[0]-w[0])+.5*(a+A)*t)+(u[1]-w[1]))*t
    print("  ramp past %.4g allowed %.4g + %.4g"%(past,2**-43*17/16*size(t),R*(abs(u[0]-w[0])+bent)*t)); away(t,t*(2*u[0]+t*(a+a+A)/3),R*bent*t,"ramp")
    for g in (1.,-1.):
        U,W,B,F_=g*u[0],g*w[0],g*a,g*A; ends=.5*(B*B+F_*F_); gain=((W-U)+g*(w[1]-u[1]))+ends; mass=abs(W-U)+ends; least=max(B,F_)
        print("  side",g,"gain-least^2",gain-least*least,"room",R*mass)
        if gain+R*mass<=least*least: print("   skipped"); continue
        pk=max(min(math.sqrt(max(gain,0)),am),least); hold=gain/am-am if gain>am*am else 0
        ri,fa=pk-B,pk-F_; t=ri+hold+fa; hair=R*(mass/pk+pk+abs(B)+abs(F_)) if pk else math.inf
        fi=U+.5*(pk*pk-B*B); la=fi+pk*hold; x2=ri*(2*U+ri*(B+B+pk)/3)+hold*(fi+la)+fa*(2*la+fa*(pk+pk+F_)/3)
        away(t,g*x2,2*(abs(U)+abs(W)+ends+pk*(pk+hold))*hair,"turn peak %.4g hair %.3g"%(pk,hair))
n=0
want=set(map(int,sys.argv[1].split(",")))
for fault,jerk,joints,wrong,declined in c.read_cases():
    n+=1
    if n in want:
        for q in joints:
            if min(r[2] for r in d.short(q))<10: print("case",n); go([getattr(z,m) for z in (q.current,q.target) for m in "pva"]+[q.limits.v_max,q.limits.a_max,q.limits.j_max])
