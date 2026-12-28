import sys,random; sys.path[:0]=['/work/python','/work/tests/checks','/work/bindings/python']
import ctypes,struct,math
new=ctypes.CDLL('/r/motion_shared'); old=ctypes.CDLL('/b/motion_shared')
class S(ctypes.Structure): _fields_=[(k,ctypes.c_double) for k in 'pva']
class L(ctypes.Structure): _fields_=[(k,ctypes.c_double) for k in ('v','a','j','vm','am')]
class I(ctypes.Structure): _fields_=[('c',ctypes.c_uint32),('s',S),('t',S),('l',L)]
class T(ctypes.Structure): _fields_=[('row',ctypes.c_uint32),('flip',ctypes.c_uint32),('w',ctypes.c_double*13),('lead',ctypes.c_uint32),('down',ctypes.c_uint32),('way',ctypes.c_double*6)]
def ask(lib,i):
    t=T(); c=lib.motion_plan(ctypes.byref(i),ctypes.byref(t)); d=ctypes.c_double(-1); e=-1
    if c==0: e=lib.motion_duration(ctypes.byref(t),ctypes.byref(d))
    return c,e,d.value,t
from collections import Counter
C=Counter(); shown=Counter()
for line in open('/s/count/inputs.txt'):
    k,r=line.rstrip('\n').split('\t')
    if k.startswith('group') : continue
    x=r.split(); q=[float.fromhex(v) if 'x' in v else float(v) for v in x[1:10]]
    i=I(int(x[0]),S(*q[:3]),S(*q[3:6]),L(*q[6:9],0,0)); a=ask(old,i); b=ask(new,i)
    if a[0]!=b[0]: v=f'code {a[0]} -> {b[0]}'
    elif a[0]: v='same error'
    elif b[1]: v='no duration %d'%b[1]
    elif abs(a[2]-b[2])<=1e-12*a[2]: v='same time'
    else: v='shorter' if b[2]<a[2] else 'LONGER'
    kk=k.split(' | ')[0]
    C[kk,v]+=1
    if v not in('same time','same error') and shown[kk,v]<3: shown[kk,v]+=1; print(kk,v,x[0],q,a[2],b[2],b[3].row,list(b[3].w)[6:] if b[1] and not b[0] else '')
for k,n in sorted(C.items()): print(n,*k)
