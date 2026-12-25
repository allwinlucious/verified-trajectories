/* Finds places where the least time jumps, from plan alone: scan the displacement, split every interval whose ends differ in
   time by more than 1 %, down to neighbouring numbers. No formula of the solver is used. */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include "motion.h"
static motion_input in; static long asked;
static double T(double d){ in.target.p=d; motion_trajectory t; asked++; if(motion_plan(&in,&t)!=MOTION_OK) return -1; double s; if(motion_duration(&t,&s)!=MOTION_OK) return -1; return s; }
static unsigned long long s_=88172645463325252ull; static double rnd(void){ s_^=s_<<13; s_^=s_>>7; s_^=s_<<17; return (s_>>11)*0x1p-53; }
static double key2d(long long k){ union{long long i;double d;}u; u.i= k<0 ? (long long)(0x8000000000000000ull+(unsigned long long)(-k)) : k; return u.d; }
static long long d2key(double x){ union{double d;long long i;}u; u.d=x; return u.i<0 ? -(long long)((unsigned long long)u.i-0x8000000000000000ull) : u.i; }
static int found;
static void split(double x,double tx,double y,double ty,int depth){
  if(tx<0||ty<0) return; double m=fmin(tx,ty), M=fmax(tx,ty); if(M<=m*1.01||M-m<1e-7) return;
  if(d2key(y)-d2key(x)<=1){ if(fabs(x)<1e-9||fabs(y)<1e-9) return; found++; 
    printf("%.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g\n",x,y,tx,ty,in.current.v,in.current.a,in.target.v,in.target.a,in.limits.v_max,in.limits.a_max,in.limits.j_max); return; }
  double c = depth<40 && fabs(x)>0 && fabs(y)>0 && x*y>0 && y/x<4 && y/x>.25 ? x+(y-x)/2 : key2d(d2key(x)/2+d2key(y)/2);
  if(c<=x||c>=y) c=key2d(d2key(x)+(d2key(y)-d2key(x))/2);
  double tc=T(c); split(x,tx,c,tc,depth+1); split(c,tc,y,ty,depth+1); }
int main(int n,char**v){ int seed=atoi(v[1]), states=atoi(v[2]); for(int i=0;i<seed*1000+17;i++) rnd(); int ok=0,with=0;
  while(ok<states){ int small=rnd()<.6; double A=(double[]){.5,1,2,4}[(int)(rnd()*4)], V=(double[]){1,3,12,40}[(int)(rnd()*4)];
    in=(motion_input){0}; in.limits.v_max=V; in.limits.a_max=A; in.limits.j_max=small||rnd()<.5?1:5; in.control=MOTION_POSITION;
    double W=fmin(V,(double[]){.5,2,8}[(int)(rnd()*3)]);
#define Q(m) (small? floor((2*rnd()-1)*8+.5)/8*(m) : (2*rnd()-1)*(m))
    in.current.v=Q(W); in.target.v=rnd()<.15?in.current.v:Q(W); in.current.a=rnd()<.1?0:Q(A); in.target.a=rnd()<.1?0:rnd()<.12?in.current.a:rnd()<.1?-in.current.a:Q(A);
    if(T(1)<0) continue; ok++; found=0; double g[400]; int c=0;
    for(double x=600;x>1e-6;x/=1.2) g[c++]=-x; for(double x=1.0385e-6;x<600;x*=1.2) g[c++]=x;
    double t0=T(g[0]); for(int i=1;i<c;i++){ double t=T(g[i]); split(g[i-1],t0,g[i],t,0); t0=t; } with+=found>0; }
  fprintf(stderr,"states %d with a jump %d, plans %ld\n",ok,with,asked); }
