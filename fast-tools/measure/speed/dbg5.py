import sys,ctypes; sys.path.insert(0,"tests/checks"); import check_fast_group as c
L=ctypes.CDLL("build/d/fast.so")
for l in sys.stdin:
    if "request" not in l: continue
    ex=float(l.split("exact ")[1].split()[0]); print("== exact",ex)
    for r in l.split("| request ")[1:]:
        x=[float(t) for t in r.split("|")[0].split()]; q=c.joint(x); o=(ctypes.c_double*40)(); L.fast_debug_at(ctypes.byref(q),ctypes.c_double(ex),o); print("  joint",x)
        for i in (0,20): print("    fit %d %d %d cap %.3g far %.3g %.3g mix %.4g code %d high p %.6g z %.6g h %.3g k %.3g c %.3g low p %.6g z %.6g h %.3g k %.3g c %.3g off %.2g %.2g"%tuple(o[i:i+20]))
