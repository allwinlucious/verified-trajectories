// The C++ prototype behind functions, compiled once for every x86-64 (T=_a) and once for the processors that Rattle needs (T=_b).
#include "plain.hpp"
#define J2(a,b) a##b
#define J(a,b) J2(a,b)
extern "C" int J(one,T)(const motion_input*i,motion_trajectory*o){return plan_one(i,o);}
extern "C" int J(plain,T)(const motion_input*i,Ramps*o){return plan_plain(i,o);}
extern "C" int J(group,T)(const motion_joint*q,int n,Move*o){return plan_group(q,n,o);}
extern "C" int J(pgroup,T)(const motion_joint*q,int n,Ramps*o){return plan_plain_group(q,n,o);}
