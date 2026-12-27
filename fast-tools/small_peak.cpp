// small_peak SEED CASES: large speeds that differ little, so that the first peak p = sqrt(e + f^2) is small beside them, and the target just beside the end of the
// first motion of all. Nothing is shorter than that motion (judged in 128 bits), whatever its errors at the end are.
#include <dlfcn.h>
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <cstring>
#include <random>
#include <algorithm>
#include <quadmath.h>
#include "motion.h"
typedef __float128 Q;
std::mt19937_64 g;double draw(double a,double b){return a+(b-a)*((g()>>11)*0x1p-53);}
int main(int c,char**v){void*o=dlopen("./today.so",RTLD_NOW),*f=dlopen(getenv("LIB")?getenv("LIB"):"./fast.so",RTLD_NOW);auto po=(decltype(&motion_plan))dlsym(o,"motion_plan");auto du=(decltype(&motion_duration))dlsym(o,"motion_duration");auto fp=(uint32_t(*)(const motion_input*,motion_trajectory*))dlsym(f,"fast_plan");
 g.seed(atoll(v[1]));long N=atol(v[2]);for(int form=0;form<4;form++){long n=0,ex=0,wrong=0,lon=0,sh=0,tw=0;double worst=0;int shown=0;
 for(long k=0;k<N;k++){double V=std::pow(2,draw(-3,3)),J=draw(1,100),A=std::pow(2,draw(-2,3)),u=draw(-1,1)*V,b=0,a=0,w;double eta=std::pow(10,draw(-13,-2));
  if(form&1){double s=std::sqrt(V*J)*std::pow(10,draw(-6,-.5));a=std::min(A,s)*draw(-1,1);b=std::min(A,s)*draw(-1,1);if(form==3&&b>0)b=-b;}
  w=u+((double)b*b+0*a)/(2*J)-a*a/(2*J)+V*eta;Q U=(Q)u*J,Z=(Q)w*J,l=U-(Q)a*a/2,r=Z-(Q)b*b/2,e=r-l;if(e<=0)continue;Q p=sqrtq(e+(Q)b*b);if(p>A||p<a)continue;Q T=(2*(p-b)+b-a);if(!(T>0))continue;Q m=r+(Q)b*b,x=(m+l)*2*p-(m+r)*2*b,d2=x-2*(U*a-Z*b)-((Q)b*b*b-(Q)a*a*a)*2/3;
  Q D=d2/(2*(Q)J*J);D+=fabsq(m)*T/J/J*(Q)(std::pow(10,draw(-15,-8))*(g()&1?1:-1));
  motion_input i{};i.current.v=u;i.current.a=a;i.target.v=w;i.target.a=b;i.target.p=(double)D;i.limits.v_max=1.5*std::max(std::fabs(u),std::fabs(w))+(a*a+b*b)/J;i.limits.a_max=A;i.limits.j_max=J;
  if(form&2){i.current.v*=-1;i.current.a*=-1;i.target.v*=-1;i.target.a*=-1;i.target.p*=-1;}
  motion_trajectory t{},y{};if(po(&i,&t))continue;n++;double R,S,L=(double)(T/J);du(&t,&R);if(R<L*(1-4e-16))tw++;if(fp(&i,&y)){ex++;continue;}du(&y,&S);if(S>R*(1+1e-9))lon++;if(S<R*(1-1e-9))sh++;
  if(S<L*(1-1e-15)){wrong++;worst=std::max(worst,1-S/L);if(shown++<(getenv("SHOW")?atoi(getenv("SHOW")):1)){double q[13],x[13];memcpy(q,y.words,104);memcpy(x,t.words,104);printf("ONE v52 NOT-THE-LEAST-TIME [first peak small beside the speeds, target beside the end of the first motion] request %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g | wrong %.17g %u %.17g %.17g %.17g %.17g %.17g | right %.17g %u %.17g %.17g %.17g %.17g %.17g | first %.17g\n",i.current.p,i.current.v,i.current.a,i.target.p,i.target.v,i.target.a,i.limits.v_max,i.limits.a_max,i.limits.j_max,S,y.flip,q[8],q[9],q[10],q[11],q[12],R,t.flip,x[8],x[9],x[10],x[11],x[12],L);}}}
 printf("form %d: %ld cases, exact path %ld, shorter than any motion %ld (by up to %.3g), today shorter %ld, longer than today %ld, shorter %ld\n",form,n,ex,wrong,worst,tw,lon,sh);}}
