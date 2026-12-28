import sys,ctypes as C
class J(C.Structure): _fields_=[('mode',C.c_uint32),('control',C.c_uint32),('x',C.c_double*11)]
libs=[C.CDLL(p) for p in sys.argv[2:]]
D=C.CDLL('./dbg5.so');D.dbg_at.argtypes=[C.c_void_p,C.c_double];D.dbg_list.restype=C.c_size_t
def group(L,js):
    L.fast_group.argtypes=[C.c_void_p,C.c_size_t,C.c_void_p,C.c_size_t]
    q=(J*len(js))(*[J(0,0,(C.c_double*11)(*x)) for x in js]);o=(C.c_double*400)();return L.fast_group(q,len(js),o,len(js)),o[0]
for l in open(sys.argv[1]):
    js=[[float(t) for t in p.split()[1:10]] for p in l.split('|')[1:]];T=float(l.split('exact')[1].split()[0])
    print('exact',T,[group(L,js) for L in libs])
    for i,x in enumerate(js):
        q=J(0,0,(C.c_double*11)(*x));a=(C.c_double*4000)();n=D.dbg_list(C.byref(q),a,C.c_size_t(4000))
        print('  joint',i,'alone',[group(L,[x]) for L in libs],'at exact*(1+e)',[(e,D.dbg_at(C.byref(q),T*(1+e))) for e in (0,1e-15,1e-13,1e-12,1e-10,1e-8,1e-6)])
        print('     candidates that land', sorted({(round(a[12*k],14),a[12*k+2:12*k+5][0],a[12*k+3],a[12*k+4]) for k in range(n) if a[12*k+3]+a[12*k+4]>0}))
