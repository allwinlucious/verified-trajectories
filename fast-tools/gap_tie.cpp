// gap_tie SEED CASES: one joint whose start's acceleration b is a rounding error away from the peak of level 0, so that a gap of the levels just opens or
// is not there; the target is the end of a level next to 0. An answer is wrong if it is longer than today's for the same limits, or shorter than the first motion of all.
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
int main(int c,char**v){void*o=dlopen("./today.so",RTLD_NOW),*f=dlopen(getenv("LIB")?getenv("LIB"):"./fast.so",RTLD_NOW);
 auto po=(decltype(&motion_plan))dlsym(o,"motion_plan");auto du=(decltype(&motion_duration))dlsym(o,"motion_duration");auto fp=(uint32_t(*)(const motion_input*,motion_trajectory*))dlsym(f,"fast_plan");
 g.seed(atoll(v[1]));long N=atol(v[2]);int only=c>3?atoi(v[3]):-1;long n[5]={},ex[5]={},longer[5]={},shorter[5]={};double worst[5]={},least[5]={1,1,1,1,1};int shown=0;
 for(long k=0;k<N;k++){int form=g()&3,kind=g()%5;if(only>=0&&kind!=only)continue;double A=std::pow(2,draw(-3,3)),J=draw(1,100),b=draw(0,1)*A,af=kind==0?0:kind==1?draw(-1,1)*A:kind==2?draw(0,1)*A:kind==3?std::pow(10,draw(-9,-1))*A:0,vf=draw(-1,1)*A*A/J;
  if(kind==4){b=std::round(b*64)/64;J=std::exp2(std::round(draw(0,6)));vf=std::round(vf*64)/64;A=std::ceil(A*8)/8;if(g()&1)af=std::round(draw(-1,1)*A*64)/64;}if(!(b>0))continue;
  Q u=(Q)vf-((Q)b*b+(Q)af*af)/(2*(Q)J);double v0=(double)u;int s=(int)(g()%7)-3;if(kind!=4&&(g()&1))for(;s;s-=s>0?1:-1)v0=std::nextafter(v0,s>0?9e9:-9e9);
  Q U=(Q)v0*J,W=(Q)vf*J,l=U-(Q)b*b/2,r=W-(Q)af*af/2,e=r-l;double y=(g()%4?std::pow(10,draw(-19,0)):0)*(g()&1?1:-1)*A;Q yy=y,sq=e+yy*yy;if(sq<0)sq=(Q)b*b;if(sq>(Q)A*A)continue;Q p=sqrtq(sq),m=r+yy*yy,x2=(m+l)*2*p+(m+r)*2*yy;
  double d=(double)((x2/2-U*b+W*af+((Q)b*b*b-(Q)af*af*af)/3)/J/J);
  motion_input i{};i.current.v=v0;i.current.a=b;i.target.v=vf;i.target.a=af;i.target.p=d;i.limits.v_max=1.5*std::max({std::fabs(v0),std::fabs(vf)})+A*A/J+.1;i.limits.a_max=A;i.limits.j_max=J;
  if(form&1){i.current.v*=-1;i.current.a*=-1;i.target.v*=-1;i.target.a*=-1;i.target.p*=-1;}if(form&2){std::swap(i.current,i.target);i.current.a*=-1;i.target.a*=-1;std::swap(i.current.p,i.target.p);}
  motion_trajectory t{},z{};if(po(&i,&t))continue;double T,S;du(&t,&T);n[kind]++;if(fp(&i,&z)){ex[kind]++;continue;}du(&z,&S);double x6;memcpy(&x6,&t.words[6],8);
  // No motion is shorter than that of the first level, or than one ramp where that lands on the target, and today's answer to the limits as they are is the least time.
  Q g2=(Q)b*b-e,f0=af,y1=-f0;if(g2>0&&f0*f0<=g2&&!(f0>0&&f0*f0==g2))y1=sqrtq(g2);Q sq1=e+y1*y1,T1=2*y1+(sq1>(Q)A*A?sq1/A+A:2*sqrtq(sq1))+f0-b;if(T1>(Q)b-f0&&S<=(double)((Q)b-f0)/J*(1+1e-15))T1=(Q)b-f0;
  bool lo=S>T*(1+1e-13)&&x6==J,sh=(Q)S*J<T1*(1-1e-15Q)&&S<T*(1-1e-13);
  if(lo){longer[kind]++;worst[kind]=std::max(worst[kind],S/T-1);}if(sh){shorter[kind]++;least[kind]=std::min(least[kind],S/T);}
  if((lo||sh)&&shown++<(getenv("SHOW")?atoi(getenv("SHOW")):0)){double w[13];memcpy(w,z.words,104);double x[13];memcpy(x,t.words,104);printf("ONE v53 NOT-THE-LEAST-TIME [the start's acceleration a rounding error away from the peak of level 0] request %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g | wrong %.17g %u %.17g %.17g %.17g %.17g %.17g | right %.17g %u %.17g %.17g %.17g %.17g %.17g | jump %a\n",i.current.p,i.current.v,i.current.a,i.target.p,i.target.v,i.target.a,i.limits.v_max,i.limits.a_max,i.limits.j_max,S,z.flip,w[8],w[9],w[10],w[11],w[12],T,t.flip,x[8],x[9],x[10],x[11],x[12],x[6]/J-1);}}
 const char*name[]={"f = 0","any f","f above 0","f next to 0","grid"};for(int k=0;k<5;k++)printf("%s: %ld cases, exact path %ld; longer %ld (by %.3g), shorter %ld (to %.12g)\n",name[k],n[k],ex[k],longer[k],worst[k],shorter[k],least[k]);}
