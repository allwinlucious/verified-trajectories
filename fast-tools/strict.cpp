// strict LIB SEED CASES: the answers of the fast planner for one joint against the table, in 113 bits: end speed, end position, and the time against
// the root next to the words. Prints the shares of what is allowed; above 1 is wrong.
#include <dlfcn.h>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <random>
#include <quadmath.h>
#include "motion.h"
typedef __float128 Q; struct W{Q p,z,h,k,c;};
std::mt19937_64 g; double draw(double a,double b){return a+(b-a)*((g()>>11)*0x1p-53);}
typedef uint32_t(*F)(const motion_input*,motion_trajectory*); F plan;
// times are lengths times j; speeds times j; the way times j^2
void run(const W&r,Q s,Q u,Q b,Q f,Q&v,Q&x){Q a=b;v=u;x=0;auto go=[&](Q j,Q t){x+=v*t+a*t*t/2+j*t*t*t/6;v+=a*t+j*t*t/2;a+=j*t;};
 go(s,r.p-s*b);go(0,r.h);go(-s,r.p);go(0,r.c);go(-s,r.z);go(0,r.k);go(s,r.z+s*f);}
struct R{Q v,x,t;int kind;};
bool measure(const motion_input&i,const motion_trajectory&t,R&o){double d[13];memcpy(d,t.words,104);W r{d[8],d[9],d[10],d[11],d[12]};Q J=i.limits.j_max,A=i.limits.a_max,V=(Q)i.limits.v_max*J,s=t.flip?-1:1;
 A=fmaxq(A,fabsq((Q)i.current.a));Q u=i.current.v*J,w=i.target.v*J,b=i.current.a,f=i.target.a,D=((Q)i.target.p-i.current.p)*J*J,v,x;V=fmaxq(V,fabsq(u));
 u=(Q)i.current.v*J;w=(Q)i.target.v*J;V=fmaxq((Q)i.limits.v_max*J,fabsq(u));{Q left=fabsq(2*u+b*fabsq(b))/2/J;if(left*J>V){double c=(double)left;while((Q)c<left)c=nextafter(c,INFINITY);V=c*J;}}
 run(r,s,u,b,f,v,x);Q qq,q=fabsq(u)+fabsq(w)+b*b+f*f+r.p*(r.p+r.h)+r.z*(r.z+r.k),T=2*(r.p+r.z)+r.h+r.k+r.c+s*(f-b);if(!(T>0))return false;qq=q;q=fminq(q,V);
 o.v=fabsq(v-w)/(q*0x1p-43Q);bool end=r.p<=s*b||r.z<=-s*f;Q far=fabsq(x-D),room=0;if(end){room=fminq(0x1p-49Q*(fabsq((Q)i.current.p)+fabsq((Q)i.target.p)),fabsq((Q)i.target.p-i.current.p)*0x1p-10Q)*J*J;}
 o.x=fmaxq(far/(V*T*0x1p-43Q),(far-room)/(qq*T*0x1p-43Q));
 if(end){o.kind=5;Q lift=(s*w-f*f/2)-(s*u-b*b/2),pp,zz,hh=0,kk=0;if(r.z<=-s*f){zz=-s*f;Q g=lift+zz*zz;pp=sqrtq(g>0?g:0);if(pp>A)pp=A,hh=g/A-A;}else{pp=s*b;Q g=pp*pp-lift;zz=sqrtq(g>0?g:0);if(r.z<0)zz=-zz;if(zz>A)zz=A,kk=g/A-A;}
  Q U=2*(pp+zz)+hh+kk+s*(f-b);if(r.p<=s*b&&r.z<=-s*f)U=s*(b-f);o.t=U>0?(T-U)/(U*0x1p-52Q):(T>0?1e9Q:0);if(fabsq(o.t)<=1)return true;Q keep=o.t;R two=o;(void)two;o.t=keep;}
 Q first=end?o.t:1e30Q;
 // the root next to the words
 o.kind=r.c>0?3:(r.h>0)+2*(r.k>0);o.kind=r.c>0?4:o.kind;W e=r;
 if(o.kind==4){auto side=[&](Q g,Q&p,Q&h){if(g<=A*A){p=sqrtq(g>0?g:0);h=0;}else{p=A;h=g/A-A;}};side(V-(s*u-b*fabsq(b)/2*0-b*b/2),e.p,e.h);side(V-(s*w-f*f/2),e.z,e.k);Q v1,x1,x2;e.c=0;run(e,s,u,b,f,v1,x1);e.c=1;run(e,s,u,b,f,v1,x2);e.c=(D-x1)/(x2-x1);}
 else{Q*a,*c;if(o.kind==0)a=&e.p,c=&e.z;else if(o.kind==1)a=&e.h,c=&e.z,e.p=A;else if(o.kind==2)a=&e.p,c=&e.k,e.z=A;else a=&e.h,c=&e.k,e.p=e.z=A;
  for(int n=0;n<40;n++){Q v0,x0,v1,x1,v2,x2;run(e,s,u,b,f,v0,x0);Q S=fmaxq(T,fabsq(*a)+fabsq(*c)),dd=S*1e-17Q,A0=*a,C0=*c;*a=A0+dd;run(e,s,u,b,f,v1,x1);*a=A0;*c=C0+dd;run(e,s,u,b,f,v2,x2);*c=C0;
   Q a1=(v1-v0)/dd,a2=(v2-v0)/dd,b1=(x1-x0)/dd,b2=(x2-x0)/dd,det=a1*b2-a2*b1;if(det==0)return false;*a-=((v0-w)*b2-a2*(x0-D))/det;*c-=(a1*(x0-D)-b1*(v0-w))/det;}}
 Q U=2*(e.p+e.z)+e.h+e.k+e.c+s*(f-b);o.t=(T-U)/(U*0x1p-52Q);if(fabsq(first)<fabsq(o.t))o.t=first;return true;}
motion_input in(double p,double v,double a,double P,double Vv,double Aa,double V,double A,double J){motion_input i{};i.current={p,v,a};i.target={P,Vv,Aa};i.limits.v_max=V;i.limits.a_max=A;i.limits.j_max=J;return i;}
double up(double x){uint64_t b;memcpy(&b,&x,8);b+=1024;memcpy(&x,&b,8);return x;}
int main(int c,char**v){void*o=dlopen(v[1],RTLD_NOW);plan=(F)dlsym(o,"fast_plan");g.seed(atoll(v[2]));long N=atol(v[3]);
 motion_input k[]={in(1.066364920453087,-0.592593967230711,-2.1520869756574155,1.036,-0.127,16.29,up(.67),up(18),up(280)),in(1.0506586470905726,-0.5502000069650406,5.326546357591189,1.036,-0.127,16.29,.67,18,280),
  in(2.385567819791635,0.6577265822821329,-5.500492958360851,2.438,0,0,3.1,9.9,23),in(-2.7151404352810005,-1.1546206363861786,8.990186012927254,-2.814,0,0,8.8,21,35),in(0,1,0x1p-26,1,0,0,1,1,1),in(1.4146638679488577,-0.25804950547807826,11.08050431943655,1.4106574590126113,-6.0767506574194934e-18,3.5133293614600702e-05,1.0417107318167509,12.254502298957981,237.89539096363919)};
 for(auto&i:k){motion_trajectory t{};uint32_t e=plan(&i,&t);R r{};if(e){printf("goes the exact way (%u)\n",e);continue;}double d[13];memcpy(d,t.words,104);bool m=measure(i,t,r);printf("speed %.4f way %.4f time %.4f units kind %d %s | flip %u p %.6g z %.6g h %.6g k %.6g c %.6g\n",(double)r.v,(double)r.x,(double)r.t,r.kind,m?"":"not measured",t.flip,d[8],d[9],d[10],d[11],d[12]);}
 for(int m=0;m<6;m++){long n=0,ex=0,bad[3]{},un=0;double w[3]{};motion_input worst[3];for(long q=0;q<N;q++){double V=draw(.5,9),A=draw(2,25),J=draw(5,300);
  if(m>=4)V=draw(.3,1),A=draw(10,20),J=draw(200,300);
  double s=g()&1?1:-1,p,h=0,z,b,f=0;motion_input i{};i.limits.v_max=V;i.limits.a_max=A;i.limits.j_max=J;
  if(m<=2){ // a small last part after a start that brakes: both peaks tiny
   b=-draw(.05,.95)*A;p=draw(0,1)*std::pow(10,draw(-7,-1))*A;z=draw(0,1)*std::pow(10,draw(-7,-1))*A;if(m==1)f=-draw(0,1)*z;if(m==2)f=draw(-.5,.9)*A;}
  else{b=draw(-.95,.95)*A;f=draw(-.95,.95)*A;p=std::max(b,0.)+draw(0,1)*std::pow(10,draw(-6,0))*A*.3;z=std::max(-f,0.)+draw(0,1)*std::pow(10,draw(-6,0))*A*.3;p=std::min(p,A);z=std::min(z,A);}
  if(z<-f)z=-f;Q u=draw(-.8,.8)*V;if(m<=1){u=z*z/J-(Q)p*p/J+(Q)b*b/2/J-(Q)f*f/2/J;}
  if(m==5)u=-V*draw(.6,1);
  W r{p,z,0,0,0};Q vv,x;i.current.v=(double)(s*u);i.current.a=s*b;i.target.a=s*f;run(r,s,(Q)i.current.v*J,s*b,s*f,vv,x);i.target.v=(double)(vv/J);if(m<=1&&m==0)i.target.v=0;
  double base=m==3?draw(-10,10):draw(-3,3);i.current.p=base;i.target.p=base+(double)(x/((Q)J*J))*(1+draw(-1,1)*std::pow(10,draw(-14,-2)));
  if(fabs(i.target.v)>V||fabs(i.current.v)>V)continue;motion_trajectory t{};if(plan(&i,&t)){n++;ex++;continue;}n++;R o{};if(!measure(i,t,o)){un++;continue;}double y[3]={(double)o.v,(double)o.x,fabs((double)o.t)};for(int j=0;j<3;j++){if(!(y[j]<=1))bad[j]++;if(!(y[j]<=w[j]))w[j]=y[j],worst[j]=i;}}
  printf("mode %d: %ld answers, exact way %ld, not measured %ld; wrong: speed %ld (%.3g) way %ld (%.3g) time %ld (%.4g)\n",m,n,ex,un,bad[0],w[0],bad[1],w[1],bad[2],w[2]);
  for(int j=0;j<3;j++)if(bad[j]){auto&i=worst[j];printf("  %s: %.17g %.17g %.17g -> %.17g %.17g %.17g limits %.17g %.17g %.17g\n",j==0?"speed":j==1?"way":"time",i.current.p,i.current.v,i.current.a,i.target.p,i.target.v,i.target.a,i.limits.v_max,i.limits.a_max,i.limits.j_max);}}
}
