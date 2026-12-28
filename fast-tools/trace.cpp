#include <dlfcn.h>
#include <cstdio>
#include <cstdlib>
#define TRACE
#include "group.hpp"
int main(){void*o=dlopen("./today.so",RTLD_NOW);auto pj=(decltype(&motion_plan_joints))dlsym(o,"motion_plan_joints");auto md=(decltype(&motion_moves_duration))dlsym(o,"motion_moves_duration");
 double c[][18]={{1.375,-0.5,-3.5,1,-1.5,0,2.125,8.125,45.125,-0.25,-1.25,1.375,-1.125,-0.5,0,1.875,5.25,40.25},
 {-2.0846903619527772,-0.53788738314044227,3.5368811153232746,-2.2504455259380287,-0.9223610540704158,0,2.0460736121200735,5.6676864787234731,55.159959695132173,0.15411643496070271,0.16926581927466244,1.8294326529210012,0.30404248779273829,0.47684331007230552,0,0.98585299403465365,2.8924465834690638,91.82814504693296}};
 for(auto&x:c){motion_joint q[2]{};for(int i=0;i<2;i++){double*y=x+9*i;q[i].current={y[0],y[1],y[2]};q[i].target={y[3],y[4],y[5]};q[i].limits.v_max=y[6];q[i].limits.a_max=y[7];q[i].limits.j_max=y[8];}
  Move m[2];int w=plan_group(q,2,m);motion_move a[2];pj(q,2,nullptr,a,2,nullptr,nullptr);motion_span s;md(a,2,&s);printf("%s new %.17g today %.17g\n",why_name[w],m[0].T,s.last);
  for(int i=0;i<2;i++){double lo=0;bool was=false;for(double T=.001;T<1.2;T+=.0005){Joint k;prepare(0,q[i].current,q[i].target,q[i].limits,k,true);Mix z;double S=T*k.J;int f=mix(S,k.l.h,k.r.h,k.ul.h,k.ur.h,k.a0,k.af,(k.even+k.odd).h,(k.even-k.odd).h,k.A,k.vjj.h,0,false,z);if((f==1)!=was){printf("  joint %d %s at %.4f (side %d, level %.4g, A %.4g)\n",i,f==1?"possible":"blocked",T,z.side,z.side==0?z.hi.level:z.lo.level,k.A);was=f==1;}}(void)lo;}
 }}
