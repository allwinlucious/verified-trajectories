import sys; sys.path[:0]=['/work/tests/checks','/work/tests/random']
import ctypes, stress_library as m
class Req(ctypes.Structure): _fields_=[('control',ctypes.c_uint32),('s',ctypes.c_double*3),('t',ctypes.c_double*3),('l',ctypes.c_double*5)]
class Mo(ctypes.Structure): _fields_=[('row',ctypes.c_uint32),('flip',ctypes.c_uint32),('w',ctypes.c_double*13),('lead',ctypes.c_uint32),('down',ctypes.c_uint32),('way',ctypes.c_double*6)]
f=ctypes.CDLL('/r/fast_shared')
INF=m.INF
for c in [('position', 0.002990720983665066, 1.5043287163920708e-10, -7.667400013029963e-05, 0.0029907209836652626, 0.0, 0.0, 3.172024546587467, 4.486344780132938, 19.484632632688786),
('position', 0.07299999999999682, 7.855656812607332e-10, -0.00013146272140285992, 0.073, 0.0, 0.0, 0.75, 19.936834531734597, 11.0),('position', 0.39, 0.0, 0.0, 2.4, 2.2, -24.0, 4.0, 40.0, 160.0),
('position', -0.004127615978479366, 0.016903665417574522, -0.5814407178307232, -0.0038, 0.0, 0.0, 3.4, 26.765803178067728, 10.0),('position', 0.051129251264107986, 7.027335218309777e-30, -6.970934630078018e-13, 0.051129251264107986, 0.0, 0.0, 2.0796171265196577, 5.969625696970538, 34574.93353256373)]:
    q=Req(0,(ctypes.c_double*3)(*c[1:4]),(ctypes.c_double*3)(*c[4:7]),(ctypes.c_double*5)(*c[7:10],0,0)); o=Mo(); k=f.fast_plan(ctypes.byref(q),ctypes.byref(o))
    w=list(o.w); s=-1 if o.flip else 1
    T=(2*w[8]+2*w[9]+w[10]+w[11]+w[12]-s*c[3]+s*c[6])/c[9]
    print(k,T,float(m.least(c)),(T/float(m.least(c))-1) if not k else 'REFUSED %d'%k,w[8:])
