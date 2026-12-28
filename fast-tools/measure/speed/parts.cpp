#include <algorithm>
#include <cstdio>
#include <ctime>
#include <random>
#include <vector>
#include "plain.hpp"
static double now(){timespec t;clock_gettime(CLOCK_MONOTONIC_RAW,&t);return 1e9*t.tv_sec+t.tv_nsec;}
template<class F> double each(size_t n,F f){std::vector<double> r;for(int k=0;k<9;k++){double t=now();for(size_t i=0;i<n;i++)f(i);r.push_back((now()-t)/n);}std::sort(r.begin(),r.end());return r[4];}
int main(){std::mt19937_64 g(1);auto draw=[&](double a,double b){return a+(b-a)*((g()>>11)*0x1p-53);};std::vector<motion_input> in;
 while(in.size()<14000){motion_input q{};q.limits.v_max=draw(.5,3);q.limits.a_max=draw(1,10);q.limits.j_max=draw(10,100);q.current.p=draw(-3,3);q.target.p=draw(-3,3);q.current.v=draw(-.8,.8)*q.limits.v_max;q.current.a=draw(-.8,.8)*q.limits.a_max;q.target.v=draw(-.8,.8)*q.limits.v_max;Joint j;Found f;if(prepare(0,q.current,q.target,q.limits,j)||first(j,f))continue;in.push_back(q);}
 size_t n=in.size();std::vector<Joint> J(n);std::vector<Found> F(n);std::vector<motion_joint> Q(n);for(size_t i=0;i<n;i++){prepare(0,in[i].current,in[i].target,in[i].limits,J[i]);first(J[i],F[i]);Q[i].mode=0;Q[i].control=0;Q[i].current=in[i].current;Q[i].target=in[i].target;Q[i].limits=in[i].limits;}
 auto keep=[](auto&x){__asm__ volatile(""::"r"(&x):"memory");};
 printf("one joint: all %.0f; read and round free %.0f, guess %.0f, solve with certificate of the time %.0f, check of the end %.0f ns\n",each(n,[&](size_t i){motion_trajectory t;plan_one(&in[i],&t);keep(t);}),each(n,[&](size_t i){Joint j;prepare(0,in[i].current,in[i].target,in[i].limits,j);keep(j);}),each(n,[&](size_t i){Found f;first<true>(J[i],f);keep(f);}),each(n,[&](size_t i){Found f;first(J[i],f);keep(f);}),each(n,[&](size_t i){bool b=right(J[i],F[i]);keep(b);}));
 printf("seven joints: all %.0f ns\n",each(n/7,[&](size_t i){Move m[7];plan_group(&Q[7*i],7,m);keep(m);}));}
