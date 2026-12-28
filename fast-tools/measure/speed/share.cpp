// share LIB COUNT: for one sampled joint, how often the quick way answers, by reading fast_debug_way
#include <dlfcn.h>
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <map>
#include <random>
#include "plain.hpp"
int main(int c,char**v){void*f=dlopen(v[1],RTLD_NOW);if(!f){puts(dlerror());return 2;}auto w=(uint32_t(*)(const motion_joint*))dlsym(f,"fast_debug_way");std::mt19937_64 g(1);auto draw=[&](double a,double b){return a+(b-a)*((g()>>11)*0x1p-53);};std::map<int,int> n;int all=atoi(v[2]);
 for(int i=0;i<all;){motion_joint x{};x.mode=MOTION_TIME;x.limits.v_max=draw(.5,3);x.limits.a_max=draw(1,10);x.limits.j_max=draw(10,100);x.current.p=draw(-3,3);x.target.p=draw(-3,3);do{x.current.v=draw(-.8,.8)*x.limits.v_max;x.current.a=draw(-.8,.8)*x.limits.a_max;}while(std::fabs(x.current.v+x.current.a*std::fabs(x.current.a)/(2*x.limits.j_max))>.99*x.limits.v_max);x.target.v=draw(-.8,.8)*x.limits.v_max;motion_move m;motion_span s;if(motion_plan_joints(&x,1,nullptr,&m,1,nullptr,nullptr)||motion_moves_duration(&m,1,&s))continue;motion_state e;motion_move_sample(&m,draw(0,1)*s.last,&e);x.current=e;n[w(&x)]++;i++;}
 for(auto&k:n)printf("way %d: %.2f %%\n",k.first,100.*k.second/all);}
