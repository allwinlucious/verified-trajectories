# The row of statement 3 in exact numbers: the short motion of 0.2 s as one joint and as a joint of a group
from fractions import Fraction as F
u,w,d=F(1.0),F(1.01),F(0.2009999999997693); T=F(2,10); p=F(1,10)
speed=u+p*p; way=2*0
x=u*T+p*p*T/2   # up and down with peak 1/10, jerk 1
V,A=F(10),F(10)
print("misses speed %.3g, way %.3g"%(float(speed-w),float(x-d)))
S=V  # jerk 1
one_v=F(1,2**43)*min(u+w,V); one=min(one_v*T, F(1,2**43)*V*T)
g=min(F(1,2**42)*p*T*T+F(1,2**50)*(u+w)*T, F(1,2**42)*V*T)
print("way row: one joint %.3g, group %.3g; the miss is %.2f and %.1f of it"%(float(one),float(g),float(abs(x-d)/one),float(abs(x-d)/g)))
