// next_speed SEED CASES: start and target without acceleration, whose speeds are neighbouring doubles: from 0 to 0 the acceleration needs 2 sqrt(|vf - v0| / j), so a
// shorter answer is wrong, whatever its errors at the end are, unless it takes no time.
#include <dlfcn.h>
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <cstring>
#include <random>
#include <algorithm>
#include "motion.h"
std::mt19937_64 g;double draw(double a,double b){return a+(b-a)*((g()>>11)*0x1p-53);}
int main(int c,char**v){void*o=dlopen("./today.so",RTLD_NOW),*f=dlopen(getenv("LIB")?getenv("LIB"):"./fast.so",RTLD_NOW);auto po=(decltype(&motion_plan))dlsym(o,"motion_plan");auto du=(decltype(&motion_duration))dlsym(o,"motion_duration");auto fp=(uint32_t(*)(const motion_input*,motion_trajectory*))dlsym(f,"fast_plan");
 g.seed(atoll(v[1]));long N=atol(v[2]),n=0,ex=0,wrong=0,lon=0;double worst=1;int shown=0;
 for(long k=0;k<N;k++){motion_input i{};double V=std::pow(2,draw(-3,3)),J=draw(1,100),u=draw(-1,1)*V,w=u;int s=1+g()%3;bool up=g()&1;while(s--)w=std::nextafter(w,up?99:-99);double least=2*std::sqrt(std::fabs(w-u)/J);
  i.current.v=u;i.target.v=w;i.target.p=u*least*draw(-2,2)*(g()%2?1:std::pow(10,draw(-6,1)));i.limits.v_max=1.1*V;i.limits.a_max=std::pow(2,draw(-2,3));i.limits.j_max=J;motion_trajectory t{},y{};if(po(&i,&t))continue;n++;double T,S;du(&t,&T);if(fp(&i,&y)){ex++;continue;}du(&y,&S);
  if(S>T*(1+1e-9))lon++;if(S>0&&S<least*(1-1e-12)){wrong++;worst=std::min(worst,S/least);if(shown++<(getenv("SHOW")?atoi(getenv("SHOW")):2)){double w[13],x[13];memcpy(w,y.words,104);memcpy(x,t.words,104);printf("ONE v52 NOT-THE-LEAST-TIME [no acceleration, speeds next to each other] request %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g | wrong %.17g %u %.17g %.17g %.17g %.17g %.17g | right %.17g %u %.17g %.17g %.17g %.17g %.17g\n",i.current.p,i.current.v,i.current.a,i.target.p,i.target.v,i.target.a,i.limits.v_max,i.limits.a_max,i.limits.j_max,S,y.flip,w[8],w[9],w[10],w[11],w[12],T,t.flip,x[8],x[9],x[10],x[11],x[12]);}}}
 printf("%ld cases, exact path %ld, shorter than any motion %ld (down to %.3g of it), longer than today %ld\n",n,ex,wrong,worst,lon);}
