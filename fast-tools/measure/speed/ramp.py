import sys
from fractions import Fraction as F
for l in sys.stdin:
    if "request" not in l: continue
    x=[F(float(t)) for t in l.split("| request ")[1].split("|")[0].split()]; p,v,a,P,V,A,L,_,J=x; g=float
    t=abs(A-a)/J; s=1 if A>a else -1
    dv=v+t*(a+A)/2-V; dp=p+t*v+t*t*(2*a+A)/6-P; b,f=a,A
    sp=min(abs(v)*J+abs(V)*J+(b*b+f*f)*(2 if 0 else 1),L*J)*F(1,2**43)/J
    jump=min(F(1,2**49)*(abs(p)+abs(P)),abs(P-p)/1024); top=L*F(1,2**43)*t; row=max(sp*t,min(jump,top))
    print(l[:7],"T",g(t),"dv/row",g(dv/sp),"dp/row",g(dp/row),"dp",g(dp),"jump",g(jump),"V T",g(top),"sp T",g(sp*t),"dp-dv T",g((dp-dv*t)/row))
