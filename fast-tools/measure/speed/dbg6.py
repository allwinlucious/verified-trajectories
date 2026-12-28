import sys,ctypes; sys.path.insert(0,"tests/checks"); import check_fast_group as c
L=ctypes.CDLL("build/d/fast.so")
for l in sys.stdin:
    x=[float(t) for t in l.split("| request ")[1].split("|")[0].split()]; q=c.joint(x); o=(ctypes.c_double*40)(); print(L.fast_debug_one(ctypes.byref(q),o))
    for i in (0,20): print("  p %.4g z %.3g h %.3g whole %.4g dv %.3g way %.3g faults %d beside %d back %d mass %.3g room %.3g d2 %.4g e %.3g"%tuple(o[i:i+13]))
