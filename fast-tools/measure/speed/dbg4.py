import sys,ctypes; sys.path.insert(0,"tests/checks"); import check_fast_group as c
from fractions import Fraction as F
L=ctypes.CDLL("build/d/fast.so")
for l in sys.stdin:
    if "request" not in l: continue
    ex=l.split("exact ")[1].split()[0]; print("== exact",ex,"ours",l.split(" T ")[1].split()[0])
    for r in l.split("| request ")[1:]:
        x=[float(t) for t in r.split("|")[0].split()]; q=c.joint(x); o=(ctypes.c_double*600)(); n=L.fast_debug(ctypes.byref(q),o); print("  joint",x)
        v0,a0,vt,at,J=[F(x[i]) for i in (1,2,4,5,8)]
        for i in range(n if n<61 else 0):
            t,p,z,h,k,cr,down,back,b,s=o[10*i:10*i+10]
            if t>1.2*float(ex)+1e-6: continue
            sg=-1 if down else 1; B,Fi=sg*a0,sg*at
            P,Z,H,K=(F(z),F(p),F(k),F(h)) if back else (F(p),F(z),F(h),F(k))
            if back: pass
            ph=[(P-B,1),(H,0)]+([(P,-1),(F(cr),0),(Z,-1)] if cr else [(P+Z,-1)])+[(K,0),(Z+Fi,1)]
            e,w,a=c.ride((F(x[0]),v0,a0),[(n_/J,g*sg*J,None) for n_,g in ph],F(10**9)); T=sum(n_ for n_,_ in ph)/J
            pk=max(abs(x[2]),abs(x[5]),2*abs(x[4]-x[1])/float(T) if T else 0)
            sp=2**-43*pk*float(T); wy=2**-42*pk*float(T)**2+2**-50*(abs(x[1])+abs(x[4]))*float(T)
            print("   T-ex/ex %.2g code %d p %.3g z %.3g h %.2g k %.2g c %.2g v/row %.3g p/row %.3g"%(t/float(ex)-1,s,p,z,h,k,cr,float(w-vt)/sp if sp else 9,float(e-(F(x[0])+F(x[3]-x[0])))/wy if wy else 9))
