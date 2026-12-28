import re
t=open('/s/direct2.py').read(); i=t.index("for c in ["); exec(t[:i])
f=ctypes.CDLL('/r/fast_shared')
for v in (2.0001,2.5,4,10,100,3500,1e6,2e7):
  for a in (1.,1.0001,2,5):
    c=('position',0.,0.,1.,2.,2.,1.,v,a,1e-6)
    q=Req(0,(ctypes.c_double*3)(*c[1:4]),(ctypes.c_double*3)(*c[4:7]),(ctypes.c_double*5)(*c[7:10],0,0)); o=Mo(); n=ctypes.c_uint32()
    print(v,a,f.fast_raised_plan(ctypes.byref(q),ctypes.byref(o),ctypes.byref(n)),list(o.w)[8:], end=' | ')
  print()
