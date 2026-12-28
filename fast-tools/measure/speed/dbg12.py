import sys,ctypes; sys.path.insert(0,"tests/checks"); import check_fast_group as c, time
S=ctypes.c_double
for lib in ("k3","dbg","fast"):
    L=ctypes.CDLL("build/d/%s.so"%lib)
    for l in open("build/d/slow2.txt"):
        q=[c.joint([float(t) for t in x.split("|")[0].split()]) for x in l.split("request ")[1:]]
        J=(type(q[0])*len(q))(*q); o=(S*400)(); b=1e9
        for _ in range(50):
            t=time.perf_counter_ns(); w=L.fast_group(J,len(q),o,len(q)); b=min(b,time.perf_counter_ns()-t)
        print(lib,w,repr(o[0]),b,"ns")
