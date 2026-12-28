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
int main(int c,char**v){void*f=dlopen(c>3?v[3]:"./fast.so",RTLD_NOW);if(!f){puts(dlerror());return 2;}rat=(decltype(rat))dlsym(f,"fast_group");jud=(decltype(jud))dlsym(f,"fast_judge_group");one=(decltype(one))dlsym(f,"fast_plan");
 g.seed(atoll(v[1]));long N=atol(v[2]);
 const double G[4][9]={{1.066364920453087,-0.592593967230711,-2.1520869756574155,1.036,-0.127,16.29,.67,18,280},{1.0506586470905726,-0.5502000069650406,5.326546357591189,1.036,-0.127,16.29,.67,18,280},
  {2.385567819791635,0.6577265822821329,-5.500492958360851,2.438,0,0,3.1,9.9,23},{-2.7151404352810005,-1.1546206363861786,8.990186012927254,-2.814,0,0,8.8,21,35}};
 const char*how[]={"the input itself","limits raised by 1024 units","a sampled start","near the input","a random start with these limits"};
 for(int k=0;k<4;k++)for(int h=0;h<5;h++){long plans=0,exact=0,mine=0,apart=0,tries=0,yes=0,holes=0,late=0,neg=0,timed=0,tries1=0,yes1=0;double a1v=0,a1p=0;int shownn=0;double et=9,w1=-9;double wv=0,wp=0,av=0,ap=0,wt=-9,oneacc=0,onebad=0;bool shown=false,shownt=false;
  for(long t=0;t<(h<2?4:N);t++){motion_joint q[2];double x[9];memcpy(x,G[k],sizeof x);
   if(h==1)for(int i=6;i<9;i++)x[i]+=1024*(std::nextafter(x[i],1e300)-x[i]);
   if(h==3){double w=std::pow(10,draw(-12,-1));for(int i=0;i<6;i++)if(i!=0&&i!=3)x[i]*=1+draw(-w,w);x[0]+=draw(-w,w)*(x[3]-x[0]);}
   if(h==4){x[1]=draw(-.8,.8)*x[6];x[2]=draw(-.8,.8)*x[7];x[0]=x[3]+std::pow(10,draw(-6,0))*(g()&1?1:-1);}
   q[0]=joint(x);
   if(h==2){Move a[1];if(rat(q,1,a,1))continue;Q J=x[8],at=draw(0,1)*a[0].T*J,bad=0;const Row&r=a[0].high;(void)bad;motion_input in{};in.current=q[0].current;in.target=q[0].target;in.limits=q[0].limits;
     // The state of its own motion at that time.
     bool d=a[0].kinds==2&&a[0].M==0;const Row&w=d?a[0].low:r;Q s=d?-1:1,b=s*x[2],ph[7][2]={{1,(Q)w.p-b},{0,w.h},{-1,w.p},{0,w.c},{-1,w.z},{0,w.k},{1,(Q)w.z+s*x[5]}},X=0,U=x[1]*J,B=x[2];
     for(auto&y:ph){Q z=fminq(fmaxq(y[1],0),at),j=s*y[0];X+=U*z+B*z*z/2+j*z*z*z/6;U+=B*z+j*z*z/2;B+=j*z;at-=z;}
     q[0].current={(double)(x[0]+X/(J*J)),(double)(U/J),(double)B};}
   // Alone, with a twin that needs longer, or with a joint that rests.
   int n=t%4==0?1:2;if(n==2){double y[9];memcpy(y,x,sizeof y);if(t%4==1){double w=draw(1.0001,3);y[6]/=w;y[7]/=w;y[8]/=w*w;y[0]=0;y[3]=draw(.05,2);y[1]=y[2]=y[4]=y[5]=0;}else if(t%4==2){y[1]=y[2]=y[4]=y[5]=0;y[0]=0;y[3]=draw(.001,.3);}else{y[0]=y[3]=1;y[1]=y[2]=y[4]=y[5]=0;}q[1]=joint(y);}
   Move m[2]{};if(rat(q,n,m,n)){exact++;continue;}plans++;
   for(int i=0;i<n;i++){if(q[i].current.p==q[i].target.p&&q[i].current.v==0&&q[i].current.a==0&&q[i].target.v==0)continue;M4 e=judge(q[i],m[i]);wv=std::max(wv,e.v);wp=std::max(wp,e.p);if(e.back>0||e.over>1e-18)neg++;if(m[i].kinds==2)mine++;if(m[i].apart)apart++;}
   // The answer of the planner for one joint, as the answer in a group.
   {motion_input in{};in.current=q[0].current;in.target=q[0].target;in.limits=q[0].limits;motion_trajectory y{};if(one(&in,&y)==0){double w[13];memcpy(w,y.words,sizeof w);Q s=y.flip?-1:1,S=2*((Q)w[8]+w[9])+w[10]+w[11]+w[12]-s*q[0].current.a+s*q[0].target.a;
     Move o{};o.T=(double)(S/w[6]);o.M=y.flip?0:1;o.kinds=2;o.low=o.high={w[8],w[9],w[10],w[11],w[12]};M4 e=judge(q[0],o);double z=std::max(e.v,e.p);bool y1=jud(q,1,&o,1)==0;if(z>1)onebad++;if(n==1||t%4==3){Q L=least(q[0],y.flip,o.low)/q[0].limits.j_max;if(L>0){double unit=std::nextafter(m[0].T,1e9)-m[0].T,d=(double)((m[0].T-L)/unit),d1=(double)((o.T-L)/unit);if(std::fabs(d)<1e6){timed++;wt=std::max(wt,d);et=std::min(et,d);w1=std::max(w1,d1);if(d>=1){late++;if(!shownt){shownt=true;char b[99];sprintf(b,"NOT-THE-LEAST-TIME [%.3f units late]",d);show(b,q,m,n);}}}}}
     // The same attack on it: this is the check of a joint's own motion.
     if(y1&&!getenv("CASES"))for(int r=0;r<80;r++){Move x1=o;if(r%4==0){double m=(x1.low.h+x1.low.k)/2;if(std::fabs(x1.low.h-x1.low.k)<1e-9*x1.low.h||r%8==0)x1.low.h=x1.low.k=m;}int cnt=1+g()%3;while(cnt--){double*w[]={&x1.low.p,&x1.low.z,&x1.low.h,&x1.low.k,&x1.low.c};*w[g()%5]*=1+std::pow(10,draw(-17,-10))*(g()&1?1:-1);}x1.high=x1.low;tries1++;if(jud(q,1,&x1,1))continue;yes1++;M4 e1=judge(q[0],x1);double z1=std::max(e1.v,e1.p);a1v=std::max(a1v,e1.v);a1p=std::max(a1p,e1.p);if(e1.back>0||e1.over>1e-18){neg++;if(shownn++<3){printf("PHASE back %.3g of the time, over the limits by %.3g, v %.3g p %.3g ",e1.back,e1.over,e1.v,e1.p);show("OWN",q,&x1,1);}}if(z1>1){holes++;if(!shown){shown=true;show(e1.v>1?"END-SPEED":"END-POSITION",q,&x1,1);}}if(z1>z){z=z1;o=x1;}}
     if(y1){oneacc=std::max(oneacc,z);if(z>1){holes++;if(!shown){shown=true;show("ONE-ANSWER",q,&o,1);}}}}}
   if(getenv("CASES")&&k<2&&h==0&&n==1){for(int want=0,tr=0;want<2&&tr<4000000;tr++){Move y=m[0];int cnt=1+g()%3;while(cnt--){Row&r=(g()&1)?y.low:y.high;double*w[]={&r.p,&r.z,&r.h,&r.k,&r.c};*w[g()%5]*=1+std::pow(10,draw(-15,-9))*(g()&1?1:-1);}
     M4 e=judge(q[0],y);if(e.back>0||e.over>1e-18)continue;bool hit=k==0?e.v>1.05&&e.v<1.3:e.p>1.05&&e.p<2&&e.v<1;if(!hit)continue;uint32_t w=jud(q,1,&y,1);printf("judged %u: ",w);char l[99];sprintf(l,"%s [made from gap %d of check-gaps.md; end v %.3f p %.3f of the allowed]",k?"END-POSITION":"END-SPEED",k+1,e.v,e.p);show(l,q,&y,1);want++;}}
   // Answers next to it, as far from the target as the check lets them.
   Move b=m[0];M4 e0=judge(q[0],b);double best=std::max(e0.v,e0.p);int steps=h<2?4000:40;
   for(int s=0;s<steps;s++){Move y=b;int cnt=1+g()%3;while(cnt--){Row&r=(g()&1)?y.low:y.high;double*w[]={&r.p,&r.z,&r.h,&r.k,&r.c,&y.M};double*o=w[g()%6];double d=std::pow(10,draw(-17,-10))*(g()&1?1:-1);if(o==&y.M&&y.kinds==2)continue;*o*=1+d;}
     if(y.kinds==2){if(y.M==0)y.high=y.low;else y.low=y.high;}
     Move all[2]={y,m[1]};tries++;if(jud(q,n,all,n))continue;yes++;M4 e=judge(q[0],y);double z=std::max(e.v,e.p);av=std::max(av,e.v);ap=std::max(ap,e.p);if(e.back>0||e.over>1e-18)neg++;if(z>1){holes++;if(!shown){shown=true;show(e.v>1?"END-SPEED":"END-POSITION",q,all,n);}}if(z>best){best=z;b=y;}}
  }
  printf("gap %d, %-34s plans %6ld exact path %4ld own %6ld apart %5ld | planned v %.3f p %.3f | attacked %8ld accepted %8ld v %.3f p %.3f | own attacked %ld accepted %ld v %.3f p %.3f | one's answers off %g accepted up to %.3f | timed %ld: from %.3f to %.3f units after the least (one's %.3f), 1 or more: %ld | HOLES %ld phases %ld\n",k<2?k+1:3,how[h],plans,exact,mine,apart,wv,wp,tries,yes,av,ap,tries1,yes1,a1v,a1p,onebad,oneacc,timed,et,wt,w1,late,holes,neg);}
}
