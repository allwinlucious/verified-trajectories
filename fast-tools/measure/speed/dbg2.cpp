// dbg2 p0 v0 a0 pf vf af V A J: what the prototype, today and Rattle say, and the row
#include <dlfcn.h>
#include <cstdio>
#include <cstdlib>
#include "one.hpp"
int main(int c,char**v){motion_input i{};double x[9];for(int k=0;k<9;k++)x[k]=atof(v[k+1]);i.current={x[0],x[1],x[2]};i.target={x[3],x[4],x[5]};i.limits.v_max=x[6];i.limits.a_max=x[7];i.limits.j_max=x[8];
void*o=dlopen("./today.so",RTLD_NOW),*f=dlopen("./fast.so",RTLD_NOW);auto po=(decltype(&motion_plan))dlsym(o,"motion_plan");auto du=(decltype(&motion_duration))dlsym(o,"motion_duration");auto fp=(uint32_t(*)(const motion_input*,motion_trajectory*))dlsym(f,"fast_plan");
motion_trajectory t{};double T=-1;int e=po(&i,&t);du(&t,&T);printf("today %d %.17g row %u\n",e,T,t.row);
for(int k=0;k<2;k++){motion_trajectory y{};int w=k?fp(&i,&y):plan_one(&i,&y);double U=-1;du(&y,&U);double q[13];memcpy(q,y.words,104);printf("%s %s %.17g flip %u p %.17g z %.17g h %g k %g c %g\n",k?"rattle":"c++",why_name[w],U,y.flip,q[8],q[9],q[10],q[11],q[12]);}
{typedef __float128 Q;const Q J=i.limits.j_max;Q u=(Q)x[1]*J,w=(Q)x[4]*J,a=x[2],b=x[5],D=((Q)x[3]-x[0])*J*J;Q T=fabs(x[2]-x[5]);Q s=x[2]>x[5]?-1:1;Q v=u+(a+b)/2*T,X=u*T+a*T*T/2+s*T*T*T/6;Q q=(u<0?-u:u)+(w<0?-w:w)+a*a+b*b+(w-u<0?u-w:w-u);printf("ramp T %g: end v %g p %g of the allowance\n",(double)(T/J),(double)((v-w)/(q*0x1p-43Q)),(double)((X-D)/(q*T*0x1p-43Q)));}
if(auto fd=(uint32_t(*)(const motion_input*,double*))dlsym(f,"fast_debug")){double b[8];fd(&i,b);printf("bits off %g speed %g way %g top %.17g p-b %g z+f %g whole %g kind %g\n",b[0],b[1],b[2],b[3],b[4],b[5],b[6],b[7]);}
Joint j;prepare(0,i.current,i.target,i.limits,j);for(int d=0;d<2;d++){View o;j.view(o,d);printf("view %d back %d l %.17g r %.17g e %.17g x2 %.17g b %g f %g yT %g gap %.17g | way(-f) %.17g way(gap) %.17g way(-gap) %.17g crest %g\n",d,o.back,o.lo,o.hi,o.e,o.x2,o.b,o.f,o.yT,gap_of(o),o.way(-o.f),o.way(gap_of(o)),o.way(-gap_of(o)),o.crest(0,o.f));}}
