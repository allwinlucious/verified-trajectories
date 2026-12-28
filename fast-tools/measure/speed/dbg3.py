import sys,ctypes; sys.path.insert(0,"tests/checks"); import check_fast_group as c
from fractions import Fraction as F
L=ctypes.CDLL("build/d/fast.so")
class Req(ctypes.Structure): _fields_=[("control",ctypes.c_uint32),("current",c.State),("target",c.State),("limits",c.Limits)]
class Mot(ctypes.Structure): _fields_=[("row",ctypes.c_uint32),("flip",ctypes.c_uint32),("w",ctypes.c_double*13),("lead",ctypes.c_uint32),("down",ctypes.c_uint32),("way",ctypes.c_double*6)]
for l in sys.stdin:
    if "request" not in l: continue
    x=[float(t) for t in l.split("| request ")[1].split("|")[0].split()]; q=c.joint(x); r=Req(0,q.current,q.target,q.limits); m=Mot(); t=ctypes.c_uint32()
    code=L.fast_raised_plan(ctypes.byref(r),ctypes.byref(m),ctypes.byref(t)); J=F(m.w[6]); p,z,h,k,cr=[F(m.w[i]) for i in range(8,13)]; s=-1 if m.flip else 1
    b,f=s*F(x[2]),s*F(x[5]); ph=[(p-b,1),(h,0)]+([(p,-1),(cr,0),(z,-1)] if cr else [(p+z,-1)])+[(k,0),(z+f,1)]
    P,V,A=c.ride((F(x[0]),F(x[1]),F(x[2])),[(n/J,s*g*J,None) for n,g in ph],F(10**9)); T=sum(n for n,_ in ph)/J; g=float
    print("code",code,"tries",t.value,"J/j",m.w[6]/x[8]-1,"words",m.w[8:13],"b f",g(b),g(f),"T",g(T),"p",g(P-F(x[3])),"v",g(V-F(x[4])),"VT 2^-43",x[6]*g(T)*2**-43,"jump",2**-49*(abs(x[0])+abs(x[3])),"d/1024",abs(x[3]-x[0])/1024)
