// or < requests (p v a pf vf af V A J T): the least share of the row with which a motion shorter than T by more than the tolerance ends; two-peak motions, furthest and nearest, in 113 bits
#include <quadmath.h>
#include <cstdio>
#include <cmath>
#include <vector>
#include <algorithm>
#include <iostream>
#include <string>
typedef __float128 Q;
struct R{Q p,z,h,k,c;};
Q end(Q u,Q b,Q j,const R&r,Q f,int s,Q&way,Q&top){Q x=0,V=u,A=b;top=0;auto go=[&](Q t,Q J){if(J!=0){Q z=-A/J;if(z>0&&z<t)top=fmaxq(top,fabsq(V+A*z/2));}x+=V*t+A*t*t/2+J*t*t*t/6;V+=A*t+J*t*t/2;A+=J*t;top=fmaxq(top,fabsq(V));};
 go((r.p-s*b)/j,s*j);go(r.h/j,0);if(r.c>0){go(r.p/j,-s*j);go(r.c/j,0);go(r.z/j,-s*j);}else go((r.p+r.z)/j,-s*j);go(r.k/j,0);go((r.z+s*f)/j,s*j);way=x;return V;}
// the furthest motion of time T in direction s to the speed w, within the speed limit by a cruise
bool far(Q u,Q b,Q w,Q f,Q a,Q j,Q v,Q T,int s,Q&way){Q b1=s*b,f1=s*f,S=T*j+b1-f1;auto half=[&](Q t,Q&p,Q&h){if(t<=2*a)p=t/2,h=0;else p=a,h=t-2*a;};
 // units j=1: speed after first half m=U+ p(p+h) - b²/2 ; after: m - z(z+k) + f²/2 = W
 Q U=s*u*j,W=s*w*j,g=W-U+(b1*b1-f1*f1)/2;auto G=[&](Q t){Q p,h;half(t,p,h);return p*(p>0||h>0?(p+h):fabsq(p)*0+p);};
 // p may be below 0 where both b and f are: first in [2b1, S+2f1]
 Q lo=2*b1,hi=S+2*f1;if(lo>hi)return false;auto F=[&](Q t){Q p,h,z,k;half(t,p,h);half(S-t,z,k);return p*(p+h)-z*(z+k)-g;};if(F(lo)>0||F(hi)<0)return false;
 // F is monotone for S>=0
 for(int i=0;i<130;i++){Q m=(lo+hi)/2;if(F(m)<0)lo=m;else hi=m;}Q t=(lo+hi)/2;R r;half(t,r.p,r.h);half(S-t,r.z,r.k);r.c=0;
 Q m=U-b1*b1/2+r.p*(r.p+r.h),V=v*j;if(r.p>0&&r.z>0&&m>V){Q g1=V-U+b1*b1/2,g2=V-W+f1*f1/2;auto sd=[&](Q g,Q&p,Q&h){if(g<=a*a)p=sqrtq(g),h=0;else p=a,h=g/a-a;};sd(g1,r.p,r.h);sd(g2,r.z,r.k);r.c=S-2*r.p-2*r.z-r.h-r.k;if(r.c<0)return false;}
 Q top;end(u,b,j,r,f,s,way,top);return true;}
double share(const Q*q,Q T,double&at){Q size=fminq(q[6],fabsq(q[1])+fabsq(q[4])+(q[2]*q[2]+q[5]*q[5])/q[8])*0x1p-43Q,d=q[3]-q[0];double best=1e99;for(int e=-16;e<=16;e++){Q w=q[4]+e*size/16,hi,lo;if(fabsq(w)>q[6])continue;
  if(!far(q[1],q[2],w,q[5],q[7],q[8],q[6],T,1,hi)||!far(q[1],q[2],w,q[5],q[7],q[8],q[6],T,-1,lo))continue;Q miss=fmaxq(fmaxq(lo-d,d-hi),0)/(size*T);double x=std::max((double)miss,std::fabs(e/16.));if(x<best)best=x,at=e/16.;}return best;}
int main(){double x[10];while(std::cin>>x[0]){for(int i=1;i<10;i++)std::cin>>x[i];Q q[9];for(int i=0;i<9;i++)q[i]=x[i];Q T=x[9],r=fabsq(q[2]-q[5])/q[8],lim=T*(1-0x1p-38Q)-0x1p-40Q;std::vector<Q>t;for(int i=1;i<400;i++)t.push_back(lim*i/400);t.push_back(lim);for(double e=-17;e<0;e+=.125){Q z=powq(10,e);t.push_back(r*(1+z)+0);t.push_back(lim*(1-z));}
 // times of the motions with one peak
 for(int s:{1,-1})for(int e=-12;e<=12;e++){Q size=fminq(q[6],fabsq(q[1])+fabsq(q[4])+(q[2]*q[2]+q[5]*q[5])/q[8])*0x1p-43Q;Q b=s*q[2],f=s*q[5],g=s*(q[4]+e*size/16-q[1])*q[8]+(b*b+f*f)/2;if(g<0)continue;Q p=sqrtq(g),A=q[7];Q S=p<=A?2*p:g/A+A;for(Q o:{(Q)0,(Q)1e-15,(Q)1e-13,(Q)1e-11}){t.push_back((S-b-f)/q[8]*(1+o));if(b<0&&f<0)t.push_back((-S-b-f)/q[8]*(1+o));}}
 double best=1e99,bt=0,be=0;for(Q y:t)if(y>0&&y<=lim){double at,z=share(q,y,at);if(z<best)best=z,bt=(double)(y/T),be=at;}
 // refine: golden-ish local search around the best
 for(double w=1e-2;w>1e-18;w/=3)for(int k=-3;k<=3;k++){Q y=(Q)bt*T*(1+(Q)k*w/3);if(y>0&&y<=lim){double at,z=share(q,y,at);if(z<best)best=z,bt=(double)(y/T),be=at;}}
 printf("%.6g at %.17g of the time, speed %.3g\n",best,bt,be);}}
