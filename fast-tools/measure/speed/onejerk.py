import sys; sys.argv=["x","build/d/"+sys.argv[1]]; sys.path.insert(0,"tests/checks")
import ctypes, check_fast_group as c, struct
names=[n for n in dir(c) if "lanner" in n or n in("Library","Fast","Rattle")]; print(names) if len(names)!=1 else 0
P=getattr(c,names[0])(sys.argv[1])
def go(q,n=2):
    r,M=P.plan((c.Joint*n)(*[c.joint(q)]*n),True,raised=False); m=M[0]
    return r,[m.time,m.cap,m.mix,m.apart,m.kinds]+[getattr(getattr(m,s),k) for s in ("low","high") for k in "pzhkc"]
for e in (2**-51,2**-50,2**-46,2**-43,2**-42,2**-41,2**-40,2**-39,2**-38,2**-34): print("%.3g"%e,go((0,1,0,1.5-e,2.5,3,4,3,3)))
