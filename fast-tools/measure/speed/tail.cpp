// tail LIB JOINTS jerk|none CASES: the slowest sampled requests of a group, and where their time goes (leaf functions by SIGPROF)
#include <dlfcn.h>
#include <signal.h>
#include <sys/time.h>
#include <time.h>
#include <ucontext.h>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <map>
#include <random>
#include <string>
#include <vector>
#include "plain.hpp"
static void*at[200000];static volatile int hits;static void tick(int,siginfo_t*,void*c){if(hits<200000)at[hits++]=(void*)((ucontext_t*)c)->uc_mcontext.gregs[REG_RIP];}
static double now(){timespec t;clock_gettime(CLOCK_MONOTONIC_RAW,&t);return 1e9*t.tv_sec+t.tv_nsec;}
int main(int c,char**v){void*f=dlopen(v[1],RTLD_NOW);if(!f){puts(dlerror());return 2;}int N=atoi(v[2]);bool jerk=v[3][0]=='j';size_t cases=atol(v[4]);
  auto fj=(uint32_t(*)(const motion_joint*,size_t,Move*,size_t))dlsym(f,"fast_group");auto fp=(uint32_t(*)(const motion_joint*,size_t,Ramps*,size_t))dlsym(f,"fast_plain_group");
  std::mt19937_64 g(c>5?atoi(v[5]):1);auto draw=[&](double a,double b){return a+(b-a)*((g()>>11)*0x1p-53);};std::vector<std::vector<motion_joint>> all;Move mv[16];Ramps rp[16];std::vector<motion_move> tm(N);
  while(all.size()<cases){std::vector<motion_joint> q(N);for(auto&x:q){x={};x.mode=MOTION_TIME;x.limits.v_max=draw(.5,3);x.limits.a_max=draw(1,10);x.limits.j_max=draw(10,100);x.current.p=draw(-3,3);x.target.p=draw(-3,3);do{x.current.v=draw(-.8,.8)*x.limits.v_max;x.current.a=jerk?draw(-.8,.8)*x.limits.a_max:0;}while(std::fabs(x.current.v+x.current.a*std::fabs(x.current.a)/(2*x.limits.j_max))>.99*x.limits.v_max);x.target.v=draw(-.8,.8)*x.limits.v_max;if(!jerk)x.limits.j_max=INFINITY;}
    motion_span s;if(motion_plan_joints(q.data(),N,nullptr,tm.data(),N,nullptr,nullptr)||motion_moves_duration(tm.data(),N,&s))continue;double t=draw(0,1)*s.last;for(int i=0;i<N;i++){motion_state e;motion_move_sample(&tm[i],t,&e);q[i].current=e;if(!jerk)q[i].current.a=0;}all.push_back(q);}
  auto run=[&](std::vector<motion_joint>&q){return jerk?fj(q.data(),N,mv,N):fp(q.data(),N,rp,N);};
  std::vector<std::pair<double,int>> t(cases,{1e300,0});for(int r=0;r<8;r++)for(size_t i=0;i<cases;i++){double a=now();run(all[i]);t[i]={std::min(t[i].first,now()-a),(int)i};}
  std::sort(t.rbegin(),t.rend());double mean=0,slow=0;size_t n=0;for(auto&x:t){mean+=x.first/cases;if(x.first>(jerk?4000:1500))slow+=x.first/cases,n++;}printf("mean %.0f  slowest %.0f, %.0f, %.0f, 1000th %.0f  over the threshold %zu of %zu, they add %.0f to the mean\n",mean,t[0].first,t[1].first,t[9].first,t[std::min(cases/1000,cases-1)].first,n,cases,slow);
  if(auto*C=(unsigned long*)dlsym(f,"COUNT")){for(int i=0;i<12;i++){C[0]=C[1]=C[2]=0;run(all[t[i].second]);printf("%.0f ns: lists %lu round %lu steps %lu\n",t[i].first,C[0],C[1],C[2]);}}if(getenv("SHOWQ"))for(int i=0;i<3;i++){printf("slow %.0f",t[i].first);for(auto&q:all[t[i].second]){const double*d=&q.current.p;printf(" | request %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g",q.current.p,q.current.v,q.current.a,q.target.p,q.target.v,q.target.a,q.limits.v_max,q.limits.a_max,q.limits.j_max);}puts("");}size_t m=getenv("TOP")?atoi(getenv("TOP")):std::min<size_t>(std::max<size_t>(n,20),300);struct sigaction a{};a.sa_sigaction=tick;a.sa_flags=SA_SIGINFO|SA_RESTART;sigaction(SIGPROF,&a,0);itimerval w{{0,1000},{0,1000}};setitimer(ITIMER_PROF,&w,0);double e=now()+3e9;while(now()<e)for(size_t i=0;i<m;i++)run(all[t[i].second]);w={};setitimer(ITIMER_PROF,&w,0);
  if(getenv("ADDR")){Dl_info b;dladdr((void*)(jerk?(void*)fj:(void*)fp),&b);FILE*o=fopen(getenv("ADDR"),"w");for(int i=0;i<hits;i++){Dl_info d;if(dladdr(at[i],&d)&&d.dli_fbase==b.dli_fbase)fprintf(o,"%lx\n",(long)((char*)at[i]-(char*)b.dli_fbase));}fclose(o);}std::map<std::string,int> k;for(int i=0;i<hits;i++){Dl_info d;k[dladdr(at[i],&d)&&d.dli_sname?d.dli_sname:"?"]++;}std::vector<std::pair<int,std::string>> o;for(auto&x:k)o.push_back({x.second,x.first});std::sort(o.rbegin(),o.rend());for(size_t i=0;i<o.size()&&i<12;i++)printf("  %4.1f %%  %.90s\n",100.*o[i].first/hits,o[i].second.c_str());}
