// peak_limit SEED CASES: one joint whose speed limit is 1 to 300 parts in 10^16 below the peak speed of its motion without that limit. An answer that is
// shorter than today's exact one by more than two roundings is wrong.
#include <dlfcn.h>
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <cstring>
#include <random>
#include <algorithm>
#include "motion.h"
std::mt19937_64 g;double draw(double a,double b){return a+(b-a)*((g()>>11)*0x1p-53);}
int main(int c,char**v){void*o=dlopen("./today.so",RTLD_NOW),*f=dlopen(getenv("LIB")?getenv("LIB"):"./fast.so",RTLD_NOW);
 auto po=(decltype(&motion_plan))dlsym(o,"motion_plan");auto du=(decltype(&motion_duration))dlsym(o,"motion_duration");auto fp=(uint32_t(*)(const motion_input*,motion_trajectory*))dlsym(f,"fast_plan");
 g.seed(atoll(v[1]));long N=atol(v[2]);long n=0,ex=0,sh=0,lo=0;double worst=0;int shown=0;
 for(long k=0;k<N;k++){double A=std::pow(2,draw(-1,3)),J=draw(1,100),V=std::pow(2,draw(-2,3));motion_input i{};i.current.v=draw(-.5,.5)*V;i.current.a=draw(-.5,.5)*A;i.target.v=draw(-.5,.5)*V;i.target.a=g()%2?0:draw(-.5,.5)*A;i.target.p=draw(-3,3)*V*std::max(A/J,V/A);i.limits.v_max=100;i.limits.a_max=A;i.limits.j_max=J;
  motion_trajectory t{},y{};if(po(&i,&t))continue;double w[13];memcpy(w,t.words,104);long double p=w[8],h=w[10],l=((long double)i.current.v*(t.flip?-1:1))*J-(long double)i.current.a*i.current.a/2;long double m=(l+p*p+p*h)/J;if(!(w[8]>0&&w[9]>0&&m>0))continue;
  i.limits.v_max=(double)(m*(1-draw(0,300)*1e-16L));if(po(&i,&t))continue;double T,S;du(&t,&T);n++;if(fp(&i,&y)){ex++;continue;}du(&y,&S);if(S<T*(1-0x1p-51)){sh++;worst=std::max(worst,1-S/T);
   if(shown++<(getenv("SHOW")?atoi(getenv("SHOW")):0)){double z[13];memcpy(z,y.words,104);double x[13];memcpy(x,t.words,104);printf("ONE v53 NOT-THE-LEAST-TIME [the speed limit a rounding error below the peak without it] request %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g | wrong %.17g %u %.17g %.17g %.17g %.17g %.17g | right %.17g %u %.17g %.17g %.17g %.17g %.17g | jump %a\n",i.current.p,i.current.v,i.current.a,i.target.p,i.target.v,i.target.a,i.limits.v_max,i.limits.a_max,i.limits.j_max,S,y.flip,z[8],z[9],z[10],z[11],z[12],T,t.flip,x[8],x[9],x[10],x[11],x[12],x[6]/J-1);}}if(S>T*(1+0x1p-51))lo++;}
 printf("%ld cases, exact path %ld, shorter %ld (by up to %.3g), longer %ld\n",n,ex,sh,worst,lo);}
