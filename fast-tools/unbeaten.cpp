// sv fast.so seed N : answers of fast_plan asked by fast_unbeaten, by kind
#include <dlfcn.h>
#include <time.h>
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <cmath>
#include <random>
#include <map>
#include <vector>
#include <algorithm>
struct St{double p,v,a;}; struct Li{double v,a,j,vmin,amin;}; struct Rq{uint32_t c;St s,t;Li l;}; struct Mo{uint32_t row,flip;double w[13];uint32_t lead,down;double way[6];};
std::mt19937_64 g; double U(double a,double b){return a+(b-a)*((g()>>11)*0x1p-53);} double P(double a,double b){return std::pow(10,U(a,b));} int S(){return g()&1?1:-1;}
double q8(double x){return std::round(x*8)/8;}
typedef uint32_t(*Pl)(const Rq*,Mo*); typedef uint32_t(*Un)(const Rq*,double);
double T(const Mo&m){long double b=m.w[2],f=m.w[5];if(m.flip)b=-b,f=-f;const double*r=m.w+8;return (double)(((long double)2*r[0]+2*(long double)r[1]+r[2]+r[3]+r[4]-b+f)/m.w[6]);}
bool ok(const Rq&i,double k=.99999999){auto f=[&](const St&s,double z){return std::fabs(s.v+z*s.a*std::fabs(s.a)/(2*i.l.j))<=k*i.l.v&&std::fabs(s.v)<=i.l.v&&std::fabs(s.a)<=i.l.a;};return f(i.s,1)&&f(i.t,-1);}
// follow a row in long double from the start state: x,v
void go(long double&x,long double&v,long double&a,long double t,long double j){x+=v*t+a*t*t/2+j*t*t*t/6;v+=a*t+j*t*t/2;a+=j*t;}
const char*nm[]={"through","to rest","rest to rest","accel target","eighths","tiny way","wide limits","one ramp tie","one peak tie","crest/two-peak tie","at limits","restart"};
Rq one(int k,Pl pl){Rq i{};for(;;){i.l={U(.5,3),U(1,10),U(10,100),0,0};if(k==6)i.l={P(-4,4),P(-4,4),P(-4,5),0,0};double V=i.l.v,A=i.l.a,J=i.l.j;i.s.p=U(-3,3);i.t.p=U(-3,3);
 if(k!=2)i.s.v=U(-.8,.8)*V,i.s.a=U(-.8,.8)*A;if(k!=1&&k!=2)i.t.v=U(-.8,.8)*V;if(k==3||k==6||k>=7)i.t.a=U(-.8,.8)*A;
 if(k==4)for(double*x:{&i.l.v,&i.l.a,&i.l.j,&i.s.p,&i.s.v,&i.s.a,&i.t.p,&i.t.v})*x=q8(*x);
 if(k==5)i.t.p=i.s.p+S()*P(-12,-1);
 if(k>=7&&k<=9){double c=P(-2,1.3);i.l.v=c;V=c;i.l.a=P(-1,1.3);A=i.l.a;i.l.j=P(0,2);J=i.l.j;i.s.v=U(-1,1)*V;i.s.a=g()%4?U(-1,1)*A:0;i.t.a=g()%4?U(-1,1)*A:0;i.s.p=g()&1?0:U(-3,3);
  int s=S();double b=s*i.s.a,f=s*i.t.a;long double x=0,v=i.s.v,a=i.s.a;double m=std::max(b,f);double p=m,z=-f,h=0;
  if(k==7&&b<f){s=-s;b=-b;f=-f;p=b;z=-f;} if(k==8){p=std::min(A,m+P(-6,0)*A);if(p==A&&g()&1)h=P(-3,1);}
  if(k==9){p=std::min(A,std::max(0.,b)+P(-4,0)*A);z=-f+P(-4,0)*(f+A);if(z>A)z=A;if(p+z<0)continue;}
  go(x,v,a,(p-b)/J,s*J);go(x,v,a,h/J,0);go(x,v,a,((long double)p+z)/J,-s*J);go(x,v,a,((long double)z+f)/J,s*J);
  long double t=(2*(long double)p+2*z+h-b+f)/J;double q=std::min(V,std::fabs(i.s.v)+std::fabs((double)v)+(b*b+f*f)/J)*0x1p-43;
  double e=P(-3,2);if(g()%3==0)e=U(0,1.5);i.t.v=(double)(v+S()*e*U(0,1)*q);i.t.p=(double)(i.s.p+x+S()*e*q*t);if(i.s.p==0||1){}
 }
 if(k==10){switch(g()%4){case 0:i.s.v=S()*V;i.s.a=0;break;case 1:i.t.v=S()*V;break;case 2:i.s.a=S()*A;break;default:i.s.v=V;i.s.a=0;i.t.v=V;}if(!ok(i,1))continue;return i;}
 if(!ok(i))continue;
 if(k==11){Mo m;if(pl(&i,&m))continue;const double*r=m.w+8;int s=m.flip?-1:1;double b=s*i.s.a,f=s*i.t.a;double tt=U(0,1)*T(m);long double x=0,v=i.s.v,a=i.s.a;double L[7][2]={{r[0]-b,(double)s},{r[2],0},{r[4]>0?r[0]:r[0]+r[1],(double)-s},{r[4],0},{r[4]>0?r[1]:0,(double)-s},{r[3],0},{r[1]+f,(double)s}};
   for(auto&q:L){double d=std::min(q[0]/i.l.j,tt);go(x,v,a,d,q[1]*i.l.j);tt-=d;}i.s.p+=x;i.s.v=v;i.s.a=a;if(!ok(i,1))continue;}
 return i;}}
int main(int c,char**v){void*h=dlopen(v[1],RTLD_NOW);if(!h){puts(dlerror());return 1;}auto pl=(Pl)dlsym(h,"fast_plan");auto un=(Un)dlsym(h,"fast_unbeaten");g.seed(atoll(v[2]));long N=atol(v[3]);int only=c>4?atoi(v[4]):-1;int show=c>5?atoi(v[5]):0;
 for(int k=0;k<12;k++){if(only>=0&&k!=only)continue;std::map<int,long>w,e;std::vector<Rq>in;for(long n=0;n<N;n++){Rq i=one(k,pl);Mo m;uint32_t r=pl(&i,&m);if(in.size()<2000)in.push_back(i);if(r){e[r]++;continue;}if(!un)continue;double t=T(m);uint32_t u=un(&i,t);w[u]++;
   if(u&&show-->0)printf("  u=%u T=%.17g  %.17g %.17g %.17g -> %.17g %.17g %.17g ; %.17g %.17g %.17g  row %d %.6g %.6g %.6g %.6g %.6g  lower ok at: %d %d\n",u,t,i.s.p,i.s.v,i.s.a,i.t.p,i.t.v,i.t.a,i.l.v,i.l.a,i.l.j,m.flip,m.w[8],m.w[9],m.w[10],m.w[11],m.w[12],un(&i,t*(1-1e-9)),un(&i,t*(1-1e-6)));}
  double best=1e99,bu=1e99;for(int r=0;r<15;r++){timespec a,b;Mo m;clock_gettime(CLOCK_MONOTONIC,&a);for(auto&i:in){pl(&i,&m);asm volatile(""::"r"(&m):"memory");}clock_gettime(CLOCK_MONOTONIC,&b);best=std::min(best,((b.tv_sec-a.tv_sec)*1e9+b.tv_nsec-a.tv_nsec)/in.size());if(un){clock_gettime(CLOCK_MONOTONIC,&a);for(auto&i:in){volatile uint32_t z=un(&i,.5);}clock_gettime(CLOCK_MONOTONIC,&b);bu=std::min(bu,((b.tv_sec-a.tv_sec)*1e9+b.tv_nsec-a.tv_nsec)/in.size());}}
  printf("%-20s",nm[k]);printf(" refused:");for(auto&x:e)printf(" %d:%ld",x.first,x.second);printf(" | unbeaten:");for(auto&x:w)printf(" %d:%ld",x.first,x.second);printf(" | plan %.0f ns, test %.0f ns\n",best,bu);}
}
