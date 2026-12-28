// crest SEED CASES: one joint with a jerk limit, drawn so that the target lies next to a turn of the way while the joint waits; fast against today
#include <dlfcn.h>
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <cstring>
#include <random>
#include <algorithm>
#include "motion.h"
std::mt19937_64 g;double draw(double a,double b){return a+(b-a)*((g()>>11)*0x1p-53);}
int main(int c,char**v){void*o=dlopen("./today.so",RTLD_NOW),*f=dlopen(getenv("LIB")?getenv("LIB"):"./fast.so",RTLD_NOW);auto po=(decltype(&motion_plan))dlsym(o,"motion_plan");auto du=(decltype(&motion_duration))dlsym(o,"motion_duration");auto fp=(uint32_t(*)(const motion_input*,motion_trajectory*))dlsym(f,"fast_plan");
 long kept=0;auto other=getenv("OTHER")?(uint32_t(*)(const motion_input*,motion_trajectory*))dlsym(dlopen(getenv("OTHER"),RTLD_NOW),"fast_plan"):nullptr;
 g.seed(atoi(v[1]));long N=atol(v[2]),n=0,held=0,freec=0,bad=0,exact=0,why[16]={},shorter=0;double worst=0;while(n<N){double A=draw(.5,4),r=std::pow(10,draw(-3,1))*A*A/16,l,q,e;bool h=g()&1;
  if(h){if(16*r>A*A)continue;q=(A/2+std::sqrt(A*A/4-4*r))/2;e=draw(std::max(0.,A*A-q*q),2*A*A);}else{q=draw(.05,1)*A;double lo=0,hi=1;/* p q/2 = r+q^2, p=sqrt(e+q^2) */double p=2*(r+q*q)/q;e=p*p-q*q;if(e<0||p>A)continue;(void)lo;(void)hi;}
  l=r-e;auto F=[&](double y){double s=e+y*y,p=std::sqrt(s),k=0;if(p>A){p=A;k=s/A-A;}double m=r+y*y;return(m+l)*(2*p+k)+(m+r)*2*y;};
  if(q>=A)continue;double ff=draw(q,A),x=F(-q)-std::pow(10,draw(-8,1))*(g()%8?1:-1),b=g()%3?draw(-A,A):0;if(b>std::sqrt(e+ff*ff))continue;double J=draw(1,60),w=r+ff*ff/2,u=l+b*b/2,d2=x-2*(u*b-w*ff)-2./3*(ff*ff*ff-b*b*b);
  motion_input i{};i.current.v=u/J;i.current.a=b;i.target.v=w/J;i.target.a=ff;i.target.p=d2/(2*J*J);i.limits.a_max=A;i.limits.j_max=J;i.limits.v_max=1.5*std::max({std::fabs(l)+ff*ff,std::fabs(u)+b*b,std::fabs(w)+ff*ff})/J;if(g()&1){i.current.v*=-1;i.current.a*=-1;i.target.v*=-1;i.target.a*=-1;i.target.p*=-1;}if(g()&1){std::swap(i.current,i.target);i.current.a*=-1;i.target.a*=-1;std::swap(i.current.p,i.target.p);}
  motion_trajectory t{},z{};if(po(&i,&t))continue;if(other){motion_trajectory a{},b{};if(fp(&i,&a)||other(&i,&b))continue;double T,S;du(&a,&T);du(&b,&S);n++;if(S>T*(1+1e-9)&&kept++<12){auto D=[&](motion_trajectory&m,double T){double d[13];memcpy(d,m.words,104);printf("%.17g %u %.17g %.17g %.17g %.17g %.17g",T,m.flip,d[8],d[9],d[10],d[11],d[12]);};printf("ONE v41 NOT-THE-LEAST-TIME [next to a turn while the first peak is held] request %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g | wrong ",i.current.p,i.current.v,i.current.a,i.target.p,i.target.v,i.target.a,i.limits.v_max,i.limits.a_max,i.limits.j_max);D(b,S);printf(" | right ");D(a,T);puts("");}continue;}n++;(h?held:freec)++;double T,S;uint32_t k=fp(&i,&z);if(k){exact++;why[k&15]++;continue;}du(&t,&T);du(&z,&S);if(S<T*(1-1e-12))shorter++;if(S>T*(1+1e-12)+1e-13){worst=std::max(worst,S/T);if(bad++<3)printf("LONGER today %.17g new %.17g: %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g\n",T,S,i.current.p,i.current.v,i.current.a,i.target.p,i.target.v,i.target.a,i.limits.v_max,i.limits.a_max,i.limits.j_max);}}
 if(!other)printf("%ld cases next to a turn (%ld held, %ld free): longer than today %ld (worst %.3g), shorter %ld, exact path %ld (tie %ld root %ld check %ld)\n",n,held,freec,bad,worst,shorter,exact,why[6],why[7],why[9]);}
