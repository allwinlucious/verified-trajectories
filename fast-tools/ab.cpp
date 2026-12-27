// ab OLD NEW SEED: time of fast_plan of two libraries in turn, one joint with a jerk limit, and how often each goes the exact way
#include <dlfcn.h>
#include <time.h>
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <random>
#include <vector>
#include <algorithm>
#include "motion.h"
std::mt19937_64 g;double draw(double a,double b){return a+(b-a)*((g()>>11)*0x1p-53);}
double now(){timespec t;clock_gettime(CLOCK_MONOTONIC_RAW,&t);return t.tv_sec*1e9+t.tv_nsec;}
typedef uint32_t(*F)(const motion_input*,motion_trajectory*);
int main(int c,char**v){void*o=dlopen("./today.so",RTLD_NOW);auto po=(decltype(&motion_plan))dlsym(o,"motion_plan");auto du=(decltype(&motion_duration))dlsym(o,"motion_duration");auto sa=(decltype(&motion_sample))dlsym(o,"motion_sample");
 F f[2]={(F)dlsym(dlopen(v[1],RTLD_NOW),"fast_plan"),(F)dlsym(dlopen(v[2],RTLD_NOW),"fast_plan")};g.seed(atoll(v[3]));
 for(int s=0;s<5;s++){std::vector<motion_input> q;while(q.size()<20000){motion_input i{};double V=i.limits.v_max=draw(.5,3),A=i.limits.a_max=draw(1,10),J=i.limits.j_max=draw(10,100);i.current.p=draw(-3,3);i.target.p=draw(-3,3);if(s){i.current.v=draw(-.6,.6)*V;i.current.a=draw(-.6,.6)*A;}if(s>=2)i.target.v=draw(-.6,.6)*V;if(s==3)i.target.a=draw(-.6,.6)*A;motion_trajectory t;if(po(&i,&t))continue;if(s==4){double T;du(&t,&T);motion_state z;if(sa(&t,draw(0,1)*T,&z))continue;i.current=z;}q.push_back(i);}
  long ex[2]={};for(int k=0;k<2;k++)for(auto&i:q){motion_trajectory t;ex[k]+=f[k](&i,&t)!=0;}
  std::vector<double> t[2];for(int r=0;r<41;r++)for(int j=0;j<2;j++){int k=j^(r&1);motion_trajectory x;double a=now();for(auto&i:q){f[k](&i,&x);__asm__ volatile(""::"r"(&x):"memory");}t[k].push_back((now()-a)/q.size());}
  for(auto&x:t)std::sort(x.begin(),x.end());const char*n[]={"from rest","to rest","through","target accelerates","restart"};printf("%-20s ns old %.1f new %.1f (medians %.1f %.1f) exact old %ld new %ld of %zu\n",n[s],t[0][2],t[1][2],t[0][20],t[1][20],ex[0],ex[1],q.size());}}
