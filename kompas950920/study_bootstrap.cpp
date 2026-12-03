#define _GNU_SOURCE
#include <dlfcn.h>
#include <pthread.h>
#include <unistd.h>
#include <fcntl.h>
#include <poll.h>
#include <sys/epoll.h>
#include <signal.h>
#include <time.h>
#include <cstdio>
#include <cstring>
#include <limits.h>

static pthread_t g_main;
static timespec g_start{},g_next{};
static bool g_enabled=false,g_done=false,g_busy=false;
static int g_attempts=0;
static void* g_writer=nullptr;
static int(*g_fn)(void)=nullptr;
static long long ms(const timespec&t){return (long long)t.tv_sec*1000LL+t.tv_nsec/1000000LL;}
static timespec nowts(){timespec t{};clock_gettime(CLOCK_MONOTONIC,&t);return t;}
static void logb(const char*s){int fd=open("/tmp/950920_bootstrap.log",O_WRONLY|O_CREAT|O_APPEND,0644);if(fd>=0){write(fd,s,strlen(s));write(fd,"\n",1);close(fd);}}

static void runmaybe(){
  if(!g_enabled||g_done||g_busy||!pthread_equal(pthread_self(),g_main))return;
  auto n=nowts();
  if(ms(n)-ms(g_start)<12000)return;
  if(g_attempts&&ms(n)<ms(g_next))return;
  g_busy=true;
  if(!g_writer){
    g_writer=dlopen("/tmp/950920_writer.so",RTLD_NOW|RTLD_GLOBAL);
    if(!g_writer){logb(dlerror());g_done=true;g_busy=false;return;}
    g_fn=(int(*)(void))dlsym(g_writer,"run_950920_writer");
    const char*e=dlerror();if(e||!g_fn){logb(e?e:"dlsym failed");g_done=true;g_busy=false;return;}
    logb("WRITER_LOADED");
  }
  int rc=g_fn();char b[128];snprintf(b,sizeof(b),"WRITER_RC=%d ATTEMPT=%d",rc,g_attempts);logb(b);
  if(rc==0){g_done=true;logb("WRITER_DONE");}
  else if(rc==1){g_done=true;logb("WRITER_FATAL");}
  else{
    ++g_attempts;
    if(g_attempts>=180){g_done=true;logb("WRITER_RETRY_LIMIT");}
    else{g_next=nowts();long long m=ms(g_next)+1500;g_next.tv_sec=m/1000;g_next.tv_nsec=(m%1000)*1000000LL;}
  }
  g_busy=false;
}
template<class F>static F nexts(const char*n){return reinterpret_cast<F>(dlsym(RTLD_NEXT,n));}
extern "C" int poll(struct pollfd*f,nfds_t n,int t){static auto real=nexts<int(*)(struct pollfd*,nfds_t,int)>("poll");runmaybe();return real?real(f,n,t):-1;}
extern "C" int ppoll(struct pollfd*f,nfds_t n,const struct timespec*t,const sigset_t*m){static auto real=nexts<int(*)(struct pollfd*,nfds_t,const struct timespec*,const sigset_t*)>("ppoll");runmaybe();return real?real(f,n,t,m):-1;}
extern "C" int epoll_wait(int e,struct epoll_event*v,int n,int t){static auto real=nexts<int(*)(int,struct epoll_event*,int,int)>("epoll_wait");runmaybe();return real?real(e,v,n,t):-1;}
extern "C" int epoll_pwait(int e,struct epoll_event*v,int n,int t,const sigset_t*m){static auto real=nexts<int(*)(int,struct epoll_event*,int,int,const sigset_t*)>("epoll_pwait");runmaybe();return real?real(e,v,n,t,m):-1;}
__attribute__((constructor))static void init(){
  char exe[PATH_MAX]={0};ssize_t n=readlink("/proc/self/exe",exe,sizeof(exe)-1);if(n>0)exe[n]=0;
  const char*b=strrchr(exe,'/');b=b?b+1:exe;
  if(strcmp(b,"kStudy")!=0)return;
  int fd=open("/tmp/950920_bootstrap_once.lock",O_WRONLY|O_CREAT|O_EXCL,0644);if(fd<0)return;close(fd);
  g_main=pthread_self();g_start=nowts();g_next=g_start;g_enabled=true;logb("BOOTSTRAP_STUDY_MAIN");
}
