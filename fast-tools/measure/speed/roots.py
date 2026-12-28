import sys,re
from least import *
def roots(q,dw,dd,s,p0,z0):
    # exact two-peak motion in direction s to (w+dw, D+dd), Newton from p0,z0 (offsets from b,-f)
    b,f,u,w,d=s*q['b'],s*q['f'],s*q['u'],s*(q['w']+dw),s*(q['D']+dd)
    def end(p,z):
        x,v,a=follow(u,b,[(p-b,1),(p+z,-1),(z+f,1)]);return v-w,x-d
    p,z=b+p0,z0-f
    for _ in range(60):
        h=mpf(2)**-90;e=end(p,z);a=end(p+h,z);c=end(p,z+h)
        m=[[(a[0]-e[0])/h,(c[0]-e[0])/h],[(a[1]-e[1])/h,(c[1]-e[1])/h]];det=m[0][0]*m[1][1]-m[0][1]*m[1][0]
        if det==0:return None
        dp=(-e[0]*m[1][1]+m[0][1]*e[1])/det;dz=(-m[0][0]*e[1]+m[1][0]*e[0])/det;p+=dp;z+=dz
        if abs(dp)+abs(dz)<mpf(10)**-45:break
    return p-b,z+f,2*(p+z)-b+f
N=mp.nstr
if __name__=="__main__":
  for l in [l for l in sys.stdin if l.startswith('longer')][:int(sys.argv[1])]:
      q=prob(l);S=mpf(float(re.search('drawn ([^ ]+)',l)[1]))*q['J'];dv,dx=row(q,S);th=mpf(7)/8
      print('b',N(q['b'],6),'f',N(q['f'],6),'S',N(S,6),'row',N(dv,4),N(dx,4))
      for s in (1,-1):
          for c in ((0,0),(1,1),(1,-1),(-1,1),(-1,-1)):
              out=[]
              half=(S+abs(q['f']-q['b']))/2
              for g in ((0,half-(0 if s*(q['f']-q['b'])>0 else abs(q['f']-q['b']))),((half-(0 if s*(q['f']-q['b'])<0 else 0)),0)):
                  try:r=roots(q,c[0]*th*dv,c[1]*th*dx,s,*g)
                  except Exception as e:r=None
                  out.append([N(x,6) for x in r[:2]]+[N(r[2]/S-1,4)] if r else None)
              print('  dir',s,'corner',c,out)
  