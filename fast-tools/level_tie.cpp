// level_tie SEED CASES: one joint whose start and target lie on one ramp from a0 to af, or a rounding error beside it; the target anywhere near the end of
// that ramp or far from it. Where an exact motion on the island of levels before the gap exists (judged in 128 bits), a longer answer is wrong.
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
 g.seed(atoll(v[1]));long N=atol(v[2]);long n[4]={},ex[4]={},isl[4]={},wrong[4]={},today[4]={},same[4]={},longer[4]={},shorter[4]={};double worst[4]={};int shown=0;
 for(long k=0;k<N;k++){int form=g()&3;double A=std::pow(2,draw(-3,3)),J=draw(1,100),V=std::pow(2,draw(-3,3));
  double a=-draw(0,1)*A,b=a*draw(0,1),v0=draw(-1,1)*V;if(g()%3==0){a=std::round(a*64)/64;b=std::round(b*64)/64;J=std::round(J);v0=std::round(v0*64)/64;}if(!(a<b&&b<0))continue;
  Q w=(Q)v0+((Q)b*b-(Q)a*a)/(2*(Q)J);double vf=(double)w;int s=(int)(g()%5)-2;if(g()&1)for(;s;s-=s>0?1:-1)vf=std::nextafter(vf,s>0?9e9:-9e9);
  Q T0=((Q)b-a)/J,d0=(Q)v0*T0+(Q)a*T0*T0/2+(Q)J*T0*T0*T0/6;double d=(double)d0;d+=(g()&1?1:-1)*(g()%5?std::pow(10,draw(-19,0)):draw(0,5));
  motion_input i{};i.current.v=v0;i.current.a=a;i.target.v=vf;i.target.a=b;i.target.p=d;i.limits.v_max=1.5*std::max({std::fabs(v0),std::fabs(vf)})+a*a/J+.1;i.limits.a_max=A;i.limits.j_max=J;
  // l > r, read backwards: b' = -af > 0, f' = -a0 > 0, levels -f' .. -g', p = sqrt(e+y^2)
  Q u=(Q)v0*J,z=(Q)vf*J,l=u-(Q)a*a/2,r=z-(Q)b*b/2,e=l-r;bool island=false;double Ti=0;
  if(e>=0){Q x2=2*((Q)d*J*J+u*a-z*b-((Q)a*a*a-(Q)b*b*b)/3),g2=(Q)b*b-e;if(g2>0){auto F=[&](Q y){Q p=sqrtq(e+y*y),m=l+y*y;return(m+r)*2*p+(m+l)*2*y;};Q y0=a,y1=-sqrtq(g2),x0=F(y0)-x2,x1=F(y1)-x2;if((x0<=0&&x1>=0)||(x0>=0&&x1<=0)){island=true;Ti=(double)((2*(sqrtq(e+y1*y1)+y1)+b-a)/J);}}}
  if(form&1){i.current.v*=-1;i.current.a*=-1;i.target.v*=-1;i.target.a*=-1;i.target.p*=-1;}if(form&2){std::swap(i.current,i.target);i.current.a*=-1;i.target.a*=-1;std::swap(i.current.p,i.target.p);}
  motion_trajectory t{},y{};if(po(&i,&t))continue;double T,S;du(&t,&T);n[form]++;isl[form]+=island;if(island&&T>Ti*(1+1e-9))today[form]++;uint32_t q=fp(&i,&y);if(q){ex[form]++;continue;}du(&y,&S);
  if(S>T*(1+1e-9)){longer[form]++;}if(S<T*(1-1e-9))shorter[form]++;
  if(island&&S>Ti*(1+1e-9)){wrong[form]++;worst[form]=std::max(worst[form],S/Ti);if(shown++<(getenv("SHOW")?atoi(getenv("SHOW")):3)){double w[13];memcpy(w,y.words,104);double x[13];memcpy(x,t.words,104);printf("ONE v52 NOT-THE-LEAST-TIME [the start and the target on one ramp, r a rounding error below l] request %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g | wrong %.17g %u %.17g %.17g %.17g %.17g %.17g | right %.17g %u %.17g %.17g %.17g %.17g %.17g | jump %a\n",i.current.p,i.current.v,i.current.a,i.target.p,i.target.v,i.target.a,i.limits.v_max,i.limits.a_max,i.limits.j_max,S,y.flip,w[8],w[9],w[10],w[11],w[12],T,t.flip,x[8],x[9],x[10],x[11],x[12],x[6]/J-1);}}}
 for(int k=0;k<4;k++)printf("%s%s: %ld cases, %ld on the island; exact path %ld; WRONG %ld (worst %.3g), today past the island %ld; longer than today %ld, shorter %ld\n",k&2?"reversed ":"",k&1?"mirrored":"as is",n[k],isl[k],ex[k],wrong[k],worst[k],today[k],longer[k],shorter[k]);}
