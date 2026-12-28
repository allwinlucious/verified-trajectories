// cmp1 today.so seed cases rounds: durations against today's library, reasons, and times.
#include <dlfcn.h>
#include <time.h>
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <random>
#include <vector>
#include "plain.hpp"
#include <quadmath.h>
typedef __float128 Q;
std::mt19937_64 g; double draw(double a,double b){return a+(b-a)*((g()>>11)*0x1p-53);}
double now(){timespec t;clock_gettime(CLOCK_MONOTONIC_RAW,&t);return t.tv_sec*1e9+t.tv_nsec;}
decltype(&motion_plan) po; decltype(&motion_duration) du; decltype(&motion_sample) sa;decltype(&motion_plan_joints) pj;decltype(&motion_moves_duration) md;
const char*names[]={"through","to rest","from rest to rest","target accelerates","eighths","tiny way","sampled","at the limits","wide limits"};
bool ok(const motion_input&i){auto f=[&](const motion_state&s,double k){return std::fabs(s.v+k*s.a*std::fabs(s.a)/(2*i.limits.j_max))<=.99*i.limits.v_max;};return f(i.current,1)&&f(i.target,-1);}
double q8(double x){return std::round(x*8)/8;}
motion_input one(int s){motion_input i{};do{i.limits.v_max=draw(.5,3);i.limits.a_max=draw(1,10);i.limits.j_max=draw(10,100);
 if(s==8){i.limits.v_max=std::pow(10,draw(-4,4));i.limits.a_max=std::pow(10,draw(-4,4));i.limits.j_max=std::pow(10,draw(-4,5));}
 double V=i.limits.v_max,A=i.limits.a_max;i.current.p=draw(-3,3);i.target.p=draw(-3,3);
 if(s!=2){i.current.v=draw(-.8,.8)*V;i.current.a=draw(-.8,.8)*A;}if(s!=1&&s!=2)i.target.v=draw(-.8,.8)*V;if(s==3||s==8)i.target.a=draw(-.8,.8)*A;
 if(s==4)for(double*x:{&i.limits.v_max,&i.limits.a_max,&i.limits.j_max,&i.current.p,&i.current.v,&i.current.a,&i.target.p,&i.target.v})*x=q8(*x);
 if(s==5)i.target.p=i.current.p+(g()&1?1:-1)*std::pow(10,draw(-12,-1));
 if(s==7){switch(g()%4){case 0:i.current.v=(g()&1?V:-V);i.current.a=0;break;case 1:i.target.v=(g()&1?V:-V);break;case 2:i.current.a=(g()&1?A:-A);break;default:i.current.v=V;i.current.a=0;i.target.v=V;}}
 }while(s==7?std::fabs(i.current.v+i.current.a*std::fabs(i.current.a)/(2*i.limits.j_max))>i.limits.v_max:!ok(i));
 if(s==6){motion_trajectory t;double T;if(po(&i,&t)==0&&du(&t,&T)==0){motion_state c;if(sa(&t,draw(0,1)*T,&c)==0)i.current=c;}}
 return i;}

// The answer in 128 bits next to the table of the spec: over a_max (0), over v_max (2^-43), end v and p (2^-43 q and q T). Prints what is past it.
double worst_v=0,worst_p=0,worst_lim=0;
bool holds(const motion_input&i,const motion_trajectory&t){double w[13];std::memcpy(w,t.words,sizeof w);Q s=t.flip?-1:1,J=i.limits.j_max,u=i.current.v,x=0,a=i.current.a,b=s*a,f=s*(Q)i.target.a;double P=w[8],Z=w[9];
 Q top=fabsq(u),hi=fabsq(a),q=fabsq((Q)i.current.v)+fabsq((Q)i.target.v)+a*a/J+(Q)i.target.a*i.target.a/J,T=0;bool bad=false;Q mid=u;
 auto go=[&](Q j,Q l){Q t=l/J;j*=J;if(t<0)bad=true;if(j!=0){Q z=-a/j;if(z>0&&z<t){Q y=u+a*z+j*z*z/2;top=fmaxq(top,fabsq(y));}}x+=u*t+a*t*t/2+j*t*t*t/6;u+=a*t+j*t*t/2;a+=j*t;T+=t;top=fmaxq(top,fabsq(u));hi=fmaxq(hi,fabsq(a));};
 go(s,(Q)P-b);go(0,w[10]);if(w[12]>0){go(-s,P);mid=u;go(0,w[12]);go(-s,Z);}else if(P>0&&Z>0){go(-s,P);mid=u;go(-s,Z);}else go(-s,(Q)P+Z);go(0,w[11]);go(s,(Q)Z+f);
 q+=fabsq(mid-(Q)i.current.v)+fabsq(mid-(Q)i.target.v);
 double ev=(double)(fabsq(u-(Q)i.target.v)/(q*0x1p-43Q)),ep=(double)(fabsq(x-((Q)i.target.p-i.current.p))/(q*T*0x1p-43Q)),l=std::max((double)((hi/i.limits.a_max-1)*1e30Q),(double)((top/i.limits.v_max-1)*0x1p43Q));
 if(q==0||T==0){ev=ep=0;}
 worst_v=std::max(worst_v,ev);worst_p=std::max(worst_p,ep);worst_lim=std::max(worst_lim,l);return !bad&&ev<=1&&ep<=1&&l<=1;}
bool holds_plain(const motion_input&i,const Ramps&r,double T,bool one){Q A=i.limits.a_max,v0=i.current.v,vf=i.target.v,w=r.w;if(fabsq(w)>i.limits.v_max)return false;Q s=fmaxq(fabsq(w),fmaxq(fabsq(v0),fabsq(vf)));if(s==0||T==0)return true;
 // One joint: the three lengths as given. A group: the speed w, and the middle is what is left of T.
 Q a1=w>=v0?A:-A,a3=vf>=w?A:-A,t1=one?(Q)r.t1:fabsq(w-v0)/A,t3=one?(Q)r.t3:fabsq(w-vf)/A,t2=one?(Q)r.t2:(Q)r.T-t1-t3,x=v0*t1+a1*t1*t1/2,u=v0+a1*t1;x+=u*t2+u*t3+a3*t3*t3/2;u+=a3*t3;
 double ep=(double)(fabsq(x-((Q)i.target.p-i.current.p))/(16*0x1p-53Q*s*T)),ev=(double)(fabsq(u-vf)/(4*0x1p-53Q*s)),et=(double)(fabsq(t1+t2+t3-r.T)/(2*0x1p-53Q*T));worst_p=std::max(worst_p,ep);worst_v=std::max(worst_v,ev);worst_lim=std::max(worst_lim,et);return t2>=-1e-30Q*T&&ep<=1&&ev<=1&&et<=1;}
int main(int c,char**v){void*o=dlopen(v[1],RTLD_NOW);if(!o){puts(dlerror());return 2;}po=(decltype(po))dlsym(o,"motion_plan");du=(decltype(du))dlsym(o,"motion_duration");sa=(decltype(sa))dlsym(o,"motion_sample");
 pj=(decltype(pj))dlsym(o,"motion_plan_joints");md=(decltype(md))dlsym(o,"motion_moves_duration");g.seed(atoll(v[2]));long N=atol(v[3]);int R=atoi(v[4]);
 for(int s=0;s<9;s++){long why[WHYS]={},err=0,more=0,less=0,bad=0,shown=0,broken=0;worst_v=worst_p=worst_lim=0;double worst=0,far=0,most=0;std::vector<motion_input> in;
  for(long k=0;k<N;k++){motion_input i=one(s);motion_trajectory x{},y{};uint32_t a=po(&i,&x);int w=plan_one(&i,&y);why[w]++;if(R&&in.size()<4000&&a==0)in.push_back(i);
   if(a){err++;if((w==DONE||(w==REFUSED&&a!=2))&&shown++<2)printf("ANSWERED %u\n",a);continue;}if(w==REFUSED){puts("WRONGLY REFUSED");}if(w){if(getenv("SHOW")&&s==6&&shown++<8)printf("WHY %s today: %.17g %.17g %.17g -> %.17g %.17g lim %.17g %.17g %.17g row %u\n",why_name[w],i.current.p,i.current.v,i.current.a,i.target.p,i.target.v,i.limits.v_max,i.limits.a_max,i.limits.j_max,x.row);continue;}double T,U;du(&x,&T);if(du(&y,&U)){bad++;continue;}
   double off=(U-T)/T;worst=std::max(worst,std::fabs(off));if(off>0x1p-51){more++;most=std::max(most,off);}if(off<-0x1p-51)less++;
   if(false)printf("SHORT %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g\n",T,U,i.current.p,i.current.v,i.current.a,i.target.p,i.target.v,i.target.a,i.limits.v_max,i.limits.a_max,i.limits.j_max);if(off>4.5e-16&&shown++<3)printf("DIFF %s today %.17g new %.17g: %.17g %.17g %.17g -> %.17g %.17g %.17g lim %.17g %.17g %.17g\n",names[s],T,U,i.current.p,i.current.v,i.current.a,i.target.p,i.target.v,i.target.a,i.limits.v_max,i.limits.a_max,i.limits.j_max);
   if(!holds(i,y)&&broken++<3)printf("BROKEN %s %.17g %.17g %.17g -> %.17g %.17g %.17g lim %.17g %.17g %.17g\n",names[s],i.current.p,i.current.v,i.current.a,i.target.p,i.target.v,i.target.a,i.limits.v_max,i.limits.a_max,i.limits.j_max);motion_state e;if(sa(&y,U*(1-1e-15),&e)==0)far=std::max(far,std::fabs(e.p-i.target.p)/(1+std::fabs(i.target.p)));}
  printf("%-20s %8ld exact path %.3f %% (",names[s],N,100.*(N-why[0]-why[REFUSED])/N);for(int w=1;w<WHYS;w++)if(why[w])printf(" %s %ld",why_name[w],why[w]);printf(" ) today errs %ld; longer %ld shorter %ld worst %.2g bad %ld end %.1g",err,more,less,worst,bad,far);printf(" broken %ld v %.2g p %.2g lim %.2g",broken,worst_v,worst_p,worst_lim);if(most>0)printf(" longest by %.2g",most);
  if(R){std::vector<double> t[2];for(int r=0;r<R;r++)for(int z=0;z<2;z++){motion_trajectory x;double a=now();if(z)for(auto&i:in){if(plan_one(&i,&x))po(&i,&x);__asm__ volatile(""::"r"(&x):"memory");}else for(auto&i:in)po(&i,&x);t[z].push_back((now()-a)/in.size());}
   for(auto&x:t)std::sort(x.begin(),x.end());printf("; ns today %.0f new %.0f",t[0][R/2],t[1][R/2]);}
  puts("");}

 for(int s:{0,1,2,4,5,7}){long why[WHYS]={},more=0,less=0,broken=0,errs=0;double worst=0;worst_p=worst_v=worst_lim=0;for(long k=0;k<N;k++){motion_input i=one(s);i.limits.j_max=INFINITY;i.current.a=i.target.a=0;motion_trajectory x;Ramps y;uint32_t a=po(&i,&x);int w=plan_plain(&i,&y);why[w]++;if(a){errs++;continue;}if(w)continue;double T;du(&x,&T);double off=T>0?(y.T-T)/T:y.T;worst=std::max(worst,std::fabs(off));if(off>0x1p-51)more++;if(off<-0x1p-51)less++;
   if(std::fabs(off)>1e-12&&more+less<4)printf("DIFF plain %s today %.17g new %.17g: %.17g %.17g -> %.17g %.17g lim %.17g %.17g\n",names[s],T,y.T,i.current.p,i.current.v,i.target.p,i.target.v,i.limits.v_max,i.limits.a_max);
   if(!holds_plain(i,y,T,true)&&broken++<2)printf("BROKEN plain %s: %.17g %.17g -> %.17g %.17g lim %.17g %.17g T %.17g w %.17g\n",names[s],i.current.p,i.current.v,i.target.p,i.target.v,i.limits.v_max,i.limits.a_max,y.T,y.w);}
  printf("no jerk %-20s %ld exact path %.4f %% (",names[s],N,100.*(N-why[0])/N);for(int w=1;w<WHYS;w++)if(why[w])printf(" %s %ld",why_name[w],why[w]);printf(" ) today errs %ld longer %ld shorter %ld worst %.2g broken %ld p %.2g v %.2g time %.2g\n",errs,more,less,worst,broken,worst_p,worst_v,worst_lim);}
 for(int n:{2,7})for(int s:{0,1,2,4,5}){long why[WHYS]={},more=0,less=0,same=0,broken=0;double worst=0;worst_p=worst_v=worst_lim=0;for(long k=0;k<N/4;k++){motion_joint q[7]{};for(int i=0;i<n;i++){motion_input z=one(s);q[i].mode=0;q[i].current=z.current;q[i].target=z.target;q[i].limits=z.limits;q[i].limits.j_max=INFINITY;q[i].current.a=0;}
   motion_move m[7];Ramps y[7];uint32_t a=pj(q,n,nullptr,m,n,nullptr,nullptr);int w=plan_plain_group(q,n,y);why[w]++;if(a||w)continue;motion_span sp;md(m,n,&sp);double T=sp.last,off=(y[0].T-T)/T;if(off==0)same++;else if(off>0)more++;else less++;worst=std::max(worst,std::fabs(off));
   if(std::fabs(off)>1e-12&&more+less<4){printf("DIFF plain group %s today %.17g new %.17g:",names[s],T,y[0].T);for(int i=0;i<n;i++)printf(" [%.17g %.17g -> %.17g %.17g | %.17g %.17g]",q[i].current.p,q[i].current.v,q[i].target.p,q[i].target.v,q[i].limits.v_max,q[i].limits.a_max);puts("");}
   for(int i=0;i<n;i++){motion_input z{0,q[i].current,q[i].target,q[i].limits};if(!holds_plain(z,y[i],y[i].T,false)&&broken++<2)printf("BROKEN plain group %s: %.17g %.17g -> %.17g %.17g lim %.17g %.17g T %.17g w %.17g\n",names[s],z.current.p,z.current.v,z.target.p,z.target.v,z.limits.v_max,z.limits.a_max,y[i].T,y[i].w);}}
  printf("no jerk x%d %-17s %ld exact path %.4f %% (",n,names[s],N/4,100.*(N/4-why[0])/(N/4));for(int w=1;w<WHYS;w++)if(why[w])printf(" %s %ld",why_name[w],why[w]);printf(" ) same %ld longer %ld shorter %ld worst %.2g broken %ld p %.2g v %.2g time %.2g\n",same,more,less,worst,broken,worst_p,worst_v,worst_lim);}
}
