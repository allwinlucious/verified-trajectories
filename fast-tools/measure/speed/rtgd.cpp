// cmpg today.so seed cases: groups against today's library; every answer checked in 128 bits.
#include <dlfcn.h>
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <quadmath.h>
#include <random>
static int why_line;
#include "one.hpp"
#define WHY_TIE (why_line=__LINE__,WHY_TIE)
#define WHY_CHECK (why_line=__LINE__,WHY_CHECK)
#include "group.hpp"
#undef WHY_TIE
#undef WHY_CHECK
typedef __float128 Q;
std::mt19937_64 g; double draw(double a,double b){return a+(b-a)*((g()>>11)*0x1p-53);}
decltype(&motion_plan_joints) pj; decltype(&motion_moves_duration) md;decltype(&motion_move_sample) ms;
double q8(double x){return std::round(x*8)/8;}
struct End{Q p,v,a,vtop,atop;};
// The motion of a row in 128 bits: phases with jerks +,0,-,0,-,0,+; the leftover of T goes into the cruise or the longest hold.
End run(Q p0,Q v0,Q a0,const Row&r,Q b,Q f,Q S,bool neg,bool mid,Q B,Q F,Q*bad){
  Q s=neg?-1:1; End e{p0,v0,a0,0,0}; auto go=[&](Q j,Q t){ if(t<0){ if(-t>*bad)*bad=-t; } 
    if(j!=0){Q z=-e.a/j; if(z>0&&z<t){Q v=e.v+e.a*z+j*z*z/2; if(fabsq(v)>e.vtop)e.vtop=fabsq(v);}}
    e.p+=e.v*t+e.a*t*t/2+j*t*t*t/6; e.v+=e.a*t+j*t*t/2; e.a+=j*t; if(fabsq(e.v)>e.vtop)e.vtop=fabsq(e.v); if(fabsq(e.a)>e.atop)e.atop=fabsq(e.a);};
  Q sb=mid?0:s*b, sf=mid?0:s*f; if(mid)go(B>0?-1:1,fabsq(B));
  Q L=S-(mid?fabsq(B)+fabsq(F):0)-((Q)r.p-sb+r.p+r.z+(Q)r.z+sf+r.h+r.k+r.c); Q h=r.h,k=r.k,c=r.c; if(c>0||(r.h<=0&&r.k<=0&&r.p>=0&&r.z>=0))c+=L;else if(h>=k)h+=L;else k+=L;
  go(s,(Q)r.p-sb);go(0,h);if(c!=0){go(-s,r.p);go(0,c);go(-s,r.z);}else go(-s,(Q)r.p+r.z);go(0,k);go(s,(Q)r.z+sf);
  if(mid)go(F>0?1:-1,fabsq(F)); return e;}
const char*names[]={"through","to rest","target accelerates","eighths","rest","short beside long","sampled"};
static uint32_t (*rat)(const motion_joint*,size_t,Move*,size_t);
#include<map>
std::map<int,int> CC;
int main(int c,char**v){void*fo=dlopen("./diag.so",RTLD_NOW);if(!fo){puts(dlerror());return 2;}rat=(decltype(rat))dlsym(fo,"fast_group");void*o=dlopen(v[1],RTLD_NOW);pj=(decltype(pj))dlsym(o,"motion_plan_joints");md=(decltype(md))dlsym(o,"motion_moves_duration");
 ms=(decltype(ms))dlsym(o,"motion_move_sample");g.seed(atoll(v[2]));long N=atol(v[3]);
 for(int s=0;s<7;s++)for(int n:{2,7}){long eq=0,closeby=0,apart=0,rmore=0,cmore=0,why[WHYS]={},err=0,more=0,less=0,same=0,shown=0,blocks=0,broken=0;double worst=0,wv=0,wp=0,lim=0;
  for(long t=0;t<N;t++){motion_joint q[7];for(int i=0;i<n;i++){motion_joint&x=q[i];do{x=motion_joint{};x.mode=MOTION_TIME;auto&l=x.limits;l.v_max=draw(.5,3);l.a_max=draw(1,10);l.j_max=draw(10,100);x.current.p=draw(-3,3);x.target.p=draw(-3,3);
     if(s!=4){x.current.v=draw(-.8,.8)*l.v_max;x.current.a=draw(-.8,.8)*l.a_max;}if(s!=1&&s!=4)x.target.v=draw(-.8,.8)*l.v_max;if(s==2)x.target.a=draw(-.8,.8)*l.a_max;
     if(s==5&&i)x.target.p=x.current.p+draw(-.3,.3);
     if(s==3)for(double*y:{&l.v_max,&l.a_max,&l.j_max,&x.current.p,&x.current.v,&x.current.a,&x.target.p,&x.target.v})*y=q8(*y);
    }while(std::fabs(x.current.v+x.current.a*std::fabs(x.current.a)/(2*x.limits.j_max))>.99*x.limits.v_max||std::fabs(x.target.v-x.target.a*std::fabs(x.target.a)/(2*x.limits.j_max))>.99*x.limits.v_max);}
   if(s==6){motion_move z[7];motion_span sp;if(pj(q,n,nullptr,z,n,nullptr,nullptr)||md(z,n,&sp))continue;double at=draw(0,1)*sp.last;for(int i=0;i<n;i++)ms(&z[i],at,&q[i].current);}
   motion_move a[7];Move b[7];uint32_t w0=pj(q,n,nullptr,a,n,nullptr,nullptr);int bl=0;Move cb[7];int cw=plan_group(q,n,cb,&bl);int w=rat(q,n,b,n);if(w>12){CC[w]++;w=9;}if(!w&&!cw){if(b[0].T==cb[0].T)eq++;else if(std::fabs(b[0].T-cb[0].T)<=1e-15*cb[0].T)closeby++;else apart++;}else if(!w)rmore++;else if(!cw)cmore++;why[w]++;if(bl)blocks++;if(w&&!cw&&getenv("SHOW")&&shown++<6){printf("WHY %s line %d:",why_name[w],why_line);for(int i=0;i<n;i++)printf(" [%.17g %.17g -> %.17g %.17g d %.17g | %.17g %.17g %.17g]",q[i].current.v,q[i].current.a,q[i].target.v,q[i].target.a,q[i].target.p-q[i].current.p,q[i].limits.v_max,q[i].limits.a_max,q[i].limits.j_max);puts("");}
   if(w0){err++;continue;}if(w)continue;motion_span sp;md(a,n,&sp);double T=sp.last,U=b[0].T;double off=(U-T)/T;if(U==T)same++;else if(U>T)more++;else less++;worst=std::max(worst,std::fabs(off));
   if(std::fabs(off)>1e-14&&shown++<2){printf("DIFF %s today %.17g new %.17g:",names[s],T,U);for(int i=0;i<n;i++)printf(" [%.17g %.17g %.17g -> %.17g %.17g %.17g | %.17g %.17g %.17g]",q[i].current.p,q[i].current.v,q[i].current.a,q[i].target.p,q[i].target.v,q[i].target.a,q[i].limits.v_max,q[i].limits.a_max,q[i].limits.j_max);puts("");}
   for(int i=0;i<n;i++){const Move&m=b[i];Q J=q[i].limits.j_max,S=(Q)m.T*J,bad=0,B=q[i].current.a,F=q[i].target.a;Q p0=0,v0=q[i].current.v*J;
     End x=run(p0,v0,B,m.high,B,F,S,m.kinds==2&&m.M==0,m.apart,B,F,&bad),y=m.kinds==2?x:run(p0,v0,B,m.low,B,F,S,true,m.apart,B,F,&bad);
     Q M=m.M;if(m.kinds==2)M=1;Q pe=(1-M)*y.p+M*x.p,ve=(1-M)*y.v+M*x.v,ae=(1-M)*y.a+M*x.a;Q D=(Q)(q[i].target.p-q[i].current.p)*J*J,P=m.cap,Sm=S-(m.apart?fabsq(B)+fabsq(F):0),V=q[i].limits.v_max*J;
     Q sl=0x1p-43*P*Sm,tv=fminq(sl,0x1p-43*V),u1=fabsq(v0+(m.apart?B*fabsq(B)/2:0)),u2=fabsq((Q)q[i].target.v*J-(m.apart?F*fabsq(F)/2:0));
     Q tp=fminq(2*(sl*Sm+0x1p-51*(u1+u2)*Sm)+(m.apart?tv*fabsq(F):0),0x1p-42*V*S);
     double ev=(double)(fabsq(ve-(Q)q[i].target.v*J)/(tv>0?tv:1e-30Q)),ep=(double)(fabsq(pe-D)/(tp>0?tp:1e-30Q)),l=std::max((double)(fmaxq(x.atop,y.atop)/q[i].limits.a_max-1),(double)(fmaxq(x.vtop,y.vtop)/V-1));
     wv=std::max(wv,ev);wp=std::max(wp,ep);lim=std::max(lim,l);
     if(ev>1||ep>1||l>1e-12||fabsq(ae-F)>1e-25Q||bad>1e-13Q*S){if(broken++<2)printf("BROKEN joint %d of %d: end v %.2g p %.2g of the allowance, limit %.2g, phase %.2g apart %u kind %u M %.17g cap %.3g fits a: %.17g %.17g -> %.17g %.17g d %.17g lim %.17g %.17g %.17g T %.17g\n",i,n,ev,ep,l,(double)(bad/S),m.apart,m.kinds,m.M,m.cap,q[i].current.v,q[i].current.a,q[i].target.v,q[i].target.a,(double)(D/J/J),q[i].limits.v_max,q[i].limits.a_max,q[i].limits.j_max,m.T);}}}
printf("codes");for(auto&c:CC)printf(" %d:%d",c.first,c.second);puts("");CC.clear();  printf("%-18s x%d %7ld exact path %.3f %% (",names[s],n,N,100.*(N-why[0])/N);for(int w=1;w<WHYS;w++)if(why[w])printf(" %s %ld",why_name[w],why[w]);
  printf(" ) today errs %ld; same %ld longer %ld shorter %ld worst %.2g; waited for a gap %ld; broken %ld, end v %.2g p %.2g of the allowance, over limits %.2g | C++ same bits %ld next %ld apart %ld only Rattle %ld only C++ %ld\n",err,same,more,less,worst,blocks,broken,wv,wp,lim,eq,closeby,apart,rmore,cmore);}
}
