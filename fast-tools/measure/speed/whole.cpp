// whole LIB COUNT SEED KIND: every time from which on a joint can land again after it could not has to be on its list. Scanned in steps.
#include <dlfcn.h>
#include <cmath>
#include <cstdio>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <random>
#include <vector>
#include <algorithm>
struct J{uint32_t m,c;double x[11];};
int main(int n,char**v){void*L=dlopen(v[1],RTLD_NOW);if(!L){puts(dlerror());return 2;}auto at=(uint32_t(*)(J*,double))dlsym(L,"dbg_lands");auto list=(size_t(*)(J*,double*,size_t))dlsym(L,"dbg_list");
 std::mt19937_64 g(atoi(v[3]));auto d=[&](double a,double b){return a+(b-a)*((g()>>11)*0x1p-53);};long N=atol(v[2]);int kind=atoi(v[4]);long miss=0,gaps=0;int shown=0;static double o[4000];
 for(long i=0;i<N;){J q{};auto*x=q.x;double V=d(.5,3),A=d(1,10),Z=std::pow(10,d(0,2));x[6]=V;x[7]=A;x[8]=Z;x[1]=d(-1,1)*V;x[4]=d(-1,1)*V;x[2]=d(-1,1)*A;x[5]=kind?d(-1,1)*A:0;if(kind==2&&g()%2)x[2]=std::copysign(A,x[2]);if(kind==2&&g()%2)x[4]=std::copysign(V,x[4]),x[5]=0;
  auto ok=[&](double u,double a){return std::fabs(u+a*std::fabs(a)/(2*Z))<=V;};if(!ok(x[1],x[2])||!ok(x[4],-x[5]))continue;x[0]=0;x[3]=std::pow(10,d(-3,.5))*(g()%2?1:-1);
  size_t k=list(&q,o,4000);if(!k)continue;i++;std::vector<double> t;for(size_t j=0;j<k;j++)t.push_back(o[12*j]);std::sort(t.begin(),t.end());double top=1.1*t.back();if(!(top<1e3))top=1e3;const int M=1500;bool was=at(&q,top/M*.5);
  for(int j=1;j<M;j++){double u=top*(j+.5)/M;bool now=at(&q,u);if(now&&!was){gaps++;double lo=u-top/M,hi=u;for(int b=0;b<60;b++){double m=.5*(lo+hi);if(at(&q,m))hi=m;else lo=m;}bool in=false;for(double y:t)in|=std::fabs(y-hi)<=1e-7*hi;if(!in){miss++;if(shown++<6){printf("missing %.17g | request",hi);for(int z=0;z<9;z++)printf(" %.17g",x[z]);puts("");}}}was=now;}}
 printf("kind %d seed %s: %ld joints, %ld times to land from, %ld not on the list\n",kind,v[3],N,gaps,miss);}
