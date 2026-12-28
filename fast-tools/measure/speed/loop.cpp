// loop: a move that is planned again from the sampled state every 1 ms, with every planner
#include <dlfcn.h>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <random>
#include <ruckig/ruckig.hpp>
#include "plain.hpp"
int main(int c,char**v){auto f=(uint32_t(*)(const motion_input*,motion_trajectory*))0;bool rk=!strcmp(v[1],"ruckig"),td=!strcmp(v[1],"today");if(!rk&&!td){void*h=dlopen(v[1],RTLD_NOW);if(!h){puts(dlerror());return 2;}f=(decltype(f))dlsym(h,"fast_plan");}if(td)f=(decltype(f))motion_plan;
 ruckig::Ruckig<1> o;ruckig::Trajectory<1> tr;motion_trajectory one;
 for(int moving=0;moving<2;moving++){std::mt19937_64 g(3);auto draw=[&](double a,double b){return a+(b-a)*((g()>>11)*0x1p-53);};int bad=0,late=0,l1=0,never=0;double worst=0;
  for(int i=0;i<300;i++){motion_input q{};q.limits.v_max=2;q.limits.a_max=5;q.limits.j_max=50;q.current.p=draw(-1,1);q.target.p=draw(-1,1);double w=draw(-1,1);q.target.v=moving?w:0;double T,T0=-1,all=0;bool stop=false;int n=0;
   for(;n<6000;n++){motion_state e;if(rk){ruckig::InputParameter<1> r;r.current_position={q.current.p};r.current_velocity={q.current.v};r.current_acceleration={q.current.a};r.target_position={q.target.p};r.target_velocity={q.target.v};r.target_acceleration={0};r.max_velocity={2};r.max_acceleration={5};r.max_jerk={50};if(int(o.calculate(r,tr))<0){stop=true;break;}T=tr.get_duration();tr.at_time(1e-3,e.p,e.v,e.a);}
     else{if(f(&q,&one)){stop=true;break;}motion_duration(&one,&T);if(motion_sample(&one,std::min(1e-3,T),&e)){stop=true;break;}}
     if(T0<0)T0=T;if(T<=1e-3){all+=T;break;}all+=1e-3;q.current=e;}
   if(stop){bad++;continue;}if(n==6000)never++;else{if(all>T0+1e-3)late++;if(all>T0+1e-9)l1++;worst=std::max(worst,all-T0);}}
  printf("%-10s target %s: refused %d, later by over 1 ns %d, over 1 ms %d, not there after 6 s %d, worst of the others %.3g s\n",v[1],moving?"moving":"at rest",bad,l1,late,never,worst);}}
