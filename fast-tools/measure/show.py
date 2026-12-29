import sys, ctypes, ast
from collections import Counter
lib=ctypes.CDLL('build/q/%s.so'%sys.argv[1]); n=int(sys.argv[3])
AT='why ends from to shut first back down b f e'.split()
def probe(q):
    b=(ctypes.c_double*12)()
    for i,x in enumerate(q[:9]): b[i+1]=x
    o=(ctypes.c_double*200)(); c=lib.fast_probe(b,o); return c,list(o)
def split(o):
    d=dict(first=dict(zip(AT,o[:11]))); W='time faults unbeaten p z h k c'.split()
    d['one']=dict(zip(W,o[11:19])); d['two']=dict(zip(W,o[19:27]))
    i=27
    for s in ('plus','minus'):
        d[s]=dict(short_of=o[i],slower=o[i+1],past=dict(zip(AT,o[i+2:i+13])),y=o[i+13],slow=o[i+14],long=o[i+15],short=o[i+16],first=dict(zip(AT,o[i+17:i+28])),ends=o[i+28],cr1=o[i+29],cr2=o[i+30]); i+=31
    d['peaks']=o[i:i+2]; d['time'],d['whole'],d['may']=o[i+2:i+5]; i+=5
    for s in ('PLUS','MINUS'): d[s]=dict(zip('x sure least-time guess-time kind root free'.split(),o[i:i+7])); i+=7
    return d
rows=[ast.literal_eval(l) for l in open(f'build/q/{sys.argv[2]}.bad') if l.strip()]
c=Counter()
for k,q in enumerate(rows):
    r,o=probe(q); d=split(o)
    if r==1: c['none found']+=1; key=None
    else:
        key=(d['one']['faults'],d['one']['unbeaten'],d['two']['faults'],d['two']['unbeaten'])+tuple((bool(d[s]['short_of'] or d[s]['slower']),bool(d[s]['cr1']),bool(d[s]['cr2']), d[s]['past']['why'],d[s]['past']['ends'],d[s]['slow'],d[s]['long'],d[s]['short'], d[s]['first']['why'],d[s]['first']['ends']) for s in('plus','minus'))+tuple(d['peaks'])
        c[key]+=1
    if k<n: print(q,r); [print('   ',a,b) for a,b in d.items()]
for k,v in c.most_common(12): print(v,k)
