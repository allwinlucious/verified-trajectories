# The two inputs of the plan, on a library
import sys,ctypes; sys.path.insert(0,"tests/checks"); import check_fast_group as c
for lib in sys.argv[1:]:
    L=ctypes.CDLL(lib)
    for name,x in (("statement 3",[0,1,0,0.2009999999997693,1.01,0,10,10,1]),("statement 2",[0,-1.8287103807828358,0,-0.030472724676217238,-1.828687906245833,-0.026100751644788412,1.9304967721873096,0.7545719185757138,4.0604888509887145])):
        q=c.joint([float(t) for t in x]); o=(ctypes.c_double*64)(); w=L.fast_plan(ctypes.byref(q),o); print(lib,name,"status",w,[o[i] for i in range(14)])
        J=(type(q)*2)(q,q); o=(ctypes.c_double*400)(); w=L.fast_group(J,2,o,2); print("   as a group of two",w,o[0])
