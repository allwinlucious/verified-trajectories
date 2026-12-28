// acc LIB COUNT: one joint (and a group of two) of constant acceleration under a small jerk limit, by a^2/j over the larger speed; and motions near 7000 s
#include <dlfcn.h>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <map>
#include <array>
#include <random>
struct J{uint32_t m,c;double x[11];};struct Q{uint32_t c,p;double x[11];};
int main(int n,char**v){void*L=dlopen(v[1],RTLD_NOW);auto f=(uint32_t(*)(Q*,void*,uint32_t*))dlsym(L,"fast_raised_plan");auto g=(uint32_t(*)(J*,size_t,void*,size_t,uint32_t*))dlsym(L,"fast_raised_group");
 std::mt19937_64 r(3);auto d=[&](double a,double b){return a+(b-a)*((r()>>11)*0x1p-53);};static double o[400];uint32_t t;long N=atol(v[2]);
 Q q{0,0,{0,0,1,2,2,1,510000,1.1,1e-6}};printf("the example: %u\n",f(&q,o,&t));
 std::map<int,std::array<long,4>> m;std::map<unsigned,long> K[2];for(long i=0;i<N;i++){double a=std::pow(10,d(-2,2))*(r()&1?1:-1),T=std::pow(10,d(-2,2)),u=d(-3,3)*std::fabs(a)*T,w=u+a*T,p=d(-2,2),e=p+(u+w)/2*T,j=std::pow(10,d(-7,2));
  double x[11]={p,u,a,e,w,a,1.1*(std::fmax(std::fabs(u),std::fabs(w))+a*a/j),1.1*std::fabs(a),j,0,0};if(x[6]>9e8)continue;Q q{0,0,{}};J z[2]={};for(int k=0;k<11;k++)q.x[k]=z[0].x[k]=z[1].x[k]=x[k];
  auto&c=m[(int)std::floor(std::log10(a*a/j/std::fmax(std::fabs(u),std::fabs(w))))];c[0]++;unsigned e1=f(&q,o,&t),e2=g(z,2,o,2,&t);c[1]+=e1!=0;c[2]+=e2!=0;K[0][e1]++;K[1][e2]++;static int sh=0;if(e1==9&&c[0]>50&&sh++<6){printf("code 9: T %.6g",T);for(int k=0;k<9;k++)printf(" %.17g",x[k]);puts("");}if(o[0]>T*(1+1e-6)&&0)c[3]++;}
 for(auto&[k,c]:m)printf("a^2/j over the speed 1e%d: %ld, refused one %.2f %%, two %.2f %%\n",k,c[0],100.*c[1]/c[0],100.*c[2]/c[0]);
 for(int w=0;w<2;w++)for(auto&[k,c]:K[w])printf("%s: code %u %ld\n",w?"two":"one",k,c);
 for(double T:{6999.0,6999.8,6999.95,6999.99,6999.999,6999.9999,6999.999999,7000.000001,7000.1}){Q q{0,0,{0,1,0,T,1,0,1,1,1}};J z[2]={{0,0,{0,1,0,T,1,0,1,1,1}},{0,0,{0,1,0,T,1,0,1,1,1}}};Q y{0,0,{0,0,0,0,0,0,1,1,1}};y.x[3]=T-2;J k[2]={};for(int i=0;i<11;i++)k[0].x[i]=k[1].x[i]=y.x[i];
  unsigned a=f(&q,o,&t),b=g(z,2,o,2,&t),c=f(&y,o,&t),e=g(k,2,o,2,&t);printf("%.7g s: cruise one %u two %u, from rest one %u two %u\n",T,a,b,c,e);}}
