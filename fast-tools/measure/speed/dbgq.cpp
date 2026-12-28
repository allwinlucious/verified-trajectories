#include <dlfcn.h>
#include <cstdio>
#include <vector>
#include "plain.hpp"
int main(){void*f=dlopen("./fast.so",RTLD_NOW);auto fg=(uint32_t(*)(const motion_joint*,size_t,Ramps*,size_t))dlsym(f,"fast_plain_group");char line[9000];
while(fgets(line,sizeof line,stdin)){for(char*p=line;*p;p++)if(strchr("[]|->",*p)&&!(*p=='-'&&(p[1]>='0'&&p[1]<='9')))*p=' ';std::vector<double> x;char*p=line,*e;for(;;){double y=strtod(p,&e);if(e==p)break;x.push_back(y);p=e;}int n=x.size()/6;std::vector<motion_joint> q(n);std::vector<Ramps> r(n);
for(int i=0;i<n;i++){double*y=&x[6*i];q[i]={};q[i].current={y[0],y[1],0};q[i].target={y[2],y[3],0};q[i].limits.v_max=y[4];q[i].limits.a_max=y[5];q[i].limits.j_max=INFINITY;}
printf("== %d: %s\n",n,why_name[fg(q.data(),n,r.data(),n)]);double T=0;for(int i=0;i<n;i++){r[0]={};int w=fg(&q[i],1,r.data(),1);T=fmax(T,r[0].T);const auto&k=q[i];typedef __float128 Q;double ramp=fabs(k.target.v-k.current.v)/k.limits.a_max;Q d=(Q)k.target.p-k.current.p,g=((Q)k.current.v*k.current.v+(Q)k.target.v*k.target.v)/2+(k.current.v>0?-1:1)*d*k.limits.a_max;double gd=g;
printf("  %d alone %s T %.17g w %.17g one ramp %.17g square %g first %.17g last %.17g\n",i,why_name[w],r[0].T,r[0].w,ramp,gd,gd>0?(fabs(k.current.v)+fabs(k.target.v)-2*sqrt(gd))/k.limits.a_max:0,gd>0?(fabs(k.current.v)+fabs(k.target.v)+2*sqrt(gd))/k.limits.a_max:0);}}}
