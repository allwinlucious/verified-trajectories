import sys,ctypes; sys.path.insert(0,"tests/checks"); import check_fast_group as c
L=ctypes.CDLL("build/d/dbg.so")
for l in sys.stdin:
    q=c.joint([float(t) for t in l.split("request ")[1].split("|")[0].split()]); o=(ctypes.c_double*2000)(); n=L.fast_debug_list(ctypes.byref(q),o); print(l[:300].strip()); b=ctypes.c_double*200; oo=b(); print('  tie',L.fast_debug_tie(ctypes.byref(q))); seen=set()
    for i in sorted(range(n),key=lambda i:o[10*i])[:9]:
        print("   T %.17g p %.10g z %.10g h %.2g k %.2g c %.2g strays %d miss v %.3g p %.3g down %d"%tuple(o[10*i:10*i+10]))
