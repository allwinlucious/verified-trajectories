// gaps SEED STEPS: the group check against the gaps found in the check of one joint. Errors as shares of the table's row, with the acceleration
// that the request needs (not the one that the answer states), in 128 bits; and the time against the exact least one.
#include <dlfcn.h>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <quadmath.h>
#include <random>
#include "one.hpp"
#include "group.hpp"
typedef __float128 Q;
std::mt19937_64 g; double draw(double a,double b){return a+(b-a)*((g()>>11)*0x1p-53);}
static uint32_t (*rat)(const motion_joint*,size_t,Move*,size_t),(*jud)(const motion_joint*,size_t,const Move*,size_t),(*one)(const motion_input*,motion_trajectory*);
struct End{Q p,v,a,vtop,atop;};
End run(Q v0,Q a0,const Row&r,Q S,bool neg,bool mid,Q B,Q F,Q*bad){
  Q s=neg?-1:1; End e{0,v0,a0,0,0}; auto go=[&](Q j,Q t){ if(t<0&&-t>*bad)*bad=-t;
    if(j!=0){Q z=-e.a/j; if(z>0&&z<t){Q v=e.v+e.a*z+j*z*z/2; e.vtop=fmaxq(e.vtop,fabsq(v));}}
    e.p+=e.v*t+e.a*t*t/2+j*t*t*t/6; e.v+=e.a*t+j*t*t/2; e.a+=j*t; e.vtop=fmaxq(e.vtop,fabsq(e.v)); e.atop=fmaxq(e.atop,fabsq(e.a));};
  Q sb=mid?0:s*B, sf=mid?0:s*F; if(mid)go(B>0?-1:1,fabsq(B));
  Q L=S-(mid?fabsq(B)+fabsq(F):0)-(2*((Q)r.p+r.z)-sb+sf+r.h+r.k+r.c); Q h=r.h,k=r.k,c=r.c; if(c>0||(r.h<=0&&r.k<=0&&r.p>=0&&r.z>=0))c+=L;else if(h>=k)h+=L;else k+=L;
  go(s,(Q)r.p-sb);go(0,h);if(c!=0){go(-s,r.p);go(0,c);go(-s,r.z);}else go(-s,(Q)r.p+r.z);go(0,k);go(s,(Q)r.z+sf);
  if(mid)go(F>0?1:-1,fabsq(F)); return e;}
struct M4{double v,p,over,back;};
M4 judge(const motion_joint&q,const Move&m){
  Q J=q.limits.j_max,S=(Q)m.T*J,bad=0,B=q.current.a,F=q.target.a,u=q.current.v*J,w=q.target.v*J,V=q.limits.v_max*J,A=q.limits.a_max;
  bool alone=m.kinds==2; End x=run(u,B,m.high,S,alone&&m.M==0,m.apart,B,F,&bad),y=alone?x:run(u,B,m.low,S,true,m.apart,B,F,&bad);
  Q M=alone?1:m.M,D=(Q)(q.target.p-q.current.p)*J*J,pe=(1-M)*y.p+M*x.p-D,ve=(1-M)*y.v+M*x.v-w;
  Q P=fminq(A,fmaxq(fmaxq(fabsq(B),fabsq(F)),fmaxq(2*fabsq(w-u)/S,4*fabsq(2*D-(u+w)*S)/(S*S))));
  Q tv=fminq(0x1p-43Q*P*S,0x1p-43Q*V),tp=fminq(0x1p-42Q*P*S*S+0x1p-50Q*(fabsq(u)+fabsq(w))*S,0x1p-42Q*V*S);
  return{(double)(fabsq(ve)/tv),(double)(fabsq(pe)/tp),(double)fmaxq(fmaxq(x.atop,y.atop)/A-1,fmaxq(x.vtop,y.vtop)/V-1-0x1p-43Q),(double)(bad/S)};}
// The least time of the profile that the row has, times j: Newton's rule on the speed in the middle, or on the cruise.
Q least(const motion_joint&q,bool down,const Row&r){
  Q s=down?-1:1,J=q.limits.j_max,b=s*q.current.a,f=s*q.target.a,u=s*q.current.v*J,w=s*q.target.v*J,V=q.limits.v_max*J,A=q.limits.a_max,D=s*(Q)(q.target.p-q.current.p)*J*J;
  Q l=u-b*b/2,e=w-f*f/2,X=2*(D+u*b-w*f-(b*b*b-f*f*f)/3);
  auto half=[&](Q x,Q*p,Q*h){Q y=sqrtq(fmaxq(x,0));if(y<=A){*p=y;*h=0;}else{*p=A;*h=x/A-A;}};
  auto way=[&](Q m,Q*T){Q p,h,z,k;half(m-l,&p,&h);half(m-e,&z,&k);*T=2*(p+z)+h+k-b+f;return (m+l)*(2*p+h)+(m+e)*(2*z+k)-X;};
  Q T; if(r.c>0){Q o=way(V,&T);return T-o/(2*V);}
  Q m=l+(Q)r.p*((Q)r.p+r.h),d=fmaxq(fabsq(m),V)*0x1p-60Q; for(int i=0;i<200;i++){Q o=way(m,&T),o2=way(m+d,&T);if(o2==o)break;Q n=m-o*d/(o2-o),lo=fmaxq(l,e);if(n<lo)n=(m+lo)/2;if(fabsq(n-m)<=fabsq(m)*0x1p-105Q){m=n;break;}m=n;}
  way(m,&T);{Q p,h,z,k;half(m-l,&p,&h);half(m-e,&z,&k);if(m<l||m<e||p<b||z<-f||m>V)return -1;}return T;}
motion_joint joint(const double*x){motion_joint q{};q.mode=MOTION_TIME;q.current={x[0],x[1],x[2]};q.target={x[3],x[4],x[5]};q.limits.v_max=x[6];q.limits.a_max=x[7];q.limits.j_max=x[8];return q;}
void show(const char*t,const motion_joint*q,const Move*m,int n){printf("GROUP v45 %s",t);for(int i=0;i<n;i++)printf(" | request %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g",q[i].current.p,q[i].current.v,q[i].current.a,q[i].target.p,q[i].target.v,q[i].target.a,q[i].limits.v_max,q[i].limits.a_max,q[i].limits.j_max);
  for(int i=0;i<n;i++){auto&a=m[i];printf(" | wrong %.17g %.17g %.17g %u %u %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g",a.T,a.cap,a.M,a.apart,a.kinds,a.low.p,a.low.z,a.low.h,a.low.k,a.low.c,a.high.p,a.high.z,a.high.h,a.high.k,a.high.c);}puts("");}
int main(int c,char**v){void*f=dlopen(c>3?v[3]:"./fast.so",RTLD_NOW);if(!f){puts(dlerror());return 2;}jud=(decltype(jud))dlsym(f,"fast_judge_group");rat=(decltype(rat))dlsym(f,"fast_group");
 // A short time between large accelerations: the target is moved by a multiple of what the table allows for it.
 g.seed(atoll(v[1]));long N=atol(v[2]);bool cases=getenv("CASES");
 for(int kind=0;kind<3;kind++)for(int e=-3;e>=-16;e--){long bits[5]={},n=0,yes0=0,yes=0,plan=0,pbad=0;double worst=0,pw=0;bool shown=false;
  for(long t=0;t<N;t++){double J=std::pow(10,draw(-1,3)),B=draw(.2,1)*std::pow(10,draw(-1,1)),S=std::pow(10,draw(e,e+1))*B,A=B*1.5+S,F=(B+S*draw(-.4,.4));bool neg=g()&1;
   Row r{};Q b=B,ff=F,left=(Q)S+b-ff; // 2(p+z)+h+k+c = S+b-f
   // p = b+x, z = -f+y
   double x=S*draw(0,.2),y=(double)(S*draw(0,.2)+std::max(0.,F-B));r.p=B+x;r.z=-F+y;if(r.p+r.z<0)continue;Q rest=left-2*((Q)r.p+r.z);if(rest<=0)continue;
   double T=S/J;Q SS=(Q)T*J;
   r.k=(double)(rest*draw(.05,.45));r.h=(double)(rest-r.k);
   double x9[9]={0,(neg?-1:1)*B*S*draw(-1,1)/J,neg?-B:B,0,0,neg?-F:F,B*B*4/J+1,A,J};motion_joint q=joint(x9);
   Move m{};m.T=T;m.cap=0;m.kinds=kind==0?2:0;m.M=kind==0?(neg?0:1):kind==1?(neg?0:1):draw(.1,.9);m.low=m.high=r;
   if(kind==2&&0)continue;
   Q bad=0;if(kind==2){ // the other direction: accelerations of the other sign, p >= -b, z >= f
     double x2=S*draw(0,.2),y2=S*draw(0,.2)+std::max(0.,B-F);Row o{};o.p=-B+x2;o.z=F+y2;if(o.p+o.z<0)continue;Q r2=(Q)S-b+ff-2*((Q)o.p+o.z);if(r2<=0)continue;o.k=(double)(r2*draw(.05,.45));o.h=(double)(r2-o.k);if(neg)m.high=o;else m.low=o;}
   Q BB=q.current.a,FF=q.target.a,u=q.current.v*(Q)J;End X=run(u,BB,m.high,SS,kind==0&&m.M==0,0,BB,FF,&bad),Y=kind==0?X:run(u,BB,m.low,SS,true,0,BB,FF,&bad);Q M=kind==0?1:m.M;
   Q pos=((1-M)*Y.p+M*X.p)/((Q)J*J),vel=((1-M)*Y.v+M*X.v)/J;q.target.v=(double)vel;q.target.p=(double)pos;if(bad>0)continue;
   M4 e0=judge(q,m);if(!(e0.v<.8&&e0.p<.5)||e0.over>0)continue;n++;uint32_t w0=jud(&q,1,&m,1)&511;bool ok=w0==0;yes0+=ok;if(w0==256)bits[4]++;else for(int z=0;z<4;z++)bits[z]+=w0>>z&1;
   Move a[1];if(0){plan++;M4 z=judge(q,a[0]);double w=std::max(z.v,z.p);pw=std::max(pw,w);if(w>1)pbad++;}
   for(int k=0;k<12;k++){motion_joint q1=q;double by=std::pow(10,draw(.1,6))*(g()&1?1:-1);Q unit=(q.target.p?fabsq(q.target.p):1)*1e-3Q;q1.target.p=(double)(pos+unit);M4 o=judge(q1,m);q1.target.p=(double)(pos+unit*by/(o.p>0?o.p:1));M4 z=judge(q1,m);if(z.p<1.05||z.v>1)continue;if((jud(&q1,1,&m,1)&511)==0){yes++;worst=std::max(worst,z.p);if(cases&&!shown&&z.p>1.5){shown=true;char l[99];sprintf(l,"END-POSITION [a short time between large accelerations; end p %.3g of the allowed; exact path]",z.p);show(l,&q1,&m,1);}}}}
  if(!cases)printf("%s S 1e%d of b: rows %6ld right accepted %6ld (lasts %ld joins %ld lands %ld keeps %ld request %ld) | target moved, accepted %6ld worst %.3g | planner answers %ld wrong %ld worst %.3g\n",kind==0?"own motion ":kind==1?"one row    ":"mix of two ",e,n,yes0,bits[0],bits[1],bits[2],bits[3],bits[4],yes,worst,plan,pbad,pw);}
}
