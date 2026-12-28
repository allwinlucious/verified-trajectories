// same A.so B.so COUNT SEED: both libraries, bit by bit, on requests within and outside the limits
#include <dlfcn.h>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <cmath>
#include <cstdlib>
#include <random>
struct J{uint32_t m,c;double x[11];};
int main(int n,char**v){void*L[2]={dlopen(v[1],RTLD_NOW),dlopen(v[2],RTLD_NOW)};if(!L[0]||!L[1]){puts(dlerror());return 2;}
 std::mt19937_64 g(atoi(v[4]));auto d=[&](double a,double b){return a+(b-a)*((g()>>11)*0x1p-53);};long count=atol(v[3]);
 const char*f[4]={"fast_any_plan","fast_any_plain","fast_any_group","fast_any_plain_group"};
 for(int k=0;k<4;k++){long diff=0,ok=0,back=0,refused=0;for(long i=0;i<count;i++){int N=k<2?1:1+g()%7;J q[16];memset(q,0,sizeof q);
  for(int a=0;a<N;a++){auto*x=q[a].x;x[6]=d(.5,3);x[7]=d(1,10);x[8]=k%2?INFINITY:d(10,100);double w=g()%3?1.5:.8;x[0]=d(-3,3);x[1]=d(-w,w)*x[6];x[2]=k%2?0:d(-w,w)*x[7];x[3]=d(-3,3);x[4]=g()%2?0:d(-.8,.8)*x[6];}
  static double o[2][400],b[2][400];uint32_t t[2]={0,0},r[2];memset(o,0,sizeof o);memset(b,0,sizeof b);
  for(int l=0;l<2;l++){void*p=dlsym(L[l],f[k]);if(k<2){struct{uint32_t c,p;double x[11];}z;z.c=z.p=0;memcpy(z.x,q[0].x,88);r[l]=((uint32_t(*)(void*,void*,void*,uint32_t*))p)(&z,o[l],b[l],t+l);}else r[l]=((uint32_t(*)(void*,size_t,void*,size_t,void*,size_t,uint32_t*))p)(q,N,o[l],N,b[l],N,t+l);}
  bool w=false;for(int a=0;a<N;a++)w|=((uint32_t*)b[0])[a*20]!=0;ok+=r[0]==0;back+=r[0]==0&&w;refused+=r[0]!=0;if(r[0]!=r[1]||(r[0]==0&&(t[0]!=t[1]||memcmp(o[0],o[1],3200)||memcmp(b[0],b[1],3200))))diff++;}
  printf("%s: %ld answered, %ld of them with a way back, %ld refused, %ld different\n",f[k],ok,back,refused,diff);}}
