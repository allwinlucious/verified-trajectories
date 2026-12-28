import sys,ctypes; sys.path.insert(0,"tests/checks"); import check_fast_group as c
L=ctypes.CDLL("build/d/dbg.so")
for l in sys.stdin:
    print(l[:120]); q=c.joint([float(t) for t in l.split("request ")[1].split()]); o=(ctypes.c_double*400)(); n=L.fast_debug_edges(ctypes.byref(q),o)
    j=float(l.split()[-1])
    for i in range(n):
        r=o[10*i:10*i+7]
        if r[0]<0 or r[0]>0: print("   ", "view b %.17g f %.17g sq %.6g may %.3g room %.3g t %.3g"%tuple(r[1:]) if r[0]<0 else "T %.17g p %.12g z %.12g h %.2g k %.2g  v %.3g x %.3g"%(r[0]/j,*r[1:]))
