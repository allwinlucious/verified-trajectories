import sys
from fractions import Fraction as F
for l in sys.stdin:
    if "LONGER" not in l: continue
    T=F(float(l.split("exact ")[1].split()[0])); o=[]
    for q in l.split("| request ")[1:]:
        p,v,a,P,V,A,L,M,J=[F(float(t)) for t in q.split("|")[0].split()]
        t=abs(A-a)/J; s=1 if A>a else -1
        dv=v+t*(a+A)/2-V; dp=p+t*v+t*t*(2*a+A)/6-P; g=float
        sp=max(abs(a),abs(A))*t; row=min(F(1,2**42)*sp*t+F(1,2**50)*(abs(v)+abs(V))*t,F(1,2**42)*L*t)
        o.append("T/ramp-1 %.2g dv/row %.2g dp/row %.2g dp/v/T %.2g"%(g(T/t-1) if t else 9,g(dv/(F(1,2**43)*sp)) if sp else 9,g(dp/row) if row else 9,g(-dp/v/T) if v else 9))
    print(" || ".join(o))
