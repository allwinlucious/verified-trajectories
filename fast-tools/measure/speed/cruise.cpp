// cruise LIB COUNT: a joint near its speed limit goes on to a target at K numbers from its speed, with another joint that is quicker
#include <dlfcn.h>
#include <cmath>
#include <cstdio>
#include <cstdint>
#include <cstdlib>
#include <random>
struct J{uint32_t m,c;double x[11];};
int main(int n,char**v){void*L=dlopen(v[1],RTLD_NOW);if(!L){puts(dlerror());return 2;}auto f=(uint32_t(*)(J*,size_t,void*,size_t,uint32_t*))dlsym(L,"fast_raised_group");
 std::mt19937_64 g(5);auto d=[&](double a,double b){return a+(b-a)*((g()>>11)*0x1p-53);};static double o[400];
 for(int at=0;at<3;at++)for(int k:{0,1,2,4,16,64,256,4096}){long far=0,bad=0,N=atol(v[2]);for(long i=0;i<N;i++){double V=d(.5,3),w=at?V*(at==1?1:.7):V,u=w;for(int j=0;j<k;j++)u=std::nextafter(u,0);if(at==0)std::swap(u,w);
  J q[2]={{0,0,{d(-3,3),u,0,0,w,0,V,d(1,10),d(10,100),0,0}},{0,0,{0,0,0,.001,0,0,3,10,100,0,0}}};q[0].x[3]=q[0].x[0]+d(.5,3);uint32_t t=0;int r=f(q,2,o,2,&t);bad+=r!=0;if(!r&&at<2)far+=o[0]>(q[0].x[3]-q[0].x[0])/V*(1+1e-3);}
  printf("%s, %d numbers apart: %.2f %% refused, %.2f %% detours\n",at==0?"start at the limit, target below":at==1?"target at the limit, start below":"both at 0.7 of it",k,100.*bad/N,100.*far/N);}}
