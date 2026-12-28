# y.py LIB KIND N COUNT SHOW SEEDTAG
import sys,random,ctypes as C
sys.path.insert(0,'/home/user/verified-trajectories/tests/checks')
import check_fast as c
class J(C.Structure): _fields_=[('mode',C.c_uint32),('control',C.c_uint32),('x',C.c_double*11)]
D=C.CDLL('./dbg6.so');D.dbg_at.argtypes=[C.c_void_p,C.c_double];D.dbg_list.restype=C.c_size_t
L=C.CDLL('./dbgm.so');L.dbg_mix.argtypes=[C.c_void_p,C.c_double,C.c_void_p,C.c_size_t];L.dbg_mix.restype=C.c_size_t
n='start cap hf lf part av aw bv bw mix code hp hz hh hk hc lp lz lh lk lc'.split()
pl=c.Planner(sys.argv[1]);seen=0
for i in range(int(sys.argv[4])):
    rng=random.Random(f"{i} y");asked,time=c.around(rng,sys.argv[2],True,int(sys.argv[3]))
    if time is None: continue
    said,longest=c.judged(pl,asked,time)
    if said=='right':continue
    seen+=1
    if seen>int(sys.argv[5]):continue
    t=float(time);print(said,'time',t,'ours',float(longest or 0))
    for x in asked:
        q=J(0,0,(C.c_double*11)(*x));at=[D.dbg_at(C.byref(q),t*(1+e)) for e in (0,2.3e-16,1e-15,1e-14,1e-13,1e-12)]
        a=(C.c_double*4000)();m=D.dbg_list(C.byref(q),a,C.c_size_t(4000));near=sorted(a[12*k]/t-1 for k in range(m) if abs(a[12*k]/t-1)<1e-11)
        print('  ',at,'' if at[0] else x,'list',[float('%.3g'%z) for z in near][:12])
        if not at[0]:
            o=(C.c_double*400)();k=L.dbg_mix(C.byref(q),t,o,400)
            for j in range(0,k//2,21): print('      ',' '.join('%s=%.3g'%z for z in zip(n[4:],o[j+4:j+21])))
print(seen,'of',sys.argv[4])
