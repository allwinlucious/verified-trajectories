import sys; sys.path.insert(0,"build/d"); sys.path.insert(0,"tests/checks")
import check_fast_group as c, declined as d
N=c.Planner("build/d/fast.so"); O=c.Planner("build/d/before/fast.so")
for q in ([0.0, -0.17990626164300283, 0.0, -0.003725300012146801, 0.2863866834699611, 6.12710417827826,0.9505260543623133, 9.622655723638447, 40.255172209800584],[0.0, 0.0018226361138443587, 0.0, 0.0001297973248434467, 0.006727322806108275, 0.2613013749372386, 0.6895064660996334, 4295.679089869851, 6.960527025282347],[0.0, 0.0, 1.0226883837540885, 9.33554053081602e-05, 0.008461980537523374, 0.0, 1.3140944220379285, 4.054113307756769, 61.799452600233586]):
    for n in (1,2):
        for P in (O,N):
            J=(c.Joint*n)(*[c.joint(q)]*n); r,A=P.plan(J,True,raised=False); m=A[0]
            print(n,"new" if P is N else "old",r,"%.17g"%m.time,m.kinds,m.mix,m.apart,[getattr(m.high,k) for k in "pzhkc"])
