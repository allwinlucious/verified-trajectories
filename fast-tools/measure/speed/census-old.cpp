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
uint32_t(*f1)(const motion_input*,motion_trajectory*,uint32_t*),(*f1p)(const motion_input*,Ramps*,uint32_t*),(*fg)(const motion_joint*,size_t,Move*,size_t,uint32_t*),(*fgp)(const motion_joint*,size_t,Ramps*,size_t,uint32_t*);
void load(const char*p){void*f=dlopen(p,RTLD_NOW);if(!f){puts(dlerror());exit(2);}f1=(decltype(f1))dlsym(f,"fast_raised_plan");f1p=(decltype(f1p))dlsym(f,"fast_raised_plain");fg=(decltype(fg))dlsym(f,"fast_raised_group");fgp=(decltype(fgp))dlsym(f,"fast_raised_plain_group");}
std::vector<std::vector<motion_joint>> kept;
void readkept(bool jerk){for(const char*fn:{"../../tests/checks/fast_group_wrong.txt","../../../wrong-answers.txt"}){std::ifstream f(fn);string l;while(std::getline(f,l)){std::vector<motion_joint> v;size_t i=0;while((i=l.find("request ",i))!=string::npos){i+=8;std::istringstream s(l.substr(i));double x[9];string t;int k=0;while(k<9&&s>>t){char*e;x[k]=strtod(t.c_str(),&e);if(*e)break;k++;}if(k<9)break;motion_joint q{};q.mode=MOTION_TIME;q.current={x[0],x[1],x[2]};q.target={x[3],x[4],x[5]};q.limits.v_max=x[6];q.limits.a_max=x[7];q.limits.j_max=x[8];if((x[8]!=INFINITY)==jerk)v.push_back(q);}if(!v.empty())kept.push_back(v);}}}
bool ok(const motion_joint&q){auto&l=q.limits;double j=l.j_max;auto s=[&](double v,double a){return std::fabs(v)<=l.v_max&&std::fabs(a)<=l.a_max&&std::fabs(v+(std::isinf(j)?0:a*std::fabs(a)/(2*j)))<=l.v_max;};return s(q.current.v,q.current.a)&&s(q.target.v,-q.target.a);}
double nudge(double x){int k=g()%5;if(k==0)return x;if(k<3){int n=1+g()%8;double d=sg()*INFINITY;while(n--)x=std::nextafter(x,d);return x;}return x*(1+sg()*lg(-17,-6));}
void one(motion_joint&q,const string&k,bool jerk){for(;;){q=motion_joint{};q.mode=MOTION_TIME;auto&l=q.limits;auto&c=q.current;auto&t=q.target;l.v_max=draw(.5,3);l.a_max=draw(1,10);l.j_max=draw(10,100);c.p=draw(-3,3);t.p=draw(-3,3);
   if(k=="wild"){l.v_max=lg(-6,9);l.a_max=lg(-6,9);l.j_max=lg(-6,9);if(g()%2){l.v_max=std::min(l.v_max,999.);l.a_max=l.v_max*lg(-2,3);l.a_max=std::min(std::max(l.a_max,1e-6),9e8);l.j_max=l.a_max*lg(-2,3);l.j_max=std::min(std::max(l.j_max,1e-6),9e8);}double s=std::min(l.v_max,std::min(l.a_max,l.j_max))*lg(-4,3);c.p=draw(-1,1)*s;t.p=c.p+draw(-1,1)*s;}
   double j=l.j_max;
   if(k=="grid"){auto e=[&](double a,double b){return std::round(draw(a,b)*8)/8;};l.v_max=e(.5,3);l.a_max=e(1,10);l.j_max=j=e(10,100);if(g()%2){l.v_max=1+g()%3;l.a_max=1+g()%3;l.j_max=j=1+g()%3;}c={e(-3,3),e(-1,1)*l.v_max,e(-1,1)*l.a_max};t={e(-3,3),e(-1,1)*l.v_max,g()%2?0:e(-1,1)*l.a_max};}
   else if(k!="rest"&&k!="tinyrest"){c.v=draw(-.8,.8)*l.v_max;c.a=draw(-.8,.8)*l.a_max;if(k!="moving")t.v=draw(-.8,.8)*l.v_max;if(k=="target"||((k=="ties"||k=="wild"||k=="limit"||k=="tiny")&&g()%2))t.a=draw(-.8,.8)*l.a_max;if((k=="ties"||k=="tiny")&&g()%4==0)c.a=0;}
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
  return{(double)part(fabsq(ve),tv),(double)part(fabsq(pe),tp),(double)fmaxq(a/fmaxq(A,fabsq(B))-1,t/fmaxq(V,fabsq(u))-1),(double)(S>0?fmaxq(x.bad,y.bad)/S:0)};}
Bad judge_plain(const motion_joint&q,const Ramps&r,bool group);
Bad judge_single(const motion_joint&q,const Ramps&r){Q u=q.current.v,w=r.w,v=q.target.v,A=q.limits.a_max,V=q.limits.v_max,D=(Q)q.target.p-q.current.p,T=r.T,m=fmaxq(fabsq(w),fmaxq(fabsq(u),fabsq(v)));
  Q slip=fabsq(fabsq(w-u)-A*r.t1)+fabsq(fabsq(v-w)-A*r.t3),x=fabsq((u+w)/2*r.t1+w*r.t2+(w+v)/2*r.t3-D)+slip*T,row=0x1p-53Q*fminq(16*m,8*V)*T;
  bool bad=r.t1<0||r.t2<0||r.t3<0||fabsq((Q)r.t1+r.t2+r.t3-T)>0x1p-52Q*T||slip>0x1p-51Q*m;return{0,(double)part(x,row),(double)(fabsq(w)/fmaxq(V,fabsq(u))-1),(double)bad};}
Bad judge_plain(const motion_joint&q,const Ramps&r,bool group){if(!group)return judge_single(q,r);Q u=q.current.v,w=r.w,v=q.target.v,A=q.limits.a_max,V=q.limits.v_max,D=(Q)q.target.p-q.current.p,T=r.T,t1=fabsq(w-u)/A,t3=fabsq(v-w)/A,t2=T-t1-t3;
  Q x=(u+w)/2*t1+w*t2+(w+v)/2*t3-D,row=group?0x1p-53Q*(2*fabsq(w-u)+fabsq(u)+fabsq(v))*T:0x1p-53Q*fminq(16*fmaxq(fabsq(w),fmaxq(fabsq(u),fabsq(v))),8*V)*T;return{0,(double)part(fabsq(x),row),(double)(fabsq(w)/fmaxq(V,fabsq(u))-1),(double)(!group?(r.t1<0||r.t2<0||r.t3<0||fabsq((Q)r.t1+r.t2+r.t3-T)>0x1p-51Q*T||fabsq(r.t1-t1)+fabsq(r.t3-t3)>0x1p-49Q*T):T>0?-t2/T:0)};}
// the short motion of a joint that ends nearest to its target: its miss in rows for groups, and its time
std::pair<double,double> nearest(const motion_joint&q,bool group){Q u=q.current.v,b=q.current.a,w=q.target.v,f=q.target.a,V=q.limits.v_max,A=q.limits.a_max;
  if(std::isinf(q.limits.j_max)){Q T=fabsq(w-u)/A,D=(Q)q.target.p-q.current.p;return{(double)part(fabsq((u+w)/2*T-D),group?0x1p-53Q*(2*fabsq(w-u)+fabsq(u)+fabsq(w))*T:0x1p-53Q*fminq(16*fmaxq(fabsq(u),fabsq(w)),8*V)*T),(double)T};}
  Q J=q.limits.j_max,D=(Q)(q.target.p-q.current.p)*J*J;u*=J;w*=J;V*=J;std::pair<double,double> z{9e99,0};auto see=[&](const std::vector<std::pair<Q,Q>>&ph){Q S=0;for(auto&x:ph)S+=x.first;End e=follow(u,b,ph);if(e.vt>fmaxq(V,fabsq(u))*(1+0x1p-43Q))return;Q P=rowsize(b,f,u,w,D,A,S),n;if(!group){Q got=0,a=b;for(auto&x:ph)got+=fabsq(x.second)>0?0:e.at*x.first;got+=ph.size()==1?b*b+f*f:2*e.at*e.at;Q tv=0x1p-43Q*fminq(fabsq(u)+fabsq(w)+b*b+f*f+got,V),dd=fabsq((Q)q.target.p-q.current.p);Q tp=fmaxq(tv*S,fminq(fminq(0x1p-49Q*(fabsq((Q)q.current.p)+fabsq((Q)q.target.p)),0x1p-10Q*dd)*J*J,0x1p-43Q*V*S));n=fmaxq(part(fabsq(e.v-w),tv),part(fabsq(e.p-((Q)q.target.p-q.current.p)*J*J),tp));}else n=fmaxq(part(fabsq(e.v-w),fminq(0x1p-43Q*P*S,0x1p-43Q*V)),part(fabsq(e.p-D),fminq(0x1p-42Q*P*S*S+0x1p-50Q*(fabsq(u)+fabsq(w))*S,0x1p-42Q*V*S)));if(n<z.first)z={(double)n,(double)(S/J)};};
  see({{fabsq(f-b),f>b?1:-1}});Q best=1e99Q;std::vector<std::pair<Q,Q>> bp;for(int s=1;s>=-1;s-=2){Q B=s*b,F=s*f,G=s*(w-u)+(B*B+F*F)/2,m=fmaxq(B,F);if(G<0||(m>0&&G<m*m))continue;Q p=fminq(sqrtq(G),A),h=G>A*A?G/A-A:0,T=2*p-B-F+h;if(T<best)best=T,bp={{p-B,s},{h,0},{p-F,-s}};}if(!bp.empty())see(bp);return z;}
motion_joint raise(motion_joint q,bool group){auto&l=q.limits;auto up=[](double x){if(x<999999999.){uint64_t b;memcpy(&b,&x,8);b+=1024;memcpy(&x,&b,8);}return x;};motion_limits m=l;m.v_max=up(l.v_max);m.a_max=up(l.a_max);m.j_max=up(l.j_max);if(!group){q.limits=m;return q;}
  bool j=!std::isinf(l.j_max);double b=q.current.v,c=j?q.current.a:0;if((l.v_max>999999999.&&!std::isinf(l.v_max))||std::fabs(b)>m.v_max||std::fabs(c)>m.a_max||std::fabs(b+(j?c*std::fabs(c)/(2*m.j_max):0))>m.v_max)return q;q.limits=m;return q;}
void put(const std::vector<motion_joint>&q){for(auto&x:q)printf(" | request %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g",x.current.p,x.current.v,x.current.a,x.target.p,x.target.v,x.target.a,x.limits.v_max,x.limits.a_max,x.limits.j_max);puts("");}
int main(int n_,char**v){load(v[1]);string k=v[2];size_t N=atoi(v[3]);bool jerk=v[4]==string("jerk");long count=atol(v[5]);g.seed(atoll(v[6])*1000+N*10+jerk+std::hash<string>()(k)%997*100000);string opt=n_>7?v[7]:"";bool show=opt=="show",ver=opt=="verify"||opt=="bad",bads=opt=="bad";long wrong=0,over=0,neg=0,passed=0,longer=0,shorter=0,seen=0;double wv=0,wp=0,wl=0,ws=0,wo=-1;int shown=0;double least_=9;
  std::vector<motion_joint> q(N);std::array<motion_move,16> mv;std::array<Move,16> nw;std::array<Ramps,16> rp;motion_trajectory o;std::map<int,long> why;long asked=0,both=0;if(k=="kept")readkept(jerk);size_t at=0;
  auto today=[&]{if(N==1){motion_input in{q[0].control,q[0].current,q[0].target,q[0].limits};return motion_plan(&in,&o);}return motion_plan_joints(q.data(),N,nullptr,mv.data(),N,nullptr,nullptr);};
  while(asked<count){
    if(k=="kept"){if(at>=kept.size())break;q=kept[at++];N=q.size();}else{for(auto&x:q)one(x,k=="sampled"?"through":k,jerk);if(k=="ties"&&g()%2)for(auto&x:q)x=q[0];}
    if(k=="sampled"){if(today())continue;double T;if(N==1)motion_duration(&o,&T);else{motion_span s;motion_moves_duration(mv.data(),N,&s);T=s.last;}int w=g()%8;double t=w?draw(0,1)*T:T*(1-lg(-9,-1));bool bad=false;for(size_t i=0;i<N;i++){motion_state e;bad|=N==1?motion_sample(&o,t,&e)!=0:motion_move_sample(&mv[i],t,&e)!=0;q[i].current=e;if(!jerk)q[i].current.a=0;}if(bad)continue;}
    int w;uint32_t tr=0;if(N==1){motion_input in{q[0].control,q[0].current,q[0].target,q[0].limits};w=jerk?f1(&in,&o,&tr):f1p(&in,&rp[0],&tr);}else w=jerk?fg(q.data(),N,nw.data(),N,&tr):fgp(q.data(),N,rp.data(),N,&tr);
    if(w){if(today()){both++;if(k!="wild"&&k!="limit")asked++;continue;}why[w]++;if(show){double TT;if(N==1)motion_duration(&o,&TT);else{motion_span sp;motion_moves_duration(mv.data(),N,&sp);TT=sp.last;}printf("%s T 0 exact %.17g ",name(w),TT);for(auto&x:q)printf(" | request %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g",x.current.p,x.current.v,x.current.a,x.target.p,x.target.v,x.target.a,x.limits.v_max,x.limits.a_max,x.limits.j_max);puts("");}}
    else if(ver){seen++;Bad z{0,0,-1,0};double T=0;for(size_t i=0;i<N;i++){motion_joint qi=tr==2?raise(q[i],N>1):q[i];if(N==1&&jerk&&((double*)(o.words))[6]!=q[0].limits.j_max)qi=raise(q[0],false);Bad b=jerk?judge_jerk(qi,N>1?&nw[i]:0,&o,N>1):judge_plain(qi,rp[i],N>1);if(N==1&&!jerk&&tr&&!(b.p<=1&&b.over<=0x1p-42&&b.neg<=0x1p-46))b=judge_plain(raise(q[i],false),rp[i],false);z.v=std::max(z.v,b.v);z.p=std::max(z.p,b.p);z.over=std::max(z.over,b.over);z.neg=std::max(z.neg,b.neg);}
      if(!jerk)T=rp[0].T;else if(N>1)T=nw[0].T;else motion_duration(&o,&T);const char*why_=0;if(!(z.v<=1&&z.p<=1))wrong++,why_="LANDS";if(!(z.over<=0x1.1p-42))over++,why_="OVER";if(!(z.neg<=0x1p-46))neg++,why_="NEGATIVE";wv=std::max(wv,z.v);wp=std::max(wp,z.p);wo=std::max(wo,z.over);
      bool clear=true,twin=true;for(auto&x:q)twin&=!memcmp(&x,&q[0],sizeof x);double sT=0;for(auto&x:q){auto s=nearest(x,N>1);clear&=s.first<=.5;sT=std::max(sT,s.second);}if(N==1&&T>sT*(1+1e-9)+1e-30)least_=std::min(least_,nearest(q[0],false).first);if(clear&&twin&&T>sT*(1+1e-9)+1e-30)passed++,why_="PASSED-SHORT";
      if(!today()){double E;if(N==1)motion_duration(&o,&E);else{motion_span s;motion_moves_duration(mv.data(),N,&s);E=s.last;}double r=E>0?T/E-1:T>0?9e9:0;if(r>1e-9){longer++;if(r>wl)wl=r;if(!why_)why_="LONGER";}if(r<-1e-9){shorter++;ws=std::min(ws,r);}if(bads&&why_&&shown++<400){printf("%s v %.3g p %.3g over %.2g neg %.2g T %.17g exact %.17g",why_,z.v,z.p,z.over,z.neg,T,E);put(q);}}}
    asked++;}
  long all=0;for(auto&x:why)all+=x.second;printf("%-8s %-4s %zu  %7ld asked %6ld refused %.4f %%  ",k.c_str(),v[4],(size_t)atoi(v[3]),asked,all,100.*all/std::max(asked,1l));std::vector<std::pair<long,int>> s;for(auto&x:why)s.push_back({-x.second,x.first});std::sort(s.begin(),s.end());for(auto&x:s)printf(" %s %ld",name(x.second),-x.first);if(both)printf("  (both refuse %ld)",both);if(ver)printf("  || nearest passed %.3g answers %ld: lands not %ld (worst v %.3g p %.3g) over %ld (%.2g) negative %ld passed-short %ld | longer %ld (worst +%.3g) shorter %ld (worst %.3g)",least_,seen,wrong,wv,wp,over,wo,neg,passed,longer,wl,shorter,ws);puts("");}
