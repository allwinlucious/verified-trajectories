#include <linux/perf_event.h>
#include <sys/syscall.h>
#include <sys/ioctl.h>
#include <unistd.h>
#include <cstdio>
#include <cstring>
#include <cerrno>
int main(){perf_event_attr a;memset(&a,0,sizeof a);a.type=PERF_TYPE_HARDWARE;a.size=sizeof a;a.config=PERF_COUNT_HW_INSTRUCTIONS;a.exclude_kernel=1;a.exclude_hv=1;int f=syscall(SYS_perf_event_open,&a,0,-1,-1,0);if(f<0){printf("no: %s\n",strerror(errno));return 1;}long long x=0;volatile double d=1;for(int i=0;i<1000;i++)d=d*1.1;read(f,&x,8);printf("instructions %lld\n",x);}
