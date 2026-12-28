// outs JOINTS KIND jerk|none ROUNDS CASES: starts outside the limits, ours with the way back, the exact planner, and Ruckig
#define main census_main
#include "census.cpp"
#undef main
#include <ctime>
#include <ruckig/ruckig.hpp>
static double now(){timespec t;clock_gettime(CLOCK_MONOTONIC_RAW,&t);return 1e9*t.tv_sec+t.tv_nsec;}
template<size_t N> int go(char**v){string k=v[2];bool jerk=v[3][0]=='j';int R=atoi(v[4]);size_t n=atol(v[5]);load2("./fast.so");g.seed(5);struct M{std::array<motion_joint,N> q;motion_input in;ruckig::InputParameter<N> r;};std::vector<M> m;ruckig::Ruckig<N> o;ruckig::Trajectory<N> tr;motion_trajectory one;std::array<motion_move,N> mv;std::array<Move,N> nw;std::array<Ramps,N> rp;
 out_=k.compare(0,4,"out-")==0;
 while(m.size()<n){M x{};for(auto&q:x.q)::one(q,k=="lowered"?"through":k,jerk);auto&q=x.q;
  if(k=="lowered"){double T;if(N==1){motion_input in{q[0].control,q[0].current,q[0].target,q[0].limits};if(motion_plan(&in,&one))continue;motion_duration(&one,&T);}else{motion_span s;if(motion_plan_joints(q.data(),N,nullptr,mv.data(),N,nullptr,nullptr)||motion_moves_duration(mv.data(),N,&s))continue;T=s.last;}double t=draw(0,1)*T;for(size_t i=0;i<N;i++){motion_state e;N==1?motion_sample(&one,t,&e):motion_move_sample(&mv[i],t,&e);q[i].current=e;if(!jerk)q[i].current.a=0;auto&l=q[i].limits;double c=draw(.3,1);int w=g()%3;if(w!=1)l.v_max*=c;if(w!=0)l.a_max*=c;if(std::fabs(q[i].target.v)>l.v_max)q[i].target.v=draw(-.8,.8)*l.v_max;}}
  for(size_t i=0;i<N;i++){auto&a=q[i];x.r.current_position[i]=a.current.p;x.r.current_velocity[i]=a.current.v;x.r.current_acceleration[i]=a.current.a;x.r.target_position[i]=a.target.p;x.r.target_velocity[i]=a.target.v;x.r.target_acceleration[i]=a.target.a;x.r.max_velocity[i]=a.limits.v_max;x.r.max_acceleration[i]=a.limits.a_max;if(jerk)x.r.max_jerk[i]=a.limits.j_max;}
  x.in={q[0].control,q[0].current,q[0].target,q[0].limits};m.push_back(x);}
 auto call=[&](int s,M&x)->int{int w;uint32_t t=0;if(s==0)w=N==1?motion_plan(&x.in,&one):motion_plan_joints(x.q.data(),N,nullptr,mv.data(),N,nullptr,nullptr);else if(s==1){if(N==1)w=jerk?a1(&x.in,&one,&bk[0],&t):a1p(&x.in,&rp[0],&bk[0],&t);else w=jerk?ag(x.q.data(),N,nw.data(),N,bk.data(),N,&t):agp(x.q.data(),N,rp.data(),N,bk.data(),N,&t);}else w=int(o.calculate(x.r,tr))<0;__asm__ volatile(""::"r"(&one),"r"(&nw),"r"(&rp),"r"(&tr):"memory");return w;};
 const char*nm[]={"today","ours","Ruckig"};std::vector<double> b[3];size_t no[3]={};for(int s=0;s<3;s++)b[s].assign(n,1e300);
 for(int s=0;s<3;s++)for(auto&x:m)no[s]+=call(s,x)!=0;
 for(int r=0;r<R;r++)for(int s=0;s<3;s++)for(size_t i=0;i<n;i++){double t=now();call(s,m[i]);b[s][i]=std::min(b[s][i],now()-t);}
 printf("%zu %-11s %-4s",N,v[2],v[3]);for(int s=0;s<3;s++){double a=0;for(double t:b[s])a+=t/n;std::sort(b[s].begin(),b[s].end());printf(" | %s mean %.0f med %.0f p99 %.0f max %.0f refused %zu",nm[s],a,b[s][n/2],b[s][n*99/100],b[s].back(),no[s]);}printf(" of %zu\n",n);return 0;}
int main(int c,char**v){int n=atoi(v[1]);return n==1?go<1>(v):n==2?go<2>(v):go<7>(v);}
