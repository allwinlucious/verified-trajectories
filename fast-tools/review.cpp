#include <dlfcn.h>
#include <cmath>
#include <cstdio>
#include <cstring>
#include "motion.h"
motion_input in(double p,double v,double a,double P,double Vv,double Aa,double V,double A,double J){motion_input i{};i.current={p,v,a};i.target={P,Vv,Aa};i.limits.v_max=V;i.limits.a_max=A;i.limits.j_max=J;return i;}
int main(int c,char**v){void*o=dlopen(v[1],RTLD_NOW|RTLD_LOCAL);auto f=(uint32_t(*)(const motion_input*,motion_trajectory*))dlsym(o,"fast_plan");
 motion_input k[]={in(0,1,0,0,1+0x1p-52,0,2,1,1),in(0,0,1,1./3-0x1p-46,.5,0,2,1,1),in(0,0,0,5,2,0,2,1+0x1p-52,1),in(0,0,0,0,1+0x1p-51,0,2,1+0x1p-52,1),in(0,.5,.5,0,.5,.5,1,1,1),in(0,0,0,6997.9921875,0,0,1,1,1)};
 for(auto&i:k){motion_trajectory t{};uint32_t e=f(&i,&t);double d[13];memcpy(d,t.words,104);printf("code %u flip %u p %.17g z %.17g h %.17g k %.17g c %.17g\n",e,t.flip,d[8],d[9],d[10],d[11],d[12]);}}
