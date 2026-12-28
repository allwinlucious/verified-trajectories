import sys,ctypes; sys.path.insert(0,"tests/checks"); import check_fast_group as c
L=ctypes.CDLL("build/d/fast.so")
for l in sys.stdin:
    x=[float(t) for t in l.split("request ")[1].split("|")[0].split()]; q=c.joint(x); o=(ctypes.c_double*80)(); print(L.fast_debug_near(ctypes.byref(q),o))
    for i in range(8): print("  p %.6g z %.6g h %.3g faults %d v %.3g p %.3g within %d beside %d back %d b %.6g"%tuple(o[10*i:10*i+10]))
