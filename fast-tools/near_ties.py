# refusals and wrong answers of one joint with a jerk limit, by kind: cf2.py COUNT SEED KIND.. ; prints requests
import sys; sys.path.insert(0,'tests/checks')
import check_fast as c
from parallel import each
P='rattle/bazel-bin/fast/fast_shared'
def main():
    n,seed=int(sys.argv[1]),sys.argv[2]; kinds=sys.argv[3:] or c.KINDS[:4]
    for k in kinds:
        tot=c.Counter(); w=[]
        for a,b in each(c.block,[(f"{seed} {k} {i}",P,k,True,1,50) for i in range(n//50)],1):
            tot+=a; w+=b
        print(k,dict(tot))
        for x in w[:12]: print('  ',x[0],x[3],*x[2][0])
if __name__=="__main__": main()
