import sys,ctypes; sys.path.insert(0,"tests/checks"); import check_fast_group as c
L=ctypes.CDLL("build/d/dbg.so")
for l in sys.stdin:
    q=c.joint([float(t) for t in l.split("request ")[1].split("|")[0].split()]); o=(ctypes.c_double*200)(); print(l[:330].strip()); print("  beside",L.fast_debug_near(ctypes.byref(q),o))
    for k in range(0,96,8):
        if any(o[k+j] for j in range(8)): print("  edge",k//8,"p %.6g z %.6g h %.3g k %.3g c %.3g | shares %.4g %.4g faults %d"%tuple(o[k:k+8]))
    print("  centre why %d ends %d long %.10g (s %.6g)"%(o[96],o[97],o[98],o[98]/o[99]))
    for k in range(100,132,8): print("  corner why %d ends %d first %.10g by %g time %.10g shares %.4g %.4g faults %d"%tuple(o[k:k+8]))
