// census LIB KIND JOINTS (jerk|none) COUNT SEED [show]: which requests of a kind the fast planner refuses, and at which place, where the exact planner answers.
#include <dlfcn.h>
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <map>
#include <random>
#include <sstream>
#include <string>
#include <vector>
#include <quadmath.h>
#include "plain.hpp"
using std::string; typedef long double L;
std::mt19937_64 g; double draw(double a,double b){return a+(b-a)*((g()>>11)*0x1p-53);} double lg(double a,double b){return std::pow(10,draw(a,b));} double sg(){return g()&1?1:-1;}
const char*name(int w){static std::map<int,const char*>m={{1,"input"},{3,"start"},{4,"lens"},{6,"tie"},{7,"root"},{8,"long"},{9,"check"},{10,"cover"},{11,"blocked"},{12,"refused"},{20,"turn"},{21,"turn-way"},{22,"gap"},{23,"gap-front"},{24,"gap-back"},{25,"other"},{26,"first-way"},{27,"short"},{28,"short-later"},{29,"later"},{30,"slight"},{31,"edge"},{32,"tiny"},{33,"cancel"}};static char t[9];if(w>=100){sprintf(t,"x%d",w-100);return strdup(t);}return m.count(w)?m[w]:"?";}
struct Back{uint32_t kind,down;double p0,v0,a0,rate,d1,d2;motion_state start;};std::array<Back,16> bk;bool any=false;uint32_t(*f1)(const motion_input*,motion_trajectory*,uint32_t*),(*f1p)(const motion_input*,Ramps*,uint32_t*),(*fg)(const motion_joint*,size_t,Move*,size_t,uint32_t*),(*fgp)(const motion_joint*,size_t,Ramps*,size_t,uint32_t*);
void load(const char*p){void*f=dlopen(p,RTLD_NOW);if(!f){puts(dlerror());exit(2);}f1=(decltype(f1))dlsym(f,"fast_raised_plan");f1p=(decltype(f1p))dlsym(f,"fast_raised_plain");fg=(decltype(fg))dlsym(f,"fast_raised_group");fgp=(decltype(fgp))dlsym(f,"fast_raised_plain_group");}
uint32_t(*a1)(const motion_input*,motion_trajectory*,Back*,uint32_t*),(*a1p)(const motion_input*,Ramps*,Back*,uint32_t*),(*ag)(const motion_joint*,size_t,Move*,size_t,Back*,size_t,uint32_t*),(*agp)(const motion_joint*,size_t,Ramps*,size_t,Back*,size_t,uint32_t*);
void load2(const char*p){void*f=dlopen(p,RTLD_NOW);a1=(decltype(a1))dlsym(f,"fast_any_plan");a1p=(decltype(a1p))dlsym(f,"fast_any_plain");ag=(decltype(ag))dlsym(f,"fast_any_group");agp=(decltype(agp))dlsym(f,"fast_any_plain_group");any=a1!=0;}
std::vector<std::vector<motion_joint>> kept;
void readkept(bool jerk){for(const char*fn:{"tests/checks/fast_group_wrong.txt","fast-tools/measure/speed/wrong-answers.txt"}){std::ifstream f(fn);string l;while(std::getline(f,l)){std::vector<motion_joint> v;size_t i=0;while((i=l.find("request ",i))!=string::npos){i+=8;std::istringstream s(l.substr(i));double x[9];string t;int k=0;while(k<9&&s>>t){char*e;x[k]=strtod(t.c_str(),&e);if(*e)break;k++;}if(k<9)break;motion_joint q{};q.mode=MOTION_TIME;q.current={x[0],x[1],x[2]};q.target={x[3],x[4],x[5]};q.limits.v_max=x[6];q.limits.a_max=x[7];q.limits.j_max=x[8];if((x[8]!=INFINITY)==jerk)v.push_back(q);}if(!v.empty())kept.push_back(v);}}}
bool out_=false;bool ok(const motion_joint&q){if(out_)return true;auto&l=q.limits;double j=l.j_max;auto s=[&](double v,double a){return std::fabs(v)<=l.v_max&&std::fabs(a)<=l.a_max&&std::fabs(v+(std::isinf(j)?0:a*std::fabs(a)/(2*j)))<=l.v_max;};return s(q.current.v,q.current.a)&&s(q.target.v,-q.target.a);}
std::uniform_real_distribution<double> unused_;double nudge(double x){int k=g()%5;if(k==0)return x;if(k<3){int n=1+g()%8;double d=sg()*INFINITY;while(n--)x=std::nextafter(x,d);return x;}return x*(1+sg()*lg(-17,-6));}
void one(motion_joint&q,const string&k,bool jerk){for(;;){q=motion_joint{};q.mode=MOTION_TIME;auto&l=q.limits;auto&c=q.current;auto&t=q.target;l.v_max=draw(.5,3);l.a_max=draw(1,10);l.j_max=draw(10,100);c.p=draw(-3,3);t.p=draw(-3,3);
   if(k=="wild"){l.v_max=lg(-6,9);l.a_max=lg(-6,9);l.j_max=lg(-6,9);if(g()%2){l.v_max=std::min(l.v_max,999.);l.a_max=l.v_max*lg(-2,3);l.a_max=std::min(std::max(l.a_max,1e-6),9e8);l.j_max=l.a_max*lg(-2,3);l.j_max=std::min(std::max(l.j_max,1e-6),9e8);}double s=std::min(l.v_max,std::min(l.a_max,l.j_max))*lg(-4,3);c.p=draw(-1,1)*s;t.p=c.p+draw(-1,1)*s;}
   double j=l.j_max;
   if(k=="grid"){auto e=[&](double a,double b){return std::round(draw(a,b)*8)/8;};l.v_max=e(.5,3);l.a_max=e(1,10);l.j_max=j=e(10,100);if(g()%2){l.v_max=1+g()%3;l.a_max=1+g()%3;l.j_max=j=1+g()%3;}c={e(-3,3),e(-1,1)*l.v_max,e(-1,1)*l.a_max};t={e(-3,3),e(-1,1)*l.v_max,g()%2?0:e(-1,1)*l.a_max};}
   else if(k!="rest"&&k!="tinyrest"){c.v=draw(-.8,.8)*l.v_max;c.a=draw(-.8,.8)*l.a_max;if(k!="moving")t.v=draw(-.8,.8)*l.v_max;if(k=="target"||((k=="ties"||k=="wild"||k=="limit"||k=="tiny")&&g()%2))t.a=draw(-.8,.8)*l.a_max;if((k=="ties"||k=="tiny")&&g()%4==0)c.a=0;}
   if(k.compare(0,4,"out-")==0){double e=1+lg(-3,1);int w=k=="out-v"?0:k=="out-a"?1:k=="out-both"?2:k=="out-settled"?3:4;if(w==0||w==2)c.v=sg()*l.v_max*e;if(w==0)c.a=0;if(w==1)c.a=sg()*l.a_max*e,c.v=draw(-.8,.8)*l.v_max;if(w==2)c.a=sg()*l.a_max*(1+lg(-3,1));
     if(w==3){do{c.a=draw(-1,1)*l.a_max;c.v=std::copysign(l.v_max*draw(.7,1),c.a);}while(!(std::fabs(c.v+c.a*std::fabs(c.a)/(2*j))>l.v_max));}
     if(w==4){c.v=sg()*l.v_max;int n=1+g()%200;double x=g()%2?1+lg(-13,-9):1;while(n--)c.v=std::nextafter(c.v,sg()*INFINITY);c.v*=x;if(jerk&&g()%2)c.a=std::copysign(l.a_max*lg(-9,-1),c.v);}
     if(g()%2)t.v=draw(-.8,.8)*l.v_max;else t.v=0;t.a=0;}
   if(k=="limit"){double e=g()%3?1-lg(-17,-4):1;int w=g()%4;if(w==0)c.v=sg()*l.v_max*e,c.a=0;if(w==1)c.a=sg()*l.a_max*e;if(w==2)c.v=std::copysign(l.v_max*e-c.a*c.a/(2*j),c.a);if(w==3)t.v=sg()*l.v_max*e,t.a=0;if(g()%3==0)t.v=sg()*l.v_max,t.a=0;if(!jerk&&w==1)c.v=sg()*l.v_max;}
   if(!jerk){l.j_max=j=INFINITY;c.a=t.a=0;}
   if(k=="tinyrest")t.p=c.p+sg()*lg(-15,-3);
   if(k=="tiny"){double e=lg(-12,-1);t.v=c.v*(1+sg()*(g()%2?e:0));if(jerk)t.a=c.a*(1+sg()*(g()%2?e:0));t.p=c.p+sg()*lg(-15,-3);}
   if(k=="ties"){ // the target next to the end of a short motion, or with equal ends
     L u=c.v,b=c.a,f=t.a,A=l.a_max,J=j,x=0,v=u;int w=g()%4;
     if(!jerk){L T=fabsl((L)t.v-u)/A;x=(u+t.v)/2*T;t.p=nudge(c.p+(double)x);}
     else if(w==0){L T=fabsl(f-b)/J,s=f>b?J:-J;x=u*T+b*T*T/2+s*T*T*T/6;t.v=nudge((double)(u+(b+f)/2*T));t.p=nudge((double)(c.p+x));}
     else if(w<3){L best=1e30,bx=0;for(int s=1;s>=-1;s-=2){L B=s*b,F=s*f,G=J*s*((L)t.v-u)+(B*B+F*F)/2,m=std::max(B,F);if(G<0||(m>0&&G<m*m))continue;L p=std::min(sqrtl(G),A),h=G>A*A?(G/A-A)/J:0;L a=B,y=s*u,z=0,T=0;for(auto&e:std::initializer_list<std::pair<L,L>>{{(p-B)/J,J},{h,0},{(p-F)/J,-J}}){L q=e.first;z+=y*q+a*q*q/2+e.second*q*q*q/6;y+=a*q+e.second*q*q/2;a+=e.second*q;T+=q;}if(T<best)best=T,bx=s*z;}t.p=nudge((double)(c.p+bx));}
     else{int m=g()%4;if(m==0)t.v=c.v;if(m==1)t.v=-c.v;if(m==2)t.v=c.v,t.a=-c.a;if(m==3)t.a=c.a;if(g()%2)t.p=c.p+sg()*lg(-9,0);}}
   if(ok(q)||(k=="limit"&&g()%8==0))return;}}
typedef __float128 Q; const Q U=0x1p-52Q;
struct End{Q p,v,a,vt,at,bad;};
End follow(Q v0,Q a0,const std::vector<std::pair<Q,Q>>&ph){End e{0,v0,a0,0,0,0};for(auto&x:ph){Q t=x.first,j=x.second;if(-t>e.bad)e.bad=-t;if(j!=0){Q z=-e.a/j;if(z>0&&z<t)e.vt=fmaxq(e.vt,fabsq(e.v+e.a*z+j*z*z/2));}
  e.p+=e.v*t+e.a*t*t/2+j*t*t*t/6;e.v+=e.a*t+j*t*t/2;e.a+=j*t;e.vt=fmaxq(e.vt,fabsq(e.v));e.at=fmaxq(e.at,fabsq(e.a));}return e;}
std::vector<std::pair<Q,Q>> phases(const Row&r,Q S,bool neg,bool mid,Q B,Q F){Q s=neg?-1:1,b=mid?0:s*B,f=mid?0:s*F,h=r.h,k=r.k,c=r.c;std::vector<std::pair<Q,Q>> o;if(mid)o.push_back({fabsq(B),B>0?-1:1});
  if(S>=0){Q L=S-(mid?fabsq(B)+fabsq(F):0)-(2*((Q)r.p+r.z)-b+f+h+k+c);if(c>0||(r.h<=0&&r.k<=0&&r.p>=0&&r.z>=0))c+=L;else if(r.h>=r.k)h+=L;else k+=L;}
  o.push_back({r.p-b,s});o.push_back({h,0});if(c!=0){o.push_back({r.p,-s});o.push_back({c,0});o.push_back({r.z,-s});}else o.push_back({(Q)r.p+r.z,-s});o.push_back({k,0});o.push_back({r.z+f,s});if(mid)o.push_back({fabsq(F),F>0?1:-1});return o;}
struct Bad{double v,p,over,neg;};
Q rowsize(Q B,Q F,Q u,Q w,Q D,Q A,Q S){return S>0?fminq(A,fmaxq(fmaxq(fabsq(B),fabsq(F)),fmaxq(2*fabsq(w-u)/S,4*fabsq(2*D-(u+w)*S)/(S*S)))):0;}
Q part(Q x,Q y){return x==0?0:y>0?x/y:(Q)9e99;}
// everything in units where the jerk limit is 1; the shares of the table's row
Bad judge_jerk(const motion_joint&q,const Move*m,const motion_trajectory*o,bool group){Q J=q.limits.j_max,B=q.current.a,F=q.target.a,u=q.current.v*J,w=q.target.v*J,V=q.limits.v_max*J,A=q.limits.a_max,D=((Q)q.target.p-q.current.p)*J*J,S;End x,y;Q M=1,tv,tp;
  if(group){D=(Q)(q.target.p-q.current.p)*J*J;S=(Q)m->T*J;bool alone=m->kinds==2;x=follow(u,B,phases(m->high,S,alone&&m->M==0,m->apart,B,F));y=alone?x:follow(u,B,phases(m->low,S,true,m->apart,B,F));M=alone?1:m->M;Q P=rowsize(B,F,u,w,D,A,S);tv=fminq(0x1p-43Q*P*S,0x1p-43Q*V);tp=fminq(0x1p-42Q*P*S*S+0x1p-50Q*(fabsq(u)+fabsq(w))*S,0x1p-42Q*V*S);}
  else{const double*z=(const double*)(o->words+8);Row r{z[0],z[1],z[2],z[3],z[4]};auto ph=phases(r,-1,o->flip!=0,false,B,F);S=0;for(auto&e:ph)S+=e.first;x=y=follow(u,B,ph);Q got=(Q)r.p*((Q)r.p+r.h)+(Q)r.z*((Q)r.z+r.k);tv=0x1p-43Q*fminq(fabsq(u)+fabsq(w)+B*B+F*F+got,V);
    tp=fmaxq(tv*S,fminq(fminq(0x1p-49Q*(fabsq((Q)q.current.p)+fabsq((Q)q.target.p)),0x1p-10Q*fabsq((Q)q.target.p-q.current.p))*J*J,0x1p-43Q*V*S));}
  Q pe=(1-M)*y.p+M*x.p-D,ve=(1-M)*y.v+M*x.v-w;Q a=fmaxq(M<1?y.at:0,M>0?x.at:0),t=fmaxq(M<1?y.vt:0,M>0?x.vt:0);
  return{(double)part(fabsq(ve),tv),(double)part(fabsq(pe),tp),(double)fmaxq(a/fmaxq(A,fabsq(B))-1,t/fmaxq(V,fmaxq(fabsq(u),fabsq(u+B*fabsq(B)/2)))-1),(double)(S>0?fmaxq(x.bad,y.bad)/S:0)};}
Bad judge_plain(const motion_joint&q,const Ramps&r,bool group);
Bad judge_single(const motion_joint&q,const Ramps&r){Q u=q.current.v,w=r.w,v=q.target.v,A=q.limits.a_max,V=q.limits.v_max,D=(Q)q.target.p-q.current.p,T=r.T,m=fmaxq(fabsq(w),fmaxq(fabsq(u),fabsq(v)));
  Q slip=fabsq(fabsq(w-u)-A*r.t1)+fabsq(fabsq(v-w)-A*r.t3),x=fabsq((u+w)/2*r.t1+w*r.t2+(w+v)/2*r.t3-D)+slip*T,row=0x1p-53Q*fminq(16*m,8*V)*T;
  bool bad=r.t1<0||r.t2<0||r.t3<0||fabsq((Q)r.t1+r.t2+r.t3-T)>0x1p-52Q*T||slip>0x1p-51Q*m;return{0,(double)part(x,row),(double)(fabsq(w)/fmaxq(V,fabsq(u))-1),(double)bad};}
Bad judge_plain(const motion_joint&q,const Ramps&r,bool group){if(!group)return judge_single(q,r);Q u=q.current.v,w=r.w,v=q.target.v,A=q.limits.a_max,V=q.limits.v_max,D=(Q)q.target.p-q.current.p,T=r.T,t1=fabsq(w-u)/A,t3=fabsq(v-w)/A,t2=T-t1-t3;
  Q x=(u+w)/2*t1+w*t2+(w+v)/2*t3-D,row=group?0x1p-53Q*(2*fabsq(w-u)+fabsq(u)+fabsq(v))*T:0x1p-53Q*fminq(16*fmaxq(fabsq(w),fmaxq(fabsq(u),fabsq(v))),8*V)*T;return{0,(double)part(fabsq(x),row),(double)(fabsq(w)/fmaxq(V,fabsq(u))-1),(double)(!group?(r.t1<0||r.t2<0||r.t3<0||fabsq((Q)r.t1+r.t2+r.t3-T)>0x1p-51Q*T||fabsq(r.t1-t1)+fabsq(r.t3-t3)>0x1p-49Q*T):T>0?-t2/T:0)};}
// a way back: where it ends less the start of the main part (speed and acceleration in the limits, position in 2^-52 of the positions and the way), what it is past, and whether it is one
Bad judge_back(const motion_joint&q,const Back&w,bool jerk){Q V=q.limits.v_max,A=q.limits.a_max,s=w.down?-1:1,v=q.current.v,a=jerk?(Q)q.current.a:0;End e;Q most,am;if(w.kind==1){Q J=q.limits.j_max;e=follow(v,a,{{w.d1,s*J},{w.d2,0}});Q x=a*s<0?fabsq(v+a*fabsq(a)/(2*J)):0;most=fmaxq(fmaxq(fabsq(v),V),x);am=fmaxq(fabsq(a),A);}else{e=follow(v,s*A,{{w.d2,0}});e.a=0;most=fmaxq(fabsq(v),V);am=A;}
  Q scale=fabsq((Q)q.current.p)+fabsq(e.p);bool bad=(w.p0!=q.current.p)|(w.v0!=q.current.v)|(w.d1<0)|(w.d2<0)|(fabsq((Q)w.start.v)>V)|(fabsq((Q)w.start.a)>A)|(jerk&&fabsq(w.start.v+(Q)w.start.a*fabsq((Q)w.start.a)/(2*(Q)q.limits.j_max))>V);
  return{(double)fmaxq(fabsq(e.v-w.start.v)/V,fabsq(e.a-w.start.a)/A),(double)(scale>0?fabsq(q.current.p+e.p-w.start.p)/(0x1p-52Q*scale):0),(double)fmaxq(e.vt/most-1,e.at/am-1),(double)bad};}
// the short motion of a joint that ends nearest to its target: its miss in rows for groups, and its time
std::pair<double,double> nearest(const motion_joint&q,bool group){Q u=q.current.v,b=q.current.a,w=q.target.v,f=q.target.a,V=q.limits.v_max,A=q.limits.a_max;
  if(std::isinf(q.limits.j_max)){Q T=fabsq(w-u)/A,D=(Q)q.target.p-q.current.p;return{(double)part(fabsq((u+w)/2*T-D),group?0x1p-53Q*(2*fabsq(w-u)+fabsq(u)+fabsq(w))*T:0x1p-53Q*fminq(16*fmaxq(fabsq(u),fabsq(w)),8*V)*T),(double)T};}
  Q J=q.limits.j_max,D=(Q)(q.target.p-q.current.p)*J*J;u*=J;w*=J;V*=J;std::pair<double,double> z{9e99,0};auto see=[&](const std::vector<std::pair<Q,Q>>&ph){Q S=0;for(auto&x:ph)S+=x.first;End e=follow(u,b,ph);if(e.vt>fmaxq(V,fabsq(u))*(1+0x1p-43Q))return;Q P=rowsize(b,f,u,w,D,A,S),n;if(!group){Q got=0,a=b;for(auto&x:ph)got+=fabsq(x.second)>0?0:e.at*x.first;got+=ph.size()==1?b*b+f*f:2*e.at*e.at;Q tv=0x1p-43Q*fminq(fabsq(u)+fabsq(w)+b*b+f*f+got,V),dd=fabsq((Q)q.target.p-q.current.p);Q tp=fmaxq(tv*S,fminq(fminq(0x1p-49Q*(fabsq((Q)q.current.p)+fabsq((Q)q.target.p)),0x1p-10Q*dd)*J*J,0x1p-43Q*V*S));n=fmaxq(part(fabsq(e.v-w),tv),part(fabsq(e.p-((Q)q.target.p-q.current.p)*J*J),tp));}else n=fmaxq(part(fabsq(e.v-w),fminq(0x1p-43Q*P*S,0x1p-43Q*V)),part(fabsq(e.p-D),fminq(0x1p-42Q*P*S*S+0x1p-50Q*(fabsq(u)+fabsq(w))*S,0x1p-42Q*V*S)));if(n<z.first)z={(double)n,(double)(S/J)};};
  see({{fabsq(f-b),f>b?1:-1}});Q best=1e99Q;std::vector<std::pair<Q,Q>> bp;for(int s=1;s>=-1;s-=2){Q B=s*b,F=s*f,G=s*(w-u)+(B*B+F*F)/2,m=fmaxq(B,F);if(G<0||(m>0&&G<m*m))continue;Q p=fminq(sqrtq(G),A),h=G>A*A?G/A-A:0,T=2*p-B-F+h;if(T<best)best=T,bp={{p-B,s},{h,0},{p-F,-s}};}if(!bp.empty())see(bp);return z;}
motion_joint raise(motion_joint q,bool group){auto&l=q.limits;auto up=[](double x){if(x<999999999.){uint64_t b;memcpy(&b,&x,8);b+=1024;memcpy(&x,&b,8);}return x;};motion_limits m=l;m.v_max=up(l.v_max);m.a_max=up(l.a_max);m.j_max=up(l.j_max);if(!group){q.limits=m;return q;}
  bool j=!std::isinf(l.j_max);double b=q.current.v,c=j?q.current.a:0;if((l.v_max>999999999.&&!std::isinf(l.v_max))||std::fabs(b)>m.v_max||std::fabs(c)>m.a_max||std::fabs(b+(j?c*std::fabs(c)/(2*m.j_max):0))>m.v_max)return q;q.limits=m;return q;}
void put(const std::vector<motion_joint>&q){for(auto&x:q)printf(" | request %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g",x.current.p,x.current.v,x.current.a,x.target.p,x.target.v,x.target.a,x.limits.v_max,x.limits.a_max,x.limits.j_max);puts("");}
#include <signal.h>
#include <ucontext.h>
#include <unistd.h>
static const std::vector<motion_joint>*now_q=0;
static void late_(int,siginfo_t*,void*c){Dl_info d;void*r=(void*)((ucontext_t*)c)->uc_mcontext.gregs[REG_RIP];dladdr(r,&d);fprintf(stderr,"+%lx ",(long)((char*)r-(char*)d.dli_fbase));fprintf(stderr,"in %s %s",d.dli_fname?d.dli_fname:"",d.dli_sname?d.dli_sname:"");if(now_q)for(auto&x:*now_q)fprintf(stderr," | request %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g",x.current.p,x.current.v,x.current.a,x.target.p,x.target.v,x.target.a,x.limits.v_max,x.limits.a_max,x.limits.j_max);fputs("\n",stderr);if(getenv("STOP"))_exit(3);alarm(1);}

// paced LIB KIND JOINTS jerk|none COUNT SEED: a wished duration and whole cycles, against the exact planner
int main(int c,char**v){load(v[1]);void*L=dlopen(v[1],RTLD_NOW);auto pj=(uint32_t(*)(const motion_joint*,size_t,Move*,size_t,double,double,double*))dlsym(L,"fast_paced_group");auto pp=(uint32_t(*)(const motion_joint*,size_t,Ramps*,size_t,double,double,double*))dlsym(L,"fast_paced_plain_group");
 string k=v[2];size_t N=atoi(v[3]);bool jerk=v[4][0]=='j';long count=atol(v[5]);g.seed(atoll(v[6])*77+N);std::vector<motion_joint> q(N);std::array<motion_move,16> mv;std::array<Move,16> nw;std::array<Ramps,16> rp;
 long asked=0,ref[2]={},same=0,longer=0,shorter=0,wrong=0,early=0,grid=0,both=0;int shown=0;
 while(asked<count){for(auto&x:q)one(x,k,jerk);if(k=="ties"&&g()%2)for(auto&x:q)x=q[0];uint32_t tr;int w0=jerk?fg(q.data(),N,nw.data(),N,&tr):fgp(q.data(),N,rp.data(),N,&tr);if(w0)continue;double T0=jerk?nw[0].T:rp[0].T;asked++;
  double least=g()%3?T0*draw(0,3):0,cycle=g()%3?(g()%2?1e-3*(1+g()%8):draw(1e-3,.3)):0,K=0;if(!least&&!cycle)least=T0*1.5;motion_joints_settings tm{};tm.min_duration=least;tm.cycle=cycle;
  int w=jerk?pj(q.data(),N,nw.data(),N,least,cycle,&K):pp(q.data(),N,rp.data(),N,least,cycle,&K);uint64_t cy=0;uint32_t bl=0;int e=motion_plan_joints(q.data(),N,&tm,mv.data(),N,&cy,&bl);
  if(w){ref[0]++;if(e)both++;else if(shown++<3){printf("refused %d least %.17g cycle %.17g",w,least,cycle);put(q);}continue;}double T=jerk?nw[0].T:rp[0].T;Bad z{0,0,-1,0};for(size_t i=0;i<N;i++){Bad b=jerk?judge_jerk(q[i],&nw[i],0,true):judge_plain(q[i],rp[i],true);z.v=std::max(z.v,b.v);z.p=std::max(z.p,b.p);z.over=std::max(z.over,b.over);z.neg=std::max(z.neg,b.neg);}
  if(!(z.v<=1&&z.p<=1&&z.over<=0x1.1p-42&&z.neg<=0x1p-46))wrong++;if(T<least)early++;if(cycle){Q x=(Q)K*cycle;double up=(double)x;if((Q)up<x)up=std::nextafter(up,INFINITY);if(up!=T||x<least)grid++;}
  if(e){ref[1]++;continue;}motion_span s;motion_moves_duration(mv.data(),N,&s);double r=s.last>0?T/s.last-1:0;if(cycle?K==(double)cy:std::fabs(r)<1e-11)same++;else if(r>0){longer++;if(shown++<6){printf("longer T %.17g exact %.17g least %.17g cycle %.17g K %.0f %lu",T,s.last,least,cycle,K,(unsigned long)cy);put(q);}}else shorter++;}
 printf("%-8s %zu %s: %ld asked, refused %ld (exact too %ld), exact refuses alone %ld, same %ld, longer %ld, shorter %ld, wrong %ld, too early %ld, off the grid %ld\n",k.c_str(),N,v[4],asked,ref[0],both,ref[1],same,longer,shorter,wrong,early,grid);}
