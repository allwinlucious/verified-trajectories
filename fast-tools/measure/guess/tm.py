import ctypes,random,sys,json; sys.path[:0]=['/work/python']
import motion,time
rng=random.Random(5); out=[]
for i in range(40000):
    n=3; s=[rng.uniform(-3,3) for _ in range(n)]; t=[x if rng.random()<.1 else x+rng.uniform(-1,1)*10**rng.uniform(-12,2) for x in s]
    L=[[10**rng.uniform(-3,3) for _ in range(n)] for _ in range(3)]
    try: out.append(motion.shortest_times(s,t,*L))
    except motion.Error as e: out.append(type(e).__name__)
json.dump(out,open(sys.argv[1],'w'))
