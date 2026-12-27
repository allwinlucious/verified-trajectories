// a control loop that plans afresh every millisecond from the state that it sampled
#include <dlfcn.h>
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <random>
#include <cstring>
#include "motion.h"
struct Ramps{double T,w,t1,t2,t3;};
std::mt19937_64 g(7);double draw(double a,double b){return a+(b-a)*((g()>>11)*0x1p-53);}
int main(int c,char**v_){bool old=c>1;long why[16]={},bin[5]={},wbin[5]={};void*o=dlopen("./today.so",RTLD_NOW),*f=dlopen(getenv("LIB")?getenv("LIB"):"./fast.so",RTLD_NOW);auto po=(decltype(&motion_plan))dlsym(o,"motion_plan");auto du=(decltype(&motion_duration))dlsym(o,"motion_duration");auto sa=(decltype(&motion_sample))dlsym(o,"motion_sample");
 auto fp=(uint32_t(*)(const motion_input*,motion_trajectory*))dlsym(f,"fast_plan");auto fq=(uint32_t(*)(const motion_input*,Ramps*))dlsym(f,"fast_plain");
 for(int plain=0;plain<2;plain++)for(int rest=0;rest<2;rest++){long motions=0,plans=0,exact=0,jumps=0,with=0,refused=0;double longest=0;
  while(motions<200){motion_input i{};i.limits.v_max=draw(.5,3);i.limits.a_max=draw(1,10);i.limits.j_max=plain?INFINITY:draw(10,100);i.current.p=draw(-3,3);i.target.p=draw(-3,3);i.current.v=draw(-.6,.6)*i.limits.v_max;i.target.v=rest?0:draw(-.6,.6)*i.limits.v_max;
   motions++;double last=-1;bool any=false;for(int k=0;k<6000;k++){double T;uint32_t w=0;motion_state n;plans++;
    if(plain){Ramps r;w=old?1:fq(&i,&r);if(w){exact++;why[w]++;motion_trajectory t;if(po(&i,&t)||du(&t,&T)||sa(&t,1e-3,&n)){refused++;break;}}else{T=r.T;double t=1e-3,v=i.current.v,p=i.current.p,A=i.limits.a_max;double a=std::fmin(t,r.t1);double s=r.w>=v?A:-A;p+=v*a+s*a*a/2;v=t>=r.t1?r.w:v+s*a;t-=a;if(t>0){a=std::fmin(t,r.t2);p+=v*a;t-=a;}if(t>0){s=i.target.v>=r.w?A:-A;a=std::fmin(t,r.t3);p+=v*a+s*a*a/2;v+=s*a;}n={p,v,0};}}
    else{motion_trajectory t;w=old?1:fp(&i,&t);if(w&&!old&&getenv("SHOW")){static long n[16];if(n[w]++%997==0&&n[w]<6000)fprintf(stderr,"%u %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g\n",w,i.current.p,i.current.v,i.current.a,i.target.p,i.target.v,i.target.a,i.limits.v_max,i.limits.a_max,i.limits.j_max);}if(w){exact++;why[w]++;if(po(&i,&t)){refused++;break;}}if(du(&t,&T)||sa(&t,1e-3,&n)){refused++;break;}}
    if(last>=0&&T>last-1e-3+1e-3){jumps++;any=true;bin[last<2e-3?0:last<5e-3?1:last<2e-2?2:last<.1?3:4]++;longest=std::fmax(longest,T-last);if(jumps>200000)break;}
    if(w)wbin[T<2e-3?0:T<5e-3?1:T<2e-2?2:T<.1?3:4]++;last=T;if(T<=1e-3)break;i.current=n;}
   with+=any;}
  printf("%s, target %s: %ld motions, %ld plans, exact path %ld (%.4f %%), refused %ld, detours %ld (%.3f a motion, in %ld motions), longest %.3g s\n   detours by time left under 2, 5, 20, 100 ms, more: %ld %ld %ld %ld %ld; exact path the same: %ld %ld %ld %ld %ld; tie %ld root %ld check %ld start %ld lens %ld\n",plain?"no jerk limit":"jerk limit",rest?"at rest":"in motion",motions,plans,exact,100.*exact/plans,refused,jumps,(double)jumps/motions,with,longest,bin[0],bin[1],bin[2],bin[3],bin[4],wbin[0],wbin[1],wbin[2],wbin[3],wbin[4],why[6],why[7],why[9],why[3],why[4]);memset(why,0,sizeof why);memset(bin,0,sizeof bin);memset(wbin,0,sizeof wbin);}
}
