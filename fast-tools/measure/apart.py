import sys, ast, math, ctypes
sys.argv=['x','two_probe','still','0']
src=open('fast-tools/measure/show.py').read().split('rows=')[0]; exec(src)
def bow(q,down):
    P,U,B,D,W,F,V,A,J=q; s=-1 if down else 1
    return dict(u=s*U*J,w=s*W*J,b=s*B,f=s*F,cap=A,gain=.5*B*B+.5*F*F+s*(W-U)*J,way=s*2*(D-P)*J*J)
def look(o,t):
    all=t+(o['b']+o['f']); half=.5*all; off=o['b']-o['f']; cap=o['cap']
    if half>cap: last=cap-o['f']; gain,first,rest=cap*(all-cap),cap-o['b'],(all-2*cap)+last
    else: last=.5*(t+off); gain,first,rest=half*half,.5*(t-off),last
    fast=gain-o['gain']; sq=t*t; cubes=first*(sq+(t*rest+rest*rest))-last*(last*last); bend=o['b']*sq+cubes/3; run=2*o['u']*t
    past=(run-o['way'])+bend; pace=2*(o['w']+fast)+last*last; long=t+abs(o['b'])+abs(o['f'])
    hair=3.552713678800501e-15*(abs(o['u'])+abs(o['w'])+long*min(long,cap))+1e-190
    mist=5.329070518200751e-15*(abs(o['way'])+abs(run)+sq*(abs(o['b'])+min(1.5*t,3*cap)))+1e-190
    return dict(t=t,fast=fast,past=past,pace=pace,hair=hair,mist=mist,haze=4*hair)
def apart(o,x,time,may):
    a,z,rising=x; least=max(o['b'],o['f'])-min(o['b'],o['f'])
    print('  peaks',x,'time',time,'least',least)
    if not(0<=a<=z<=1e15) or least>a*(1+9e-16): print('  -> range'); return False
    F,L=look(o,a),look(o,z); print('  first',F,'\n  last ',L)
    lev=-(o['b']+o['f']); a0,a1=not lev>a,not lev>z
    be=lambda y:y['fast']+may+y['hair']<=0
    ah=lambda y:y['fast']-may-y['hair']>=0
    starts=not least<a or ((not lev<a or (a0 and be(F))) if rising else (not a0 and ah(F)))
    stops=z>=time or ((a1 and ah(L)) if rising else (a1 or be(L)))
    early1=(a>=time) or (((a0 and ah(F)) or o['gain']+may+F['hair']<=0) if rising else be(F))
    print('  starts',starts,'stops',stops,'at once',early1, 'level',lev)
    if starts and early1: return True
    if not starts or not stops: return False
    long=z-a; slip=1.8e-15*(abs(o['b'])+abs(o['f'])); bent=0 if a0 else 2.000001*(abs(o['f'])+slip)*long*long; wide=2.000000000004*may
    back,on=F['haze']+wide-F['pace'],L['pace']+L['haze']+wide
    e=lambda y,t:y['past']+y['mist']+wide*t+bent<0
    def later(y,t,sl): far=y['past']-y['mist']-wide*t-bent; return far>0 and far>1.000000001*sl*long, far, sl*long
    print('  early',e(F,a),e(L,z),'later',later(F,a,back),later(L,z,on),'wide',wide*a); 
    return (e(F,a) and e(L,z)) or later(F,a,back)[0] or later(L,z,on)[0]
def unpeaked(q,down,time,may):
    o=bow(q,down); print(' down',down,o); ends=o['b']+o['f']; cap=o['cap']
    whole=lambda x: x/cap+cap if x>cap*cap else 2*math.sqrt(max(x,0))
    wide=3e-15*(abs(o['b'])+abs(o['f']))+1e-90; long=abs(whole(o['gain'])-ends)+abs(o['b'])+abs(o['f'])
    edge=1.01*may+4e-15*(abs(o['u'])+abs(o['w'])+long*min(long,cap)); least,most=whole(o['gain']-edge),whole(o['gain']+edge)
    single=max(o['b'],o['f'])-min(o['b'],o['f']); floor=max(single,-ends); a=max(least-ends-wide,floor)
    if not apart(o,(a,max(min(most-ends+wide,time),a),True),time,may): return False
    if max(o['b'],o['f'])>=0: return True
    a=max(single,-most-ends-wide); to=min(min(-least-ends+wide,time),-ends)
    return apart(o,(a,max(to,a),False),time,may)
if __name__=='__main__':
    for k in ('still','eighths','tenths','phases','edge'):
        n=0
        for l in open(f'build/q/t_{k}.bad'):
            q=ast.literal_eval(l); r,o=probe(q); d=split(o)
            if r==1 or d['peaks']==[1.,1.]: continue
            n+=1
            if n>2: break
            print(k,q,'answer',d['two']['time'],'faults',d['two']); 
            for i,down in enumerate((False,True)):
                if d['peaks'][i]==0: print('   says',unpeaked(q[:9],down,d['time'],d['may']*1.000000001))
