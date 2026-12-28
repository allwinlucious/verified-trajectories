import sys,ctypes; sys.path.insert(0,"tests/checks"); import check_fast_group as c
L=ctypes.CDLL("build/d/fast.so")
for l in open("build/d/slow2.txt"):
    q=[c.joint([float(t) for t in x.split("|")[0].split()]) for x in l.split("request ")[1:]]
    for i in range(len(q)):
        o=(ctypes.c_double*64)(); J=(type(q[0])*1)(q[i]); w=L.fast_group(J,1,o,1); print(i,w,o[0].hex() if w==0 else "", [q[i].current.v,q[i].current.a,q[i].target.v,q[i].limits.v_max])
    J=(type(q[0])*len(q))(*q); o=(ctypes.c_double*400)(); print("all",L.fast_group(J,len(q),o,len(q)),[o[k].hex() for k in range(1)])
