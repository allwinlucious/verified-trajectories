import sys
from fractions import Fraction as F
from decimal import Decimal as D, getcontext
getcontext().prec=60
for l in sys.stdin:
    if "request" not in l: continue
    x=[float(t) for t in l.split("| request ")[1].split("|")[0].split()]; p,v,_,P,V,_,L,A,_=x
    d=F(P)-F(p); r=abs(F(V)-F(v))/F(A); off=(F(v)+F(V))/2*r-d; g=(F(v)**2+F(V)**2)/2
    row=lambda T: float(F(1,2**53)*min(16*F(max(abs(v),abs(V))),8*F(L))*T)
    for s in (1,-1):
        G=g+s*d*F(A)
        if G<0: continue
        w=min(D(G.numerator)/D(G.denominator),D(L)**2).sqrt(); h=max(D(0),(D(G.numerator)/D(G.denominator)-D(L)**2)/D(L)/D(A)); t1=(w-s*D(v))/D(A);t3=(w-s*D(V))/D(A);T=t1+t3+h
        print(l[:6],s,"t1 %.3g t3 %.3g h %.3g T %.6g ramp %.6g rampoff/row %.3g"%(t1,t3,h,T,r,float(off)/row(r) if r else 9))
