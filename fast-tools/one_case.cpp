#define TRACE
#include <cstdio>
#include "group.hpp"
int main(){motion_joint q[2]{};double c[2][8]={{0.85534622293908369,-2.56128606460774,0.93502542011997314,0,2.3356530233604822,1.5112320569807396,4.0072830709283709,56.962562172506672},{1.7015605420692632,0.90563271149279001,1.004140412573427,0,1.1636464678225895,2.9233800806019947,2.2828342199121834,13.804593723429562}};
for(int i=0;i<2;i++){double*x=c[i];q[i].current={0,x[0],x[1]};q[i].target={x[4],x[2],x[3]};q[i].limits.v_max=x[5];q[i].limits.a_max=x[6];q[i].limits.j_max=x[7];}
Move m[2];printf("%s T %.17g\n",why_name[plan_group(q,2,m)],m[0].T);
for(int i=0;i<2;i++){Joint k;prepare(0,q[i].current,q[i].target,q[i].limits,k,true);for(int d=0;d<2;d++){View w;k.view(w,d);printf("joint %d view %d back %d lo %g hi %g e %g x2 %g b %g f %g yT %g gap %g time at -f %g\n",i,d,w.back,w.lo,w.hi,w.e,w.x2,w.b,w.f,w.yT,gap_of(w),w.time(-w.f)/k.J);}}}
