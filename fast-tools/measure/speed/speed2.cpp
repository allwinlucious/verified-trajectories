// speed JOINTS (rest|moving|through) (jerk|nojerk) ROUNDS CASES SEED: today, the new design and Ruckig in alternating rounds.
#include <algorithm>
#include <array>
#include <cstdio>
#include <cstdlib>
#include <ctime>
#include <random>
#include <string>
#include <vector>
#include <ruckig/ruckig.hpp>
#include "plain.hpp"
#include <linux/perf_event.h>
#include <sys/syscall.h>
#include <unistd.h>
extern "C"{int one_a(const motion_input*,motion_trajectory*);int one_b(const motion_input*,motion_trajectory*);int plain_a(const motion_input*,Ramps*);int plain_b(const motion_input*,Ramps*);
int group_a(const motion_joint*,int,Move*);int group_b(const motion_joint*,int,Move*);int pgroup_a(const motion_joint*,int,Ramps*);int pgroup_b(const motion_joint*,int,Ramps*);
uint32_t fast_plan(const motion_input*,motion_trajectory*);uint32_t fast_plain(const motion_input*,Ramps*) __attribute__((weak));uint32_t fast_group(const motion_joint*,size_t,Move*,size_t) __attribute__((weak));uint32_t fast_plain_group(const motion_joint*,size_t,Ramps*,size_t) __attribute__((weak));}
static int counter=-1;static long long count(){long long x=0;if(counter>=0&&read(counter,&x,8)!=8)x=0;return x;}
static void start_counter(){perf_event_attr a;memset(&a,0,sizeof a);a.type=PERF_TYPE_HARDWARE;a.size=sizeof a;a.config=PERF_COUNT_HW_INSTRUCTIONS;a.exclude_kernel=1;a.exclude_hv=1;counter=syscall(SYS_perf_event_open,&a,0,-1,-1,0);}
static double now(){timespec t;clock_gettime(CLOCK_MONOTONIC_RAW,&t);return 1e9*t.tv_sec+t.tv_nsec;}
static volatile double sink; static double sum;
template<size_t N> void go(char**v){
  std::string start=v[2];bool jerk=std::string(v[3])=="jerk";int rounds=atoi(v[4]);size_t cases=atol(v[5]);std::mt19937_64 g(atoll(v[6]));
  auto draw=[&](double a,double b){return a+(b-a)*((g()>>11)*0x1p-53);};
  struct M{std::array<motion_joint,N> j;motion_input in;ruckig::InputParameter<N> r;};std::vector<M> m;ruckig::Ruckig<N> otg;ruckig::Trajectory<N> tr;size_t exact=0,same=0,longer=0,shorter=0;long why[WHYS]={};
  std::array<motion_move,N> mv;std::array<Move,N> nw;std::array<Ramps,N> rp;motion_trajectory one;
  auto fresh=[&](int s,const M&x)->int{if(N==1){if(jerk)return s==1?one_a(&x.in,&one):s==2?one_b(&x.in,&one):fast_plan(&x.in,&one);return s==1?plain_a(&x.in,&rp[0]):s==2?plain_b(&x.in,&rp[0]):fast_plain?fast_plain(&x.in,&rp[0]):0;}
    if(jerk)return s==1?group_a(x.j.data(),N,nw.data()):s==2?group_b(x.j.data(),N,nw.data()):fast_group?fast_group(x.j.data(),N,nw.data(),N):0;return s==1?pgroup_a(x.j.data(),N,rp.data()):s==2?pgroup_b(x.j.data(),N,rp.data()):fast_plain_group?fast_plain_group(x.j.data(),N,rp.data(),N):0;};
  auto today=[&](const M&x)->uint32_t{return N==1?motion_plan(&x.in,&one):motion_plan_joints(x.j.data(),N,nullptr,mv.data(),N,nullptr,nullptr);};
  while(m.size()<cases){M x{};for(size_t i=0;i<N;i++){auto&q=x.j[i];q.mode=MOTION_TIME;q.limits.v_max=draw(.5,3);q.limits.a_max=draw(1,10);q.limits.j_max=draw(10,100);q.current.p=draw(-3,3);q.target.p=draw(-3,3);
     if(start!="rest")do{q.current.v=draw(-.8,.8)*q.limits.v_max;q.current.a=jerk?draw(-.8,.8)*q.limits.a_max:0;}while(std::fabs(q.current.v+q.current.a*std::fabs(q.current.a)/(2*q.limits.j_max))>.99*q.limits.v_max);
     if(start=="through"||start=="sampled")q.target.v=draw(-.8,.8)*q.limits.v_max;if(!jerk)q.limits.j_max=INFINITY;
     x.r.current_position[i]=q.current.p;x.r.current_velocity[i]=q.current.v;x.r.current_acceleration[i]=q.current.a;x.r.target_position[i]=q.target.p;x.r.target_velocity[i]=q.target.v;x.r.target_acceleration[i]=0;
     x.r.max_velocity[i]=q.limits.v_max;x.r.max_acceleration[i]=q.limits.a_max;if(jerk)x.r.max_jerk[i]=q.limits.j_max;}
    if(start=="sampled"){x.in={x.j[0].control,x.j[0].current,x.j[0].target,x.j[0].limits};double T;motion_state e;if(N>1){motion_span sp;if(motion_plan_joints(x.j.data(),N,nullptr,mv.data(),N,nullptr,nullptr)||motion_moves_duration(mv.data(),N,&sp))continue;double t=draw(0,1)*sp.last;bool bad=false;for(size_t i=0;i<N;i++){if(motion_move_sample(&mv[i],t,&e))bad=true;x.j[i].current=e;x.r.current_position[i]=e.p;x.r.current_velocity[i]=e.v;x.r.current_acceleration[i]=jerk?e.a:0;if(!jerk)x.j[i].current.a=0;}if(bad)continue;}
    else if(motion_plan(&x.in,&one)||motion_duration(&one,&T)||motion_sample(&one,draw(0,1)*T,&e))continue;else{x.j[0].current=e;x.r.current_position[0]=e.p;x.r.current_velocity[0]=e.v;x.r.current_acceleration[0]=e.a;}}
    x.in={x.j[0].control,x.j[0].current,x.j[0].target,x.j[0].limits};
    if(today(x)!=0||int(otg.calculate(x.r,tr))<0)continue;
    double T;if(N==1)motion_duration(&one,&T);else{motion_span s;motion_moves_duration(mv.data(),N,&s);T=s.last;}
    int w=fresh(3,x);why[w]++;if(w)exact++;else{double U;if(jerk){if(N==1)motion_duration(&one,&U);else U=nw[0].T;}else U=rp[0].T;double o=(U-T)/T;(std::fabs(o)<1e-12?same:o>0?longer:shorter)++;}
    m.push_back(x);}
  double clock;{std::vector<double> p(20001);for(auto&x:p){double t=now();x=now()-t;}std::sort(p.begin(),p.end());clock=p[p.size()/2];}
  const int S=5;std::vector<double> mean[S],best[S];double ins[S]={};start_counter();
  auto call=[&](int s,const M&x){if(s==0)sum+=today(x);else if(s<4){if(fresh(s,x))sum+=today(x);__asm__ volatile(""::"r"(&one),"r"(&nw),"r"(&rp):"memory");}else{sum+=int(otg.calculate(x.r,tr));__asm__ volatile(""::"r"(&tr):"memory");}};
  for(int r=-1;r<rounds;r++)for(int k=0;k<S;k++){int s=(k+r+S)%S;long long c0=count();double t=now();for(auto&x:m)call(s,x);double e=(now()-t)/m.size();long long c1=count();if(r>=0){mean[s].push_back(e);ins[s]=double(c1-c0)/m.size();}
    if(best[s].empty())best[s].assign(m.size(),1e300);for(size_t i=0;i<m.size();i++){double a=now();call(s,m[i]);double b=now()-a-clock;if(r>=0)best[s][i]=std::min(best[s][i],b);}}
  printf("%zu %-7s %-6s",N,v[2],v[3]);const char*n[]={"today","C++","C++v3","Rattle","Ruckig"};
  for(int s=0;s<S;s++){std::sort(mean[s].begin(),mean[s].end());std::sort(best[s].begin(),best[s].end());printf(" | %s %.0f med %.0f p99 %.0f max %.0f ins %.0f",n[s],mean[s][mean[s].size()/2],best[s][best[s].size()/2],best[s][best[s].size()*99/100],best[s].back(),ins[s]);}
  printf(" | exact path %zu of %zu, same %zu longer %zu shorter %zu",exact,m.size(),same,longer,shorter);for(int w=1;w<WHYS;w++)if(why[w])printf(" %s %ld",why_name[w],why[w]);puts("");sink=sum;}
int main(int c,char**v){int n=atoi(v[1]);if(n==1)go<1>(v);else if(n==3)go<3>(v);else if(n==6)go<6>(v);else go<7>(v);}
