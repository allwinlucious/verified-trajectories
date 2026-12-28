// wrong LABEL SEED CASES [SO]: lets one old version answer, judges in 128 bits, and prints each wrong answer beside the right one.
#include <dlfcn.h>
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <random>
#include <vector>
#include <quadmath.h>
#ifdef GROUP
#include "group.hpp"
#else
#include "one.hpp"
struct Move { double T, cap, M; Row low, high; uint32_t apart, kinds; };
#endif
#ifdef PLAIN
#include "plain.hpp"
#else
struct Ramps { double T, w, t1, t2, t3; };
#endif
typedef __float128 Q;
std::mt19937_64 g; double draw(double a,double b){return a+(b-a)*((g()>>11)*0x1p-53);}
decltype(&motion_plan) po; decltype(&motion_duration) du; decltype(&motion_sample) sa;decltype(&motion_plan_joints) pj;decltype(&motion_moves_duration) md;decltype(&motion_move_sample) ms;
typedef uint32_t (*F1)(const motion_input*,motion_trajectory*);typedef uint32_t (*FP)(const motion_input*,Ramps*);typedef uint32_t (*FG)(const motion_joint*,size_t,Move*,size_t);typedef uint32_t (*FQ)(const motion_joint*,size_t,Ramps*,size_t);
F1 r1,o1;FP rp,op;FG rg,og;FQ rq,oq;
const char*names[]={"through","to rest","rest","target accelerates","eighths","tiny way","sampled","at the limits","wide limits"};
bool ok(const motion_input&i){auto f=[&](const motion_state&s,double k){return std::fabs(s.v+k*s.a*std::fabs(s.a)/(2*i.limits.j_max))<=.99*i.limits.v_max;};return f(i.current,1)&&f(i.target,-1);}
double q8(double x){return std::round(x*8)/8;}
motion_input one(int s,bool sample=true){motion_input i{};do{i.limits.v_max=draw(.5,3);i.limits.a_max=draw(1,10);i.limits.j_max=draw(10,100);
 if(s==8){i.limits.v_max=std::pow(10,draw(-4,4));i.limits.a_max=std::pow(10,draw(-4,4));i.limits.j_max=std::pow(10,draw(-4,5));}
 double V=i.limits.v_max,A=i.limits.a_max;i.current.p=draw(-3,3);i.target.p=draw(-3,3);i.current.v=i.current.a=i.target.v=i.target.a=0;
 if(s!=2){i.current.v=draw(-.8,.8)*V;i.current.a=draw(-.8,.8)*A;}if(s!=1&&s!=2)i.target.v=draw(-.8,.8)*V;if(s==3||s==8)i.target.a=draw(-.8,.8)*A;
 if(s==4)for(double*x:{&i.limits.v_max,&i.limits.a_max,&i.limits.j_max,&i.current.p,&i.current.v,&i.current.a,&i.target.p,&i.target.v})*x=q8(*x);
 if(s==5)i.target.p=i.current.p+(g()&1?1:-1)*std::pow(10,draw(-12,-1));
 if(s==7){switch(g()%4){case 0:i.current.v=(g()&1?V:-V);i.current.a=0;break;case 1:i.target.v=(g()&1?V:-V);break;case 2:i.current.a=(g()&1?A:-A);break;default:i.current.v=V;i.current.a=0;i.target.v=V;}}
 }while(s==7?std::fabs(i.current.v+i.current.a*std::fabs(i.current.a)/(2*i.limits.j_max))>i.limits.v_max:!ok(i));
 if(s==6&&sample){motion_trajectory t;double T;if(po(&i,&t)==0&&du(&t,&T)==0){motion_state c;if(sa(&t,draw(0,1)*T,&c)==0)i.current=c;}}
 return i;}
struct Miss{double v,p,a,over,back;};  // the end errors as shares of the allowed ones, a and v past their limits, a negative length of time
struct End{Q p,v,a,vtop,atop;};
End run(Q p0,Q v0,Q a0,const Row&r,Q b,Q f,Q L,bool neg,bool mid,Q B,Q F,Q*bad){
  Q s=neg?-1:1; End e{p0,v0,a0,0,0}; auto go=[&](Q j,Q t){ if(t<0&&-t>*bad)*bad=-t;
    if(j!=0){Q z=-e.a/j; if(z>0&&z<t){Q v=e.v+e.a*z+j*z*z/2; if(fabsq(v)>e.vtop)e.vtop=fabsq(v);}}
    e.p+=e.v*t+e.a*t*t/2+j*t*t*t/6; e.v+=e.a*t+j*t*t/2; e.a+=j*t; if(fabsq(e.v)>e.vtop)e.vtop=fabsq(e.v); if(fabsq(e.a)>e.atop)e.atop=fabsq(e.a);};
  Q sb=mid?0:s*b, sf=mid?0:s*f; if(mid)go(B>0?-1:1,fabsq(B));
  Q h=r.h,k=r.k,c=r.c; if(L>=0||L<0){if(c>0||(r.h<=0&&r.k<=0&&r.p>=0&&r.z>=0))c+=L;else if(h>=k)h+=L;else k+=L;}
  go(s,(Q)r.p-sb);go(0,h);if(c!=0){go(-s,r.p);go(0,c);go(-s,r.z);}else go(-s,(Q)r.p+r.z);go(0,k);go(s,(Q)r.z+sf);
  if(mid)go(F>0?1:-1,fabsq(F)); return e;}
Miss judge(const motion_input&i,const motion_trajectory&t){double w[13];memcpy(w,t.words,104);Q J=i.limits.j_max,u=i.current.v*J,wf=i.target.v*J;Row r{w[8],w[9],w[10],w[11],w[12]};Q bad=0;Q b=i.current.a,f=i.target.a,s=t.flip?-1:1;
 End e=run(0,u,b,r,b,f,0,t.flip,false,0,0,&bad);Q T=2*((Q)r.p+r.z)+r.h+r.k+r.c+s*(f-b),mid=(r.c>0||(r.p>0&&r.z>0))?u-s*b*fabsq(b)/2*(s*b>0?1:-1)*0+0:u;
 if(r.c>0||(r.p>0&&r.z>0)){Q x=u-s*b*b/2;mid=x+s*(Q)r.p*((Q)r.p+r.h);}
 Q q=fabsq(u)+fabsq(wf)+b*b+f*f+fabsq(mid-u)+fabsq(mid-wf),D=((Q)i.target.p-i.current.p)*J*J;if(q==0||T==0)return{(double)fabsq(e.v-wf)>0?1e9:0,(double)fabsq(e.p-D)>0?1e9:0,0,0,0};
 return{(double)(fabsq(e.v-wf)/(q*0x1p-43Q)),(double)(fabsq(e.p-D)/(q*T*0x1p-43Q)),(double)(fabsq(e.a-f)),(double)fmaxq(e.atop/i.limits.a_max-1-1e-25Q,e.vtop/(i.limits.v_max*J)-1-0x1p-43Q),(double)bad};}
Miss judge(const motion_joint&q,const Move&m){Q J=q.limits.j_max,S=(Q)m.T*J,bad=0,B=q.current.a,F=q.target.a,v0=q.current.v*J;Q in=S-(m.apart?fabsq(B)+fabsq(F):0);
 auto L=[&](const Row&r,int s){return in-((m.apart?(Q)0:s*(F-B))+2*((Q)r.p+r.z)+r.h+r.k+r.c);};bool alone=m.kinds==2;
 End x=run(0,v0,B,m.high,B,F,L(m.high,alone&&m.M==0?-1:1),alone&&m.M==0,m.apart,B,F,&bad),y=alone?x:run(0,v0,B,m.low,B,F,L(m.low,-1),true,m.apart,B,F,&bad);
 Q M=alone?1:m.M,pe=(1-M)*y.p+M*x.p,ve=(1-M)*y.v+M*x.v,ae=(1-M)*y.a+M*x.a,D=(Q)(q.target.p-q.current.p)*J*J,P=fmaxq(m.cap,fmaxq(fabsq(B),fabsq(F))),V=q.limits.v_max*J,sl=0x1p-43*P*S,tv=fminq(sl,0x1p-43*V),u1=fabsq(v0+(m.apart?B*fabsq(B)/2:0)),u2=fabsq((Q)q.target.v*J-(m.apart?F*fabsq(F)/2:0));
 Q tp=fminq(2*(sl*S+0x1p-51*(u1+u2)*S)+(m.apart?tv*fabsq(F):0),0x1p-42*V*S);
 return{(double)(fabsq(ve-(Q)q.target.v*J)/(tv>0?tv:1e-30Q)),(double)(fabsq(pe-D)/(tp>0?tp:1e-30Q)),(double)(fabsq(ae-F)>1e-20Q?1:0),(double)fmaxq(fmaxq(x.atop,y.atop)/q.limits.a_max-1-2e-12Q,fmaxq(x.vtop,y.vtop)/V-1-2e-12Q),(double)(bad>1e-13Q*S?bad:0)};}
Miss judge(const motion_state&c,const motion_state&t,const motion_limits&l,const Ramps&r,bool one){Q A=l.a_max,v0=c.v,vf=t.v,w=r.w,T=r.T,s=fmaxq(fabsq(w),fmaxq(fabsq(v0),fabsq(vf)));Q a1=w>=v0?A:-A,a3=vf>=w?A:-A,t1=one?(Q)r.t1:fabsq(w-v0)/A,t3=one?(Q)r.t3:fabsq(w-vf)/A,t2=one?(Q)r.t2:T-t1-t3;
 Q x=v0*t1+a1*t1*t1/2,u=v0+a1*t1;x+=u*t2+u*t3+a3*t3*t3/2;u+=a3*t3;Q d=(Q)t.p-c.p,tp=one?fminq(16*s,8*(Q)l.v_max)*0x1p-53Q*T:0x1p-53Q*(2*fabsq(w-v0)+fabsq(v0)+fabsq(vf))*T,tv=4*0x1p-53Q*s;
 return{(double)(tv>0?fabsq(u-vf)/tv:0),(double)(tp>0?fabsq(x-d)/tp:fabsq(x-d)>0?1e9Q:0),one&&fabsq(t1+t2+t3-T)>2*0x1p-53Q*T?1.:0.,(double)(fabsq(w)/l.v_max-1),(double)(fminq(t1,fminq(t2,t3))<0?-fminq(t1,fminq(t2,t3)):0)};}
const char*fault(const Miss&m){return m.back>0?"NEGATIVE-PHASE":m.over>0?"OVER-LIMIT":m.a>1e-25?"PHASES-DO-NOT-ADD-UP":!(m.v<=1)?"END-SPEED":!(m.p<=1)?"END-POSITION":nullptr;}
const char*label;long shown[40][12];int KEEP;
bool keep(int kind,const char*f){int h=0;for(const char*c=f;*c;c++)h=(h*7+*c)%12;return shown[kind][h]++<KEEP;}
const char*slow(double T,double R){return !(T<=R*(1+1e-12))?"NOT-THE-LEAST-TIME":nullptr;}
void req(const motion_state&c,const motion_state&t,const motion_limits&l){printf(" %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g",c.p,c.v,c.a,t.p,t.v,t.a,l.v_max,l.a_max,l.j_max);}
void row(const Row&r){printf(" %.17g %.17g %.17g %.17g %.17g",r.p,r.z,r.h,r.k,r.c);}

typedef uint32_t(*J1)(const motion_input*,const motion_trajectory*);typedef uint32_t(*J2)(const motion_input*,const Ramps*);typedef uint32_t(*J3)(const motion_joint*,size_t,const Move*,size_t);typedef uint32_t(*J4)(const motion_joint*,size_t,const Ramps*,size_t);
#include <map>
#include <string>
std::string clauses(uint32_t w){if(w>512)w-=512;if(w>=256)return w==256?"input refused":"exact path";std::string s;const char*n[]={"lasts","joins","lands","keeps"};for(int i=0;i<4;i++)if(w>>i&1)s+=(s.empty()?"":"+")+std::string(n[i]);return s.empty()?"none":s;}
int cases(void*f){J1 j1=(J1)dlsym(f,"fast_judge");J2 j2=(J2)dlsym(f,"fast_judge_plain");J3 j3=(J3)dlsym(f,"fast_judge_group");J4 j4=(J4)dlsym(f,"fast_judge_plain_group");
 std::map<std::string,std::map<std::string,int>> sum,silly;char*line=nullptr;size_t cap=0;int missed=0,badright=0,other=0;bool declined=false;Move om[7]{};Ramps orr[7]{};motion_trajectory ot{};Ramps op1{};bool h1=0,h2=0;int hn=0,hp=0;std::vector<motion_joint> hq;
 auto note=[&](const char*n,uint32_t w){silly[n][clauses(w)]++;if(w==0)missed++;};
 while(getline(&line,&cap,stdin)>0){if(*line=='#'||*line=='\n'){fputs(line,stdout);continue;}
  std::string l=line,head=l.substr(0,l.find(" request"));if(head.size()>1&&head.substr(head.size()-1)=="|")head=head.substr(0,head.size()-2);
  std::vector<std::vector<double>> R,W;size_t at=0;while(at!=std::string::npos){size_t e=l.find(" | ",at);std::string part=l.substr(at,e==std::string::npos?e:e-at);size_t q=part.find("request "),w=part.find("wrong ");auto nums=[](const char*p){std::vector<double>x;char*e;for(;;){double y=strtod(p,&e);if(e==p)break;x.push_back(y);p=e;}return x;};
   if(q!=std::string::npos)R.push_back(nums(part.c_str()+q+8));else if(w!=std::string::npos)W.push_back(nums(part.c_str()+w+6));at=e==std::string::npos?e:e+3;}
  std::string kind=l.substr(0,l.find(' ')),lab=l.substr(kind.size()+1);lab=lab.substr(lab.find(' ')+1);lab=lab.substr(0,lab.find(' '));int n=R.size();
  std::vector<motion_joint> q(n);for(int i=0;i<n;i++){auto&x=R[i];q[i]={};q[i].current={x[0],x[1],x[2]};q[i].target={x[3],x[4],x[5]};q[i].limits.v_max=x[6];q[i].limits.a_max=x[7];q[i].limits.j_max=x[8];}
  motion_input in{};in.current=q[0].current;in.target=q[0].target;in.limits=q[0].limits;uint32_t bad=0,good=0,err=0;const char*z=nullptr;bool today=false;
  {std::string t=l.substr(0,l.find(" | right"));while(!t.empty()&&(t.back()=='\n'||t.back()==' '))t.pop_back();fputs(t.c_str(),stdout);}
  auto moved=in;moved.target.p+=0.01*(moved.target.p>=moved.current.p?1:-1);
  if(kind=="ONE"){motion_trajectory x{},y{};err=r1(&in,&y);if(err){y={};if(po(&in,&y)==0)err=0,today=true;}x=y;x.flip=(uint32_t)W[0][1];memcpy(x.words+8,&W[0][2],40);bad=j1(&in,&x);good=j1(&in,&y);z=fault(judge(in,y));double T;du(&y,&T);printf(" | right %.17g %u",T,y.flip);{double d[13];memcpy(d,y.words,104);row({d[8],d[9],d[10],d[11],d[12]});}
   if(T>0){motion_trajectory o=y;for(int k=8;k<13;k++)o.words[k]=0;note("one: a time of 0",j1(&in,&o));note("one: the way ignored",j1(&moved,&y));if(h1)note("one: the old answer",j1(&in,&ot));o=y;{double d=NAN;memcpy(o.words+8,&d,8);}note("one: NaN",j1(&in,&o));motion_input s=in;s.limits.v_max*=.99;s.limits.a_max*=.97;if(double a,b;r1(&s,&o)==0&&!du(&o,&a)&&!du(&y,&b)&&a>b*(1+1e-12))note("one: a slower motion",j1(&in,&o));ot=y;h1=1;}}
  else if(kind=="PLAIN"){Ramps x{W[0][0],W[0][1],W[0][2],W[0][3],W[0][4]},y{};err=rp(&in,&y);bad=j2(&in,&x);good=j2(&in,&y);z=fault(judge(in.current,in.target,in.limits,y,true));printf(" | right %.17g %.17g %.17g %.17g %.17g",y.T,y.w,y.t1,y.t2,y.t3);
   if(y.T>0){Ramps o{};note("plain: a time of 0",j2(&in,&o));note("plain: the way ignored",j2(&moved,&y));if(h2)note("plain: the old answer",j2(&in,&op1));o=y;o.w=NAN;note("plain: NaN",j2(&in,&o));motion_input s=in;s.limits.v_max*=.99;s.limits.a_max*=.97;if(rp(&s,&o)==0&&o.T>y.T*(1+1e-12))note("plain: a slower motion",j2(&in,&o));op1=y;h2=1;}}
  else{auto m=q;for(auto&k:m)k.target.p+=0.01*(k.target.p>=k.current.p?1:-1);auto sl=q;for(auto&k:sl)k.limits.v_max*=.99,k.limits.a_max*=.97;
   if(kind=="GROUP"){Move x[7]{},y[7]{},o[7]{};for(int i=0;i<n;i++){auto&w=W[i];x[i].T=w[0];x[i].cap=w[1];x[i].M=w[2];x[i].apart=(uint32_t)w[3];x[i].kinds=(uint32_t)w[4];x[i].low={w[5],w[6],w[7],w[8],w[9]};x[i].high={w[10],w[11],w[12],w[13],w[14]};}
    err=rg(q.data(),n,y,n);bad=j3(q.data(),n,x,n);declined=bad>=512;bad&=511;good=j3(q.data(),n,y,n);for(int i=0;i<n&&!z;i++)z=fault(judge(q[i],y[i]));for(int i=0;i<n;i++){auto&a=y[i];printf(" | right %.17g %.17g %.17g %u %u",a.T,a.cap,a.M,a.apart,a.kinds);row(a.low);row(a.high);}
    note("group: a time of 0",j3(q.data(),n,o,n));note("group: the way ignored",j3(m.data(),n,y,n));if(hn==n){uint32_t w=j3(q.data(),n,om,n);if(w==0)fprintf(stderr,"OLD ANSWER ACCEPTED: %s | T old %.17g right %.17g | same request %d | row %.17g %.17g %.17g\n",head.substr(0,60).c_str(),om[0].T,y[0].T,(int)(hq.size()==(size_t)n&&!memcmp(hq.data(),q.data(),n*sizeof q[0])),om[0].high.p,om[0].high.z,om[0].high.c);if(!(hq.size()==(size_t)n&&!memcmp(hq.data(),q.data(),n*sizeof q[0])))note("group: the old answer",w);}hq=q;memcpy(o,y,sizeof o);for(auto&k:o)k.cap=1e9,k.M=k.M>.5?k.M-.01:k.M+.01,k.kinds=k.kinds==2?0:k.kinds;{uint32_t w=j3(q.data(),n,o,n);const char*f=nullptr;for(int i=0;i<n&&!f;i++)f=fault(judge(q[i],o[i]));if(w==0){fprintf(stderr,"HUGE ACCEPTED: %s | judge: %s",head.substr(0,90).c_str(),f?f:"right");for(int i=0;i<n;i++)fprintf(stderr," | M %.17g was %.17g apart %u kinds %u low %.17g %.17g %.17g %.17g %.17g high %.17g %.17g %.17g %.17g %.17g",o[i].M,y[i].M,o[i].apart,o[i].kinds,o[i].low.p,o[i].low.h,o[i].low.c,o[i].low.z,o[i].low.k,o[i].high.p,o[i].high.h,o[i].high.c,o[i].high.z,o[i].high.k);fputs("\n",stderr);}if(w||f)note("group: a huge claimed acceleration",w);}memcpy(o,y,sizeof o);o[n-1].M=NAN;note("group: NaN",j3(q.data(),n,o,n));if(rg(sl.data(),n,o,n)==0&&o[0].T>y[0].T*(1+1e-12))note("group: a slower motion",j3(q.data(),n,o,n));memcpy(om,y,sizeof om);hn=n;}
   else{Ramps x[7]{},y[7]{},o[7]{};for(int i=0;i<n;i++)x[i]={W[i][0],W[i][1],W[i][2],W[i][3],W[i][4]};err=rq(q.data(),n,y,n);bad=j4(q.data(),n,x,n);good=j4(q.data(),n,y,n);for(int i=0;i<n&&!z;i++)z=fault(judge(q[i].current,q[i].target,q[i].limits,y[i],false));for(int i=0;i<n;i++)printf(" | right %.17g %.17g %.17g %.17g %.17g",y[i].T,y[i].w,y[i].t1,y[i].t2,y[i].t3);
    note("plain group: a time of 0",j4(q.data(),n,o,n));note("plain group: the way ignored",j4(m.data(),n,y,n));if(hp==n)note("plain group: the old answer",j4(q.data(),n,orr,n));memcpy(o,y,sizeof o);o[n-1].w=NAN;note("plain group: NaN",j4(q.data(),n,o,n));if(rq(sl.data(),n,o,n)==0&&o[0].T>y[0].T*(1+1e-12))note("plain group: a slower motion",j4(q.data(),n,o,n));memcpy(orr,y,sizeof orr);hp=n;}}
  puts("");uint32_t want=lab=="END-POSITION"?4:lab=="END-SPEED"?2:lab=="NEGATIVE-PHASE"||lab=="OVER-LIMIT"?8:1;
  std::string res=bad==0?"MISSED":bad>=256?clauses(bad):bad&want?"refused by the clause meant ("+clauses(bad)+")":"refused by ANOTHER clause ("+clauses(bad)+")";if(bad==0)missed++;else if(bad>=256||!(bad&want))other++;
  if(declined&&l.find("; exact path]")!=std::string::npos){sum[kind+" "+lab][res+" (the planner has no answer)"]++;declined=false;hn=0;continue;}declined=false;
  if(err||(good&&!today)||z){badright++;fprintf(stderr,"NOT ACCEPTED %s\n",l.substr(0,600).c_str());res+=" BUT the right answer: "+std::string(err?why_name[err]:good?clauses(good):z);}
  sum[kind+" "+lab][res]++;}
 for(auto&a:sum)for(auto&b:a.second)fprintf(stderr,"%-34s %3d %s\n",a.first.c_str(),b.second,b.first.c_str());for(auto&a:silly)for(auto&b:a.second)fprintf(stderr,"%-36s %3d %s\n",a.first.c_str(),b.second,b.first.c_str());
 fprintf(stderr,"missed %d, refused by another clause %d, right answer not accepted %d\n",missed,other,badright);return missed||other||badright;}
int main(int c,char**v){label=v[1];g.seed(atoll(v[2]));long N=atol(v[3]);KEEP=atoi(v[4]);void*o=dlopen("./today.so",RTLD_NOW),*f=dlopen(getenv("LIB")?getenv("LIB"):getenv("FILE")?"./fast.so":"./right.so",RTLD_NOW),*so=c>5?dlopen(v[5],RTLD_NOW):nullptr;if(c>5&&!so){puts(dlerror());return 2;}
#define S(x,n) x=(decltype(x))dlsym(o,n)
 S(po,"motion_plan");S(du,"motion_duration");S(sa,"motion_sample");S(pj,"motion_plan_joints");S(md,"motion_moves_duration");S(ms,"motion_move_sample");
 r1=(F1)dlsym(f,"fast_plan");rp=(FP)dlsym(f,"fast_plain");rg=(FG)dlsym(f,"fast_group");rq=(FQ)dlsym(f,"fast_plain_group");
 if(so){o1=(F1)dlsym(so,"fast_plan");op=(FP)dlsym(so,"fast_plain");og=(FG)dlsym(so,"fast_group");oq=(FQ)dlsym(so,"fast_plain_group");}
 else{o1=[](const motion_input*i,motion_trajectory*t){return (uint32_t)plan_one(i,t);};
#ifdef GROUP
 og=[](const motion_joint*q,size_t n,Move*m,size_t){return (uint32_t)plan_group(q,n,m);};
#endif
#ifdef PLAIN
 op=[](const motion_input*i,Ramps*r){return (uint32_t)plan_plain(i,r);};
#ifdef PLAINGROUP
 oq=[](const motion_joint*q,size_t n,Ramps*m,size_t){return (uint32_t)plan_plain_group(q,n,m);};
#endif
#endif
 }
 if(getenv("FILE")){if(!f){puts(dlerror());return 2;}return cases(f);}
 const char*kinds=getenv("KINDS");auto on=[&](int s){return !kinds||strchr(kinds,'0'+s);};
 for(int s=0;s<9;s++)if(!getenv("ONLY")&&on(s))for(long k=0;k<N;k++){motion_input i=one(s);
  if(o1){motion_trajectory x{},y{};double T=0,R=0;if(o1(&i,&x)==0){uint32_t e=r1(&i,&y);if(e){motion_trajectory z{};uint32_t w=po(&i,&z);if(!w)y=z;else y.row=0;}const char*z=nullptr;if(y.row==0)z="ANSWERED-BUT-HAS-NO-MOTION";else{z=fault(judge(i,x));du(&x,&T);du(&y,&R);if(!z)z=slow(T,R);}
    if(z&&keep(0,z)){Miss m=judge(i,x);double a[13],b[13];memcpy(a,x.words,104);memcpy(b,y.words,104);printf("ONE %s %s [%s; end v %.3g p %.3g of the allowed] request",label,z,names[s],m.v,m.p);req(i.current,i.target,i.limits);printf(" | wrong %.17g %u",T,x.flip);row({a[8],a[9],a[10],a[11],a[12]});printf(" | right %.17g %u",R,y.flip);row({b[8],b[9],b[10],b[11],b[12]});puts("");}}}
  if(op&&s!=3&&s!=8){motion_input p=one(s==6?0:s);p.limits.j_max=INFINITY;p.current.a=p.target.a=0;if(s==6){motion_trajectory t;double T;motion_state e;if(po(&p,&t)||du(&t,&T)||sa(&t,draw(0,1)*T,&e))continue;p.current=e;p.current.a=0;}
    Ramps x{},y{};if(op(&p,&x)==0&&rp(&p,&y)==0){Miss m=judge(p.current,p.target,p.limits,x,true);const char*z=fault(m);if(!z)z=slow(x.T,y.T);if(z&&keep(1,z)){printf("PLAIN %s %s [%s; end v %.3g p %.3g of the allowed] request",label,z,names[s],m.v,m.p);req(p.current,p.target,p.limits);printf(" | wrong %.17g %.17g %.17g %.17g %.17g | right %.17g %.17g %.17g %.17g %.17g\n",x.T,x.w,x.t1,x.t2,x.t3,y.T,y.w,y.t1,y.t2,y.t3);}}}
 }
 for(int s=0;s<7;s++)if(on(s))for(int n:{2,7})for(int plain=0;plain<2;plain++)if((!getenv("ONLY")||atoi(getenv("ONLY"))==plain)&&(plain?!!oq&&s!=3:!!og))for(long k=0;k<N/6;k++){motion_joint q[7]{};for(int i=0;i<n;i++){motion_input z=one(s==6?0:s==5&&i==0?0:s,false);q[i].mode=0;q[i].current=z.current;q[i].target=z.target;q[i].limits=z.limits;if(plain){q[i].limits.j_max=INFINITY;q[i].current.a=0;}}
   if(s==6){motion_move m[7];motion_span sp;if(pj(q,n,nullptr,m,n,nullptr,nullptr)||md(m,n,&sp))continue;double at=draw(0,1)*sp.last;for(int i=0;i<n;i++){ms(&m[i],at,&q[i].current);if(plain)q[i].current.a=0;}}
   Move x[7]{},y[7]{};Ramps X[7]{},Y[7]{};if(plain?oq(q,n,X,n):og(q,n,x,n))continue;if(plain?rq(q,n,Y,n):rg(q,n,y,n))continue;double T=plain?X[0].T:x[0].T,R=plain?Y[0].T:y[0].T;const char*z=nullptr;Miss m{},w{};int who=0;
   for(int i=0;i<n&&!z;i++){m=plain?judge(q[i].current,q[i].target,q[i].limits,X[i],false):judge(q[i],x[i]);z=fault(m);who=i;}if(!z){z=slow(T,R);who=-1;}
   if(z&&keep(2+plain,z)){printf("%s %s %s [%s; %d joints, joint %d; end v %.3g p %.3g of the allowed]",plain?"PLAINGROUP":"GROUP",label,z,names[s],n,who,m.v,m.p);for(int i=0;i<n;i++){printf(" | request");req(q[i].current,q[i].target,q[i].limits);}
    for(int r=0;r<2;r++)for(int i=0;i<n;i++){printf(r?" | right":" | wrong");if(plain){auto&a=r?Y[i]:X[i];printf(" %.17g %.17g %.17g %.17g %.17g",a.T,a.w,a.t1,a.t2,a.t3);}else{auto&a=r?y[i]:x[i];printf(" %.17g %.17g %.17g %u %u",a.T,a.cap,a.M,a.apart,a.kinds);row(a.low);row(a.high);}}puts("");}}
 const char*what[]={"ONE","PLAIN","GROUP","PLAINGROUP"};for(int k=0;k<4;k++){long t=0;for(long x:shown[k])t+=x;fprintf(stderr,"%s %s: %ld wrong\n",label,what[k],t);}
}
