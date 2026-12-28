// win JOINTS START ROUNDS CASES: three settings of the windows and Ruckig on the same requests, all with a jerk limit
#include <algorithm>
#include <array>
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <ctime>
#include <random>
#include <string>
#include <vector>
#include <dlfcn.h>
#include <ruckig/ruckig.hpp>
#include "plain.hpp"
typedef long double L;typedef uint32_t(*One)(const motion_input*,motion_trajectory*);typedef uint32_t(*Many)(const motion_joint*,size_t,Move*,size_t);
static double now(){timespec t;clock_gettime(CLOCK_MONOTONIC_RAW,&t);return 1e9*t.tv_sec+t.tv_nsec;}
struct End{L p,v,a;};
static End end(const motion_trajectory&m){const double*w=(const double*)((const char*)&m+8);L j=w[6],s=((const uint32_t*)&m)[1]?-1:1,p=w[8],z=w[9],h=w[10],k=w[11],c=w[12],a=w[2],v=w[1],x=0;
  auto to=[&](L b){L t=fabsl(b-a)/j,q=b>a?j:-j;x+=v*t+a*t*t/2+q*t*t*t/6;v+=a*t+q*t*t/2;a=b;};auto hold=[&](L t){t/=j;x+=v*t+a*t*t/2;v+=a*t;};
  to(s*p);hold(h);if(c>0){to(0);hold(c);}to(-s*z);hold(k);to(w[5]);return{x-((L)w[3]-(L)w[0]),v-(L)w[4],a-(L)w[5]};}
template<size_t N> int go(char**v){std::string start=v[2];int rounds=atoi(v[3]);size_t cases=atol(v[4]);std::mt19937_64 g(1);auto draw=[&](double a,double b){return a+(b-a)*((g()>>11)*0x1p-53);};
  struct M{std::array<motion_joint,N> j;motion_input in;ruckig::InputParameter<N> r;};std::vector<M> m;ruckig::Ruckig<N> otg;ruckig::Trajectory<N> tr;std::array<motion_move,N> mv;std::array<Move,N> nw;motion_trajectory one;
  const char*so[]={"./w0.so","./w8.so","./w12.so"},*lo[]={"./l0.so","./l8.so","./l6.so"};One f1[3],g1[3];Many fn[3];for(int i=0;i<3;i++){void*h=dlopen(so[i],RTLD_NOW|RTLD_LOCAL),*l=dlopen(lo[i],RTLD_NOW|RTLD_LOCAL);if(!h||!l){puts(dlerror());return 2;}f1[i]=(One)dlsym(h,"fast_plan");fn[i]=(Many)dlsym(h,"fast_group");g1[i]=(One)dlsym(l,"fast_plan");}
  while(m.size()<cases){M x{};for(size_t i=0;i<N;i++){auto&q=x.j[i];q.mode=MOTION_TIME;q.limits.v_max=draw(.5,3);q.limits.a_max=draw(1,10);q.limits.j_max=draw(10,100);q.current.p=draw(-3,3);q.target.p=draw(-3,3);
     if(start!="rest")do{q.current.v=draw(-.8,.8)*q.limits.v_max;q.current.a=draw(-.8,.8)*q.limits.a_max;}while(std::fabs(q.current.v+q.current.a*std::fabs(q.current.a)/(2*q.limits.j_max))>.99*q.limits.v_max);
     if(start=="through"||start=="sampled")q.target.v=draw(-.8,.8)*q.limits.v_max;}
    if(start=="sampled"){motion_span sp;if(motion_plan_joints(x.j.data(),N,nullptr,mv.data(),N,nullptr,nullptr)||motion_moves_duration(mv.data(),N,&sp))continue;double t=draw(0,1)*sp.last;for(size_t i=0;i<N;i++)motion_move_sample(&mv[i],t,&x.j[i].current);}
    for(size_t i=0;i<N;i++){auto&q=x.j[i];x.r.current_position[i]=q.current.p;x.r.current_velocity[i]=q.current.v;x.r.current_acceleration[i]=q.current.a;x.r.target_position[i]=q.target.p;x.r.target_velocity[i]=q.target.v;x.r.target_acceleration[i]=0;x.r.max_velocity[i]=q.limits.v_max;x.r.max_acceleration[i]=q.limits.a_max;x.r.max_jerk[i]=q.limits.j_max;}
    x.in={x.j[0].control,x.j[0].current,x.j[0].target,x.j[0].limits};m.push_back(x);}
  auto call=[&](int s,const M&x)->int{int w;if(s<3)w=N==1?f1[s](&x.in,&one):fn[s](x.j.data(),N,nw.data(),N);else w=int(otg.calculate(x.r,tr))<0;__asm__ volatile(""::"r"(&one),"r"(&nw),"r"(&tr):"memory");return w;};
  double clock;{std::vector<double> p(20001);for(auto&x:p){double t=now();x=now()-t;}std::sort(p.begin(),p.end());clock=p[p.size()/2];}
  std::vector<double> best[4];double mean[4]={};for(int s=0;s<4;s++)best[s].assign(m.size(),1e300);
  for(int r=-1;r<rounds;r++)for(int k=0;k<4;k++){int s=(k+r+4)%4;for(size_t i=0;i<m.size();i++){double a=now();call(s,m[i]);double b=now()-a-clock;if(r>=0)best[s][i]=std::min(best[s][i],b);}}
  std::vector<double> T[4];size_t no[4]={};L ep[4]={},ev[4]={},ea[4]={},sp[4]={},sv[4]={};size_t lists[3]={};
  for(int s=0;s<4;s++){for(auto&x:m){int w=call(s,x);if(w){no[s]++;T[s].push_back(NAN);continue;}double t;
      if(s==3){t=tr.get_duration();std::array<double,N> p,q,a;if constexpr(N==1){double P,Q,A;tr.at_time(t,P,Q,A);p[0]=P;q[0]=Q;a[0]=A;}else tr.at_time(t,p,q,a);for(size_t i=0;i<N;i++){L e=fabsl((L)p[i]-x.j[i].target.p),f=fabsl((L)q[i]-x.j[i].target.v);ep[s]=std::max(ep[s],e);ev[s]=std::max(ev[s],f);sp[s]+=e/N;sv[s]+=f/N;ea[s]=std::max(ea[s],fabsl((L)a[i]));}}
      else if(N==1){motion_duration(&one,&t);End e=end(one);ep[s]=std::max(ep[s],fabsl(e.p));ev[s]=std::max(ev[s],fabsl(e.v));sp[s]+=fabsl(e.p);sv[s]+=fabsl(e.v);ea[s]=std::max(ea[s],fabsl(e.a));motion_trajectory o;lists[s]+=g1[s](&x.in,&o)==77;}else t=nw[0].T;T[s].push_back(t);}
    for(double b:best[s])mean[s]+=b/m.size();std::sort(best[s].begin(),best[s].end());}
  const char*n[]={"table","1e-8","1e-6","Ruckig"};
  for(int s=0;s<4;s++){size_t sh=0,big=0,lg=0;double most=0,rel=0;for(size_t i=0;i<m.size();i++){double d=T[0][i]-T[s][i];if(d>1e-12*T[0][i])sh++;if(d>1e-3)big++;if(d<-1e-12*T[0][i])lg++;if(d>most)most=d;rel=std::max(rel,d/T[0][i]);}
    printf("%zu %-7s %-6s mean %.0f med %.0f p99 %.0f max %.0f | refused %zu lists %.2f %% | shorter %zu, by over 1 ms %zu, most %.3g s (%.3g of it), longer %zu | end p max %.1Le mean %.1Le v max %.1Le mean %.1Le a %.1Le\n",N,v[2],n[s],mean[s],best[s][best[s].size()/2],best[s][best[s].size()*99/100],best[s].back(),no[s],s<3?100.*lists[s]/m.size():0,sh,big,most,rel,lg,ep[s],sp[s]/m.size(),ev[s],sv[s]/m.size(),ea[s]);}
  return 0;}
int main(int c,char**v){return atoi(v[1])==1?go<1>(v):go<7>(v);}
