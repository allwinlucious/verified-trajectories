#include <dlfcn.h>
#include <cstdio>
#include <cstdlib>
#include "plain.hpp"
int main(int c,char**v){motion_input i{};double x[6];for(int k=0;k<6;k++)x[k]=atof(v[k+1]);i.current={x[0],x[1],0};i.target={x[2],x[3],0};i.limits.v_max=x[4];i.limits.a_max=x[5];i.limits.j_max=INFINITY;
void*f=dlopen("./fast.so",RTLD_NOW);auto fp=(uint32_t(*)(const motion_input*,Ramps*))dlsym(f,"fast_plain");auto fg=(uint32_t(*)(const motion_joint*,size_t,Ramps*,size_t))dlsym(f,"fast_plain_group");
Ramps r{};int w=fp(&i,&r);printf("rattle %s T %.17g w %.17g t %.17g %.17g %.17g\n",why_name[w],r.T,r.w,r.t1,r.t2,r.t3);r={};w=plan_plain(&i,&r);printf("c++ %s T %.17g w %.17g t %.17g %.17g %.17g\n",why_name[w],r.T,r.w,r.t1,r.t2,r.t3);
motion_joint q{};q.current=i.current;q.target=i.target;q.limits=i.limits;r={};w=fg(&q,1,&r,1);printf("group %s T %.17g w %.17g t %.17g %.17g %.17g\n",why_name[w],r.T,r.w,r.t1,r.t2,r.t3);
typedef __float128 Q;Q d=((Q)x[2]-x[0]),e=((Q)x[3]*x[3]-(Q)x[1]*x[1])/2/x[5]*(x[3]>x[1]?1:-1);double T=fabs(x[3]-x[1])/x[5];printf("one ramp %.17g misses by %g, 16usT %g 8uVT %g group %g\n",T,(double)(d-e),16*0x1p-53*fmax(fabs(x[1]),fabs(x[3]))*T,8*0x1p-53*x[4]*T,0x1p-53*(2*fabs(x[3]-x[1])+fabs(x[1])+fabs(x[3]))*T);}
