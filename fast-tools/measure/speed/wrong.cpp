// wrong LIB: what windows do to small moves, to chains and to a target passed in small steps
#include <dlfcn.h>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <random>
#include "plain.hpp"
typedef long double L;struct End{L p,v,a;};
static End end(const motion_trajectory&m){const double*w=(const double*)((const char*)&m+8);L j=w[6],s=((const uint32_t*)&m)[1]?-1:1,p=w[8],z=w[9],h=w[10],k=w[11],c=w[12],a=w[2],v=w[1],x=0;
  auto to=[&](L b){L t=fabsl(b-a)/j,q=b>a?j:-j;x+=v*t+a*t*t/2+q*t*t*t/6;v+=a*t+q*t*t/2;a=b;};auto hold=[&](L t){t/=j;x+=v*t+a*t*t/2;v+=a*t;};
  to(s*p);hold(h);if(c>0){to(0);hold(c);}to(-s*z);hold(k);to(w[5]);return{x-((L)w[3]-(L)w[0]),v-(L)w[4],a-(L)w[5]};}
int main(int c,char**v){void*h=dlopen(v[1],RTLD_NOW);if(!h){puts(dlerror());return 2;}auto f=(uint32_t(*)(const motion_input*,motion_trajectory*))dlsym(h,"fast_plan");std::mt19937_64 g(3);auto draw=[&](double a,double b){return a+(b-a)*((g()>>11)*0x1p-53);};
 motion_limits lim{};lim.v_max=2;lim.a_max=5;lim.j_max=50;motion_trajectory one;double T;printf("%s\n",v[1]);
 for(double d:{1e-3,1e-6,1e-8,1e-10}){L pe=0,ve=0,tt=0;int bad=0;for(int i=0;i<1000;i++){double s=draw(-1,1);motion_input q{};q.limits=lim;q.current.p=s;q.target.p=s+d*draw(.5,1);if(f(&q,&one)){bad++;continue;}motion_duration(&one,&T);End e=end(one);L D=(L)q.target.p-q.current.p;double full=4*cbrt((double)D/2/lim.j_max);pe=std::max(pe,fabsl(e.p)/D);ve=std::max(ve,fabsl(e.v));tt=std::max(tt,1-(L)T/full);}double pk=lim.j_max*pow(d/2/lim.j_max,2./3);printf("  small move %g: refused %d, end p off by up to %.2Lg of the move, end speed %.2Lg (%.2Lg of the move's top speed), time saved up to %.2Lg\n",d,bad,pe,ve,ve/pk,tt);}
 for(int nominal=0;nominal<2;nominal++){L sum=0,most=0,sv=0;int bad=0;motion_state at{};L carry=0;for(int i=0;i<1000;i++){motion_input q{};q.limits=lim;q.current=at;q.target.p=at.p+(i%2?-1:1)*draw(.1,1);q.target.v=draw(-1,1);if(f(&q,&one)){bad++;continue;}End e=end(one);sum+=e.p;most=std::max(most,fabsl(sum));sv=std::max(sv,fabsl(e.v));at=q.target;if(!nominal){at.p=(double)((L)q.target.p+e.p);at.v=(double)((L)q.target.v+e.v);carry=e.p;}}
  printf("  chain of 1000 moves, next start = %s: refused %d, final place off by %.2Lg, at most %.2Lg\n",nominal?"the asked target":"the true end",bad,nominal?fabsl(sum):fabsl(carry),nominal?most:(L)0);}
 for(double d:{1e-6,1e-8}){for(int back=0;back<2;back++){motion_state at{};double goal=0;double all=0;int bad=0;L off=0,mv=0;for(int i=0;i<1000;i++){goal+=d;motion_input q{};q.limits=lim;q.current=at;q.target.p=goal;if(f(&q,&one)){bad++;continue;}motion_duration(&one,&T);all+=T;End e=end(one);off=back?off+e.p:e.p;mv=std::max(mv,fabsl(e.v));at=q.target;if(!back){at.p=(double)((L)goal+e.p);at.v=(double)e.v;}}
  printf("  1000 steps of %g, next start = %s: refused %d, time %.4g s, end off by %.2Lg, end speed up to %.2Lg\n",d,back?"the asked target":"the true end",bad,all,fabsl(off),mv);}}
 {int bad=0,late=0;double worst=0;for(int i=0;i<300;i++){motion_input q{};q.limits=lim;q.current.p=draw(-1,1);q.target.p=draw(-1,1);q.target.v=draw(-1,1);if(f(&q,&one)){bad++;continue;}double T0,all=0;motion_duration(&one,&T0);int n=0;for(;n<20000;n++){motion_duration(&one,&T);if(T<=1e-3){all+=T;break;}motion_state e;if(motion_sample(&one,1e-3,&e)){bad++;break;}all+=1e-3;q.current=e;if(f(&q,&one)){bad++;break;}}if(all>T0+1e-3)late++;worst=std::max(worst,all-T0);}
  printf("  replanned every 1 ms from the sampled state, 300 moves: refused %d, later than the first plan %d, by up to %.3g s\n",bad,late,worst);}}
