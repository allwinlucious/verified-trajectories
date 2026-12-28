import sys; sys.path.insert(0,"tests/checks")
import check_fast_group as c
P=c.Planner("build/d/fast.so")
for e in (2.**-52,2.**-51,2.**-50,2.**-49,2.**-48,2.**-44):
    J=(c.Joint*2)(*[c.joint([0,1,0,1.5-e,2,0,3,1,c.INF])]*2)
    for raised in (False,True):
        r,A=P.plan(J,False,raised=raised); print("%.3g"%e,"raised" if raised else "given",r,["%.17g"%getattr(A[0],k) for k in ("time","w","t1","t2","t3")])
