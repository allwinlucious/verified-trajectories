import sys,ctypes; sys.path.insert(0,"tests/checks"); import check_fast_group as c
L=ctypes.CDLL("build/d/fast.so")
for l in open("build/d/slow2.txt"):
    q=[c.joint([float(t) for t in x.split("|")[0].split()]) for x in l.split("request ")[1:]]
    for i in range(len(q)):
        o=(ctypes.c_double*80)(); w=L.fast_debug_near(ctypes.byref(q[i]),o); print(i,"beside",w)
        for k in range(0,60,10):
            if o[k]: print("    n %g low %.17g high %.17g a %.3g b %.3g | a %.3g b %.3g"%(o[k],o[k+1],o[k+2],o[k+3],o[k+4],o[k+6],o[k+7]))
