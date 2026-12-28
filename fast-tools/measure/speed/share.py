"""share.py JERK JOINTS REQUESTS SEED: restarted requests without an answer, before and after, and in how many of those new a short motion lands."""
import sys, random
sys.path.insert(0,"build/d"); sys.path.insert(0,"tests/checks")
import check_fast_group as c, declined as d
jerk,n,count,seed=sys.argv[1]=="1",int(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4])
new,old=c.Planner("build/d/fast.so"),c.Planner("build/d/before/fast.so"); rng=random.Random(seed)
asked=before=after=gained=lost=lands=0
while asked<count:
    joints=(c.Joint*n)(*(c.joint(c.fresh(rng,"through",jerk,i==0)) for i in range(n)))
    code,answers=old.plan(joints,jerk)
    if code: continue
    at=rng.random()*answers[0].time
    for q,r in zip(joints,answers): q.current=c.State(*c.along(q,r,at))
    asked+=1; a,b=new.plan(joints,jerk)[0]!=0,old.plan(joints,jerk)[0]!=0
    before+=b; after+=a; gained+=b and not a
    if a and not b: lost+=1; lands+=min(r[2] for r in d.least(joints))<=1
print("jerk limit" if jerk else "no jerk limit",n,"joints:",asked,"asked, without an answer before",before,"after",after,"; newly answered",gained,"; newly declined",lost,"of which a short motion lands in",lands)
