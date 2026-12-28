// lines of "v a vf af d V A J" times n: each joint alone, then together
#include <dlfcn.h>
#include <cstdio>
#include <vector>
#include "group.hpp"
int main(int c,char**v){void*f=dlopen("./fast.so",RTLD_NOW);auto fg=(uint32_t(*)(const motion_joint*,size_t,Move*,size_t))dlsym(f,"fast_group");auto gb=(uint32_t(*)(const motion_joint*,size_t,double*,size_t))dlsym(f,"fast_group_debug");char line[9000];
while(fgets(line,sizeof line,stdin)){for(char*p=line;*p;p++)if(strchr("[]|->d",*p)&&!(*p=='-'&&(p[1]>='0'&&p[1]<='9')))*p=' ';std::vector<double> x;char*p=line,*e;for(;;){double y=strtod(p,&e);if(e==p)break;x.push_back(y);p=e;}int n=x.size()/8;std::vector<motion_joint> q(n);std::vector<Move> m(n),m2(n);
for(int i=0;i<n;i++){double*y=&x[8*i];q[i]={};q[i].current={0,y[0],y[1]};q[i].target={y[4],y[2],y[3]};q[i].limits.v_max=y[5];q[i].limits.a_max=y[6];q[i].limits.j_max=y[7];}
printf("== n %d: rattle %s",n,why_name[fg(q.data(),n,m.data(),n)]);printf(" c++ %s T %.17g\n",why_name[plan_group(q.data(),n,m2.data())],m2[0].T);
for(int i=0;i<n;i++){m[0].T=0;int w=fg(&q[i],1,m.data(),1);motion_input in{0,q[i].current,q[i].target,q[i].limits};motion_trajectory t;double d=0;printf("  joint %d alone: %s %.17g kinds %u M %g cap %g",i,why_name[w],m[0].T,m[0].kinds,m[0].M,m[0].cap);
 if(gb){double b[12]={};gb(&q[i],1,b,12);printf(" | ");for(int k=0;k<12;k++)printf(" %.4g",b[k]);}puts("");}}}
