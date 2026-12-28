import sys; sys.path[:0]=['/work/tests/checks','/work/tests/random','/work/python']
def boom(*_): raise ValueError("slow")
import signal, random, check_library_limits as L, stress_library as m
from collections import Counter
signal.signal(signal.SIGALRM,boom); C=Counter(); lib=m.Library('/r/motion_shared')
for i,c in enumerate(L.plans()):
    if i%4!=int(sys.argv[1]): continue
    signal.alarm(8)
    try: C[m.check_case(lib,c,random.Random(i),2)[0]]+=1
    except Exception as e: C[str(e)[:60]]+=1; print(str(e)[:80],c)
print(C)
