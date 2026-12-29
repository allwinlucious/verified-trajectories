import sys
argv=sys.argv; sys.argv=['x',argv[1],'still','0']; exec(open('fast-tools/measure/show.py').read().split('rows=')[0])
import ast
for k in argv[2:]:
    for l in open(f'build/q/t_{k}.bad'):
        q=ast.literal_eval(l); r,o=probe(q); d=split(o)
        if r: print(q,'none'); continue
        print(k,q[1:10],'T-least',d['two']['time']-q[9]); 
        for s in('plus','minus'):
            if not((d[s]['short_of'] or d[s]['slower']) or d[s]['cr1'] or d[s]['cr2']): e=d[s]['past']; print('   ',s,{**d[s.upper()]},'y',d[s]['y'],'from',e['from'],'to',e['to'] if e['shut'] else None,'b',e['b'],'f',e['f'],'e',e['e'])
        if d['peaks']!=[1.,1.]: print('    peaks',d['peaks'])
