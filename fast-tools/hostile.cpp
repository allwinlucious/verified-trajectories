// hostile SEED: single ramps, with a cruise next to 0 between two peaks of which one is below 0: rows that the check accepted
#include <dlfcn.h>
#include <cstdio>
#include <cstring>
#include <cmath>
#include <random>
#include "motion.h"
std::mt19937_64 g;double draw(double a,double b){return a+(b-a)*((g()>>11)*0x1p-53);}
int main(int c,char**v){typedef uint32_t(*P)(const motion_input*,motion_trajectory*);typedef uint32_t(*J)(const motion_input*,const motion_trajectory*);void*o=dlopen("./fast0.so",RTLD_NOW),*f=dlopen("./fast.so",RTLD_NOW);P po=(P)dlsym(f,"fast_plan");J a=(J)dlsym(o,"fast_judge"),b=(J)dlsym(f,"fast_judge");g.seed(atoll(v[1]));int n=0;long was=0;
 for(long k=0;k<400000;k++){motion_input i{};double A=draw(1,5),j=draw(5,50),x=draw(-1,1)*A,y=draw(-1,1)*A,V=draw(.5,2);bool up=y>x;double T=std::fabs(y-x)/j,s=up?1:-1;i.current.v=draw(-.5,.5)*V;i.current.a=x;i.target.a=y;i.limits.a_max=A;i.limits.j_max=j;i.limits.v_max=9*V;i.target.v=i.current.v+x*T+s*j*T*T/2;i.target.p=i.current.v*T+x*T*T/2+s*j*T*T*T/6;motion_trajectory t{};if(po(&i,&t))continue;double w[13];memcpy(w,t.words,104);if(w[12]!=0||w[8]*w[9]>=0||b(&i,&t))continue;motion_trajectory z=t;w[12]=1e-17*(std::fabs(w[8])+std::fabs(w[9]));memcpy(z.words,w,104);if(a(&i,&z)==0&&b(&i,&z)!=0){was++;if(n<4){n++;double d[13];memcpy(d,t.words,104);printf("ONE v52 NEGATIVE-PHASE [a cruise next to 0 after a peak below 0] request 0 %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g | wrong %.17g %u %.17g %.17g %.17g %.17g %.17g | right %.17g %u %.17g %.17g %.17g %.17g %.17g\n",i.current.v,i.current.a,i.target.p,i.target.v,i.target.a,i.limits.v_max,i.limits.a_max,i.limits.j_max,T,z.flip,w[8],w[9],w[10],w[11],w[12],T,t.flip,d[8],d[9],d[10],d[11],d[12]);}}}
 fprintf(stderr,"%ld rows that the old check accepts and this one refuses\n",was);}
