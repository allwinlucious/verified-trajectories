// lat A.so B.so [N]: the time of both on the same requests in alternating rounds, mean of the least of 7, and the slowest; instructions if the machine counts them
#include <dlfcn.h>
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <random>
#include <vector>
#include <unistd.h>
#include <linux/perf_event.h>
#include <sys/syscall.h>
struct J{uint32_t m,c;double x[11];};typedef uint32_t(*G)(J*,size_t,void*,size_t);
static double now(){timespec t;clock_gettime(CLOCK_MONOTONIC_RAW,&t);return 1e9*t.tv_sec+t.tv_nsec;}
int main(int c,char**v){perf_event_attr a;memset(&a,0,sizeof a);a.type=0;a.size=sizeof a;a.config=1;a.exclude_kernel=a.exclude_hv=1;int pf=syscall(SYS_perf_event_open,&a,0,-1,-1,0);auto ins=[&]{long long x=0;if(pf>=0&&read(pf,&x,8)!=8)x=0;return x;};
 void*L[2]={dlopen(v[1],RTLD_NOW),dlopen(v[2],RTLD_NOW)};for(auto l:L)if(!l){puts(dlerror());return 2;}static double o[400];
 for(int plain=0;plain<2;plain++)for(const char*k:{"rest","moving","through","close"}){const int N=3000,n=7;std::mt19937_64 g(1);auto d=[&](double a,double b){return a+(b-a)*((g()>>11)*0x1p-53);};std::vector<J> q(N*n);
  for(auto&j:q){auto*x=j.x;memset(&j,0,sizeof j);x[6]=d(.5,3);x[7]=d(1,10);x[8]=plain?INFINITY:d(10,100);x[0]=d(-3,3);x[3]=d(-3,3);if(*k!='r')do{x[1]=d(-.8,.8)*x[6];x[2]=plain?0:d(-.8,.8)*x[7];}while(std::fabs(x[1]+x[2]*std::fabs(x[2])/(2*x[8]))>.99*x[6]);if(*k=='t'||*k=='c')x[4]=d(-.8,.8)*x[6];if(*k=='c')x[3]=x[0]+d(-.3,.3);}
  G f[2];for(int l=0;l<2;l++)f[l]=(G)dlsym(L[l],plain?"fast_plain_group":"fast_group");std::vector<double> b[2];long long in[2];for(int l=0;l<2;l++)b[l].assign(N,1e99);
  for(int r=0;r<7;r++)for(int l=0;l<2;l++){long long s=ins();for(int i=0;i<N;i++){double t=now();f[l](&q[i*n],n,o,n);b[l][i]=std::min(b[l][i],now()-t);}in[l]=(ins()-s)/N;}
  printf("%-5s %-8s",plain?"none":"jerk",k);for(int l=0;l<2;l++){double m=0;for(double t:b[l])m+=t/N;std::sort(b[l].begin(),b[l].end());printf(" | mean %6.0f median %6.0f 99%% %6.0f slowest %7.0f ns, %lld instructions",m,b[l][N/2],b[l][N*99/100],b[l][N-1],in[l]);}puts("");}}
