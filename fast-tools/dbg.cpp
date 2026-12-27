#include <dlfcn.h>
#include <cstdio>
#include <random>
#include "plain.hpp"
int main(){void*o=dlopen("./today.so",RTLD_NOW);auto po=(decltype(&motion_plan))dlsym(o,"motion_plan");auto pj=(decltype(&motion_plan_joints))dlsym(o,"motion_plan_joints");auto md=(decltype(&motion_moves_duration))dlsym(o,"motion_moves_duration");
 motion_input i{};i.current={1,0,.125};i.target={1.75,0,0};i.limits.v_max=2.125;i.limits.a_max=7.875;i.limits.j_max=89.25;motion_trajectory t,u;plan_one(&i,&t);po(&i,&u);for(auto*x:{&t,&u}){printf("row %u flip %u:",x->row,x->flip);for(int k=8;k<13;k++){double w;std::memcpy(&w,&x->words[k],8);printf(" %.17g",w);}puts("");}
 std::mt19937_64 g(5);auto draw=[&](double a,double b){return a+(b-a)*((g()>>11)*0x1p-53);};int n=0;
 for(int k=0;k<200000&&n<400;k++){motion_joint q[2]{};for(auto&x:q){x.limits.v_max=draw(.5,3);x.limits.a_max=draw(1,10);x.limits.j_max=INFINITY;x.current.p=draw(-3,3);x.target.p=draw(-3,3);x.current.v=draw(-.5,.5);}motion_move m[2];Ramps y[2];pj(q,2,nullptr,m,2,nullptr,nullptr);if(plan_plain_group(q,2,y))continue;motion_span s;md(m,2,&s);if(s.last==y[0].T)continue;n++;
  printf("G %.17g %.17g",s.last,y[0].T);for(auto&x:q)printf(" %.17g %.17g %.17g %.17g",x.target.p-x.current.p,x.current.v,x.limits.v_max,x.limits.a_max);puts("");}}
