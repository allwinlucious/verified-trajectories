import sys
from least import *
N=mp.nstr
for l in open('lg2.txt'):
    E=mpf(float(l.split('exact ')[1].split()[0]));T=float(l.split(' T ')[1].split()[0]);out=[]
    for p in l.split('|')[1:][:2]:
        q=prob('x request'+p.split('request')[1]);S=E*q['J']
        F=lambda *a:(feas(*a) or (mpf(-9),))
        r=[F(q,S*(1+mpf(e)),mpf(3)/4)[0] for e in('0','1e-14','3e-12')]
        r.append(F(q,S,mpf(1))[0])
        out.append([N(x,4) for x in r])
    print('ours/exact-1 %.3g'%(T/float(E)-1),'room at 3/4, now and 1e-14, 3e-12 later; at the whole row (below 0: cannot):',out)

