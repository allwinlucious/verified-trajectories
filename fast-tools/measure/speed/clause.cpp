// clause MODE(random|loop) JOINTS JERK(0|1) COUNT SEED: detours after a restart from a sampled state, target in motion, for today,
// the clause without a raise, and the clause with one more try under raised limits.
#include <dlfcn.h>
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <ctime>
#include <random>
#include <vector>
#include <algorithm>
#include "group.hpp"
#include "plain.hpp"
std::mt19937_64 g;double draw(double a,double b){return a+(b-a)*((g()>>11)*0x1p-53);}
static double now(){timespec t;clock_gettime(CLOCK_MONOTONIC_RAW,&t);return 1e9*t.tv_sec+t.tv_nsec;}
decltype(&motion_plan) po;decltype(&motion_duration) du;decltype(&motion_sample) sa;decltype(&motion_plan_joints) pj;decltype(&motion_moves_duration) md;decltype(&motion_move_sample) ms;
uint32_t(*fp[2])(const motion_input*,motion_trajectory*,uint32_t*);uint32_t(*fq[2])(const motion_input*,Ramps*,uint32_t*);
uint32_t(*fg[2])(const motion_joint*,size_t,Move*,size_t,uint32_t*);uint32_t(*fr[2])(const motion_joint*,size_t,Ramps*,size_t,uint32_t*);
motion_state plainat(const motion_state&c,double vf,double A,const Ramps&r,double t){double v=c.v,p=c.p,a=std::fmin(t,r.t1),s=r.w>=v?A:-A;p+=v*a+s*a*a/2;v=t>=r.t1?r.w:v+s*a;t-=a;if(t>0){a=std::fmin(t,r.t2);p+=v*a;t-=a;}if(t>0){s=vf>=r.w?A:-A;a=std::fmin(t,r.t3);p+=v*a+s*a*a/2;v+=s*a;}return{p,v,0};}
motion_state rowat(motion_state c,const Row&r,double B,double F,double J,double T,bool neg,bool mid,double t){
 double s=neg?-1:1,sb=mid?0:s*B,sf=mid?0:s*F;long double p=c.p,v=c.v,a=c.a;auto go=[&](double j,double d){d=std::fmin(d/J,t);if(!(d>0))return;t-=d;long double k=j*J;p+=v*d+a*d*d/2+k*d*d*d/6;v+=a*d+k*d*d/2;a+=k*d;};
 double len=(mid?std::fabs(B)+std::fabs(F):s*(F-B))+2*(r.p+r.z)+r.h+r.k+r.c,L=T*J-len,h=r.h,k=r.k,cc=r.c;if(cc>0||(h<=0&&k<=0&&r.p>=0&&r.z>=0))cc+=L;else if(h>=k)h+=L;else k+=L;
 if(mid)go(B>0?-1:1,std::fabs(B));go(s,r.p-sb);go(0,h);go(-s,r.p);go(0,cc);go(-s,r.z);go(0,k);go(s,r.z+sf);if(mid)go(F>0?1:-1,std::fabs(F));return{(double)p,(double)v,(double)a};}
motion_state moveat(const motion_joint&q,const Move&m,double J,double t){if(m.kinds==2)return rowat(q.current,m.high,q.current.a,q.target.a,J,m.T,m.M==0,false,t);
 auto x=rowat(q.current,m.high,q.current.a,q.target.a,J,m.T,false,m.apart,t),y=rowat(q.current,m.low,q.current.a,q.target.a,J,m.T,true,m.apart,t);double M=m.M;return{M*x.p+(1-M)*y.p,M*x.v+(1-M)*y.v,M*x.a+(1-M)*y.a};}
struct Tally{long plans=0,detours=0,exact=0,tries=0,refused=0,motions=0,with=0;double longest=0,sum=0;std::vector<float> ns;}TT[3];
// plans, and gives the duration and the state after a time
struct Answer{double T;std::vector<motion_state> next;};
bool plan(int side,const std::vector<motion_joint>&q,bool jerk,double dt,Answer&a){int n=q.size();Tally&z=TT[side];z.plans++;double best=1e18;uint32_t w=1,tries=0;motion_input in{};in.current=q[0].current;in.target=q[0].target;in.limits=q[0].limits;motion_trajectory t{};Ramps r[16]{};Move m[16]{};motion_move o[16]{};
 for(int k=0;k<2;k++){tries=0;double b=now();w=1;if(side){int e=side-1;w=n==1?(jerk?fp[e](&in,&t,&tries):fq[e](&in,r,&tries)):(jerk?fg[e](q.data(),n,m,n,&tries):fr[e](q.data(),n,r,n,&tries));}
  if(w){uint32_t e=n==1?po(&in,&t):pj(q.data(),n,nullptr,o,n,nullptr,nullptr);if(e){z.refused++;return false;}}best=std::min(best,now()-b);}
 z.ns.push_back(best);z.sum+=best;z.tries+=tries>0;if(side&&w)z.exact++;
 if(n==1&&(jerk||w))du(&t,&a.T);else if(w){motion_span sp;md(o,n,&sp);a.T=sp.last;}else a.T=jerk?m[0].T:r[0].T;
 double at=dt<0?draw(0,1)*a.T:dt;a.next.resize(n);for(int i=0;i<n;i++){if(n==1&&(jerk||w))sa(&t,at,&a.next[0]);else if(w)ms(&o[i],at,&a.next[i]);else if(jerk)a.next[i]=moveat(q[i],m[i],q[i].limits.j_max,at);else a.next[i]=plainat(q[i].current,q[i].target.v,q[i].limits.a_max,r[i],at);if(!jerk)a.next[i].a=0;}
 a.T-=dt<0?at:0;return true;}
int main(int c,char**v){bool loop=v[1][0]=='l';int n=atoi(v[2]);bool jerk=atoi(v[3]);long N=atol(v[4]);void*o=dlopen("./today.so",RTLD_NOW),*f=dlopen("./fast.so",RTLD_NOW);
#define G(x,s) x=(decltype(x))dlsym(o,s)
 G(po,"motion_plan");G(du,"motion_duration");G(sa,"motion_sample");G(pj,"motion_plan_joints");G(md,"motion_moves_duration");G(ms,"motion_move_sample");
#define H(x,s) x[0]=(decltype(x[0]+0))dlsym(f,"fast_" s);x[1]=(decltype(x[1]+0))dlsym(f,"fast_raised_" s)
 H(fp,"plan");H(fq,"plain");H(fg,"group");H(fr,"plain_group");
 for(int side=getenv("SHOW")?2:0;side<3;side++){g.seed(atoll(v[5]));Tally&z=TT[side];for(long k=0;k<N;k++){std::vector<motion_joint> q(n);for(auto&i:q){i={};i.limits.v_max=draw(.5,3);i.limits.a_max=draw(1,10);i.limits.j_max=draw(10,100);if(!jerk)i.limits.j_max=INFINITY;i.current.p=draw(-3,3);i.target.p=draw(-3,3);i.current.v=draw(-.6,.6)*i.limits.v_max;i.target.v=draw(-.6,.6)*i.limits.v_max;}
   double share=draw(0,1);Answer a;
   if(!loop){int e=0;bool ok=plan(0,q,jerk,-1,a);TT[0].plans--;if(ok){TT[0].ns.pop_back();}(void)e;if(!ok)continue;double rest=a.T;for(int i=0;i<n;i++)q[i].current=a.next[i];if(!plan(side,q,jerk,1e-3,a))continue;z.motions++;if(a.T>rest*(1+0x1p-10)+1e-9){z.detours++;z.with++;z.longest=std::max(z.longest,a.T-rest);}continue;}
   z.motions++;double last=-1;bool any=false;for(int s=0;s<6000;s++){if(!plan(side,q,jerk,1e-3,a))break;if(last>=0&&a.T>(last-1e-3)*(1+0x1p-10)+1e-9){if(side==2&&n==1&&getenv("SHOW")){motion_input in{};in.current=q[0].current;in.target=q[0].target;in.limits=q[0].limits;motion_trajectory t{};double T=-1;if(!po(&in,&t))du(&t,&T);double jt;memcpy(&jt,&t.words[6],8);motion_trajectory u{};uint32_t tr=0;double d3[4];int kk=0;for(int e:{1,32,1024}){auto w=in;auto L=[&](double x){uint64_t b;memcpy(&b,&x,8);b+=e;memcpy(&x,&b,8);return x;};w.limits.v_max=L(w.limits.v_max);w.limits.a_max=L(w.limits.a_max);if(jerk)w.limits.j_max=L(w.limits.j_max);motion_trajectory z{};d3[kk]=-1;if(jerk&&!fp[0](&w,&z,0))du(&z,&d3[kk]);kk++;}fp[1](&in,&u,&tr);fprintf(stderr,"left %.4g ours %.4g today %.4g todayraise %g tries %u k1 %.4g k32 %.4g k1024 %.4g | %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g\n",last-1e-3,a.T,T,(jt/in.limits.j_max-1)*0x1p52,tr,d3[0],d3[1],d3[2],in.current.p,in.current.v,in.current.a,in.target.p,in.target.v,in.target.a,in.limits.v_max,in.limits.a_max,in.limits.j_max);}z.detours++;any=true;z.longest=std::max(z.longest,a.T-last);}last=a.T;if(a.T<=1e-3)break;for(int i=0;i<n;i++)q[i].current=a.next[i];}z.with+=any;}
  std::sort(z.ns.begin(),z.ns.end());size_t m=z.ns.size();double sum=0;for(float x:z.ns)sum+=x;const char*nm[]={"today","clause","clause+raise"};
  printf("%s %d joint%s %s | %-12s | %ld plans of %ld | detours %ld (%.3f %%, %.3f a motion, in %.1f %% of the motions) longest %.3g s | exact %.4f %% second try %.3f %% refused %ld | ns mean %.0f median %.0f p99.9 %.0f slowest %.0f\n",loop?"loop":"random",n,n>1?"s":"",jerk?"jerk":"no jerk",nm[side],z.plans,z.motions,z.detours,100.*z.detours/z.plans,(double)z.detours/z.motions,100.*z.with/z.motions,z.longest,100.*z.exact/z.plans,100.*z.tries/z.plans,z.refused,sum/m,z.ns[m/2],z.ns[(size_t)(m*.999)],z.ns[m-1]);}
}
