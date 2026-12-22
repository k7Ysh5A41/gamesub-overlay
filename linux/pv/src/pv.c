// SPDX-License-Identifier: GPL-3.0-only
// Linux PV GameSub bridge. The audio callback borrows read-only samples.
// AF_UNIX SOCK_SEQPACKET keeps audio and display control packets separate.
#define _GNU_SOURCE
#include "pengvin_mod.h"
#include <sys/socket.h>
#include <sys/mman.h>
#include <sys/wait.h>
#include <sys/stat.h>
#include <unistd.h>
#include <fcntl.h>
#include <errno.h>
#include <signal.h>
#include <stdlib.h>
#include <spawn.h>
#include <stdio.h>
#include <stdatomic.h>
#include <time.h>
#include <string.h>
#include <math.h>
#include <limits.h>
#define BYTES (2560u*1440u*4u)
#define FLAGS (MSG_DONTWAIT|MSG_NOSIGNAL)
static pengvin_audio_api_t apu;
static uint64_t token;
static _Atomic int peer=-1;
static _Atomic uint32_t missed;
static pid_t pid=-1;
static void *pix;
struct frame { uint32_t w,h,x,y,tw,th,fit; };
static struct frame img;
static uint32_t canvas,lastw,lasth;
static int pending,ack,visible;
static uint32_t submitted,draws,rejected;
static uint64_t report_at;
static uint64_t clockus(void){
 struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);
 return (uint64_t)t.tv_sec*1000000+t.tv_nsec/1000;
}
static void receive(uintptr_t u,uint32_t stream,uint16_t ch,float *s,size_t frames){
 (void)u;
 int fd=atomic_load_explicit(&peer,memory_order_relaxed);
 // PV forwards command.id.stream and decoded frame count, despite the
 // older C header labels. The Opus decoder is 48 kHz mono or stereo.
 if(fd<0||!s||ch<1||ch>2||!frames||frames>5760)return;
 size_t n=frames*ch;
 uint64_t tick=clockus();
 while(n){
  size_t count=n<4096?n:4096/ch*ch;
  struct {uint32_t code,stream,channels,dropped;uint64_t pts;} h={
   'P',stream,ch,atomic_load_explicit(&missed,memory_order_relaxed),tick};
  struct iovec v[2]={{&h,sizeof h},{s,count*4}};
  struct msghdr msg={.msg_iov=v,.msg_iovlen=2};
  if(sendmsg(fd,&msg,FLAGS)<0){atomic_fetch_add_explicit(&missed,1,memory_order_relaxed);break;}
  s+=count;n-=count;
 }
}
static void destroy(const pengvin_overlay_t*o){
 if(canvas)o->canvas_destroy(o->ctx,canvas);
 canvas=0;visible=0;
}
static void overlay(uintptr_t u,const pengvin_overlay_t*o){
 (void)u;
 int fd=atomic_load(&peer);
 if(fd<0||!o||o->size<offsetof(pengvin_overlay_t,image_add)||!o->canvas_create||
    !o->canvas_update||!o->canvas_draw||!o->canvas_destroy||
    !(o->width>=1&&o->width<65536&&o->height>=1&&o->height<65536))return;
 uint64_t now=clockus();
 if(now>=report_at){
  uint32_t stats[5]={'D',submitted,draws,rejected,atomic_load(&missed)};
  if(send(fd,stats,sizeof stats,FLAGS)>0)report_at=now+500000;
 }
 uint32_t w=o->width,h=o->height;
 if(lastw!=w||lasth!=h){
  uint32_t size[3]={'V',w,h};
  if(send(fd,size,sizeof size,FLAGS)>0){lastw=w;lasth=h;}
 }
 if(!ack&&!pending){
  struct frame next={0};
  ssize_t r=recv(fd,&next,sizeof next,MSG_DONTWAIT|MSG_TRUNC);
  if(!r||(r<0&&errno!=EAGAIN&&errno!=EWOULDBLOCK&&errno!=EINTR)){if(canvas)destroy(o);return;}
  if(r>0){
   ack=1;
   if(r==sizeof next&&next.w&&next.h&&next.tw<=2560&&next.th<=1440&&
      next.w<=next.tw&&next.h<=next.th&&next.x<=next.tw-next.w&&next.y<=next.th-next.h){
    if(next.w!=img.w||next.h!=img.h)destroy(o);
    img=next;pending=1;
   }else destroy(o);
  }
 }
 if(pending){
  if(!canvas)canvas=o->canvas_create(o->ctx,img.w,img.h);
  if(canvas&&o->canvas_update(o->ctx,canvas,pix,img.w*img.h*4,img.w*4)){visible=1;submitted++;}
  else {rejected++;destroy(o);}
  pending=0;
 }
 if(ack&&send(fd,"K",1,FLAGS)==1)ack=0;
 if(visible&&canvas){
  float sx=o->width/img.tw,sy=o->height/img.th;
  if(img.fit)sx=sy=fminf(sx,sy);
  float x=(o->width-img.tw*sx)*.5f+img.x*sx,y=(o->height-img.th*sy)*.5f+img.y*sy;
  if(!o->canvas_draw(o->ctx,canvas,x,y,img.w*sx,img.h*sy,1,1,1,1)){rejected++;destroy(o);}else draws++;
 }
}
static void shutdown_mod(uintptr_t u){
 (void)u;
 int fd=atomic_exchange(&peer,-1);
 if(token){apu.unregister_apu_tap(apu.ctx,token);token=0;}
 if(fd>=0){shutdown(fd,SHUT_RDWR);close(fd);}
 if(pid>0){
  for(int i=0;i<110;i++){
   pid_t done=waitpid(pid,NULL,WNOHANG);
   if(done==pid||(done<0&&errno==ECHILD)){pid=-1;break;}
   if(i==85)kill(-pid,SIGTERM);
   usleep(20000);
  }
  if(pid>0){kill(-pid,SIGKILL);waitpid(pid,NULL,0);pid=-1;}
 }
 if(pix&&pix!=MAP_FAILED)munmap(pix,BYTES);
 pix=NULL;
}
static int start(void){
 const char *home=getenv("HOME");
 if(!home||*home!='/')return 0;
 char python[PATH_MAX],script[PATH_MAX];
 const char *base="/.local/share/PengVIn/GameSub/program";
 if(snprintf(python,sizeof python,"%s%s/python/bin/python3.12",home,base)>=(int)sizeof python||
    snprintf(script,sizeof script,"%s%s/tools/bridge.py",home,base)>=(int)sizeof script)return 0;
 if(access(python,X_OK)||access(script,R_OK))return 0;
 int f[2],sh=-1,child=-1,mem=-1,ok=0;
 if(socketpair(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC,0,f))return 0;
 // The kernel caps this request. The callback is always nonblocking.
 int cap=2*1024*1024;
 setsockopt(f[0],SOL_SOCKET,SO_SNDBUF,&cap,sizeof cap);
 sh=memfd_create("pv-gamesub-hud",MFD_CLOEXEC|MFD_ALLOW_SEALING);
 if(sh<0||ftruncate(sh,BYTES)||fcntl(sh,F_ADD_SEALS,F_SEAL_SHRINK|F_SEAL_GROW|F_SEAL_SEAL))goto done;
 pix=mmap(NULL,BYTES,PROT_READ,MAP_SHARED,sh,0);
 if(pix==MAP_FAILED)goto done;
 child=fcntl(f[1],F_DUPFD_CLOEXEC,10);mem=fcntl(sh,F_DUPFD_CLOEXEC,10);
 if(child<0||mem<0)goto done;
 posix_spawn_file_actions_t fa;posix_spawnattr_t at;
 if(posix_spawn_file_actions_init(&fa))goto done;
 if(posix_spawnattr_init(&at)){posix_spawn_file_actions_destroy(&fa);goto done;}
 char *args[]={python,"-I","-B","-u",script,NULL};
 char envhome[PATH_MAX+6];snprintf(envhome,sizeof envhome,"HOME=%s",home);
 char *env[]={envhome,"LANG=C.UTF-8","PATH=/usr/bin:/bin","QT_QPA_PLATFORM=offscreen",
  "QT_QUICK_BACKEND=software","QSG_RENDER_LOOP=basic","OPENBLAS_NUM_THREADS=1","OMP_NUM_THREADS=1",NULL};
 sigset_t empty;sigemptyset(&empty);
 int err=posix_spawn_file_actions_adddup2(&fa,child,3)||
   posix_spawn_file_actions_adddup2(&fa,mem,4)||
   posix_spawn_file_actions_addclosefrom_np(&fa,5)||
   posix_spawnattr_setflags(&at,POSIX_SPAWN_SETPGROUP|POSIX_SPAWN_SETSIGMASK)||
   posix_spawnattr_setpgroup(&at,0)||posix_spawnattr_setsigmask(&at,&empty);
 if(!err&&!posix_spawn(&pid,python,&fa,&at,args,env)){
  atomic_store(&peer,f[0]);ok=1;
 }
 posix_spawn_file_actions_destroy(&fa);posix_spawnattr_destroy(&at);
done:
 if(sh>=0)close(sh);
 if(child>=0)close(child);
 if(mem>=0)close(mem);
 close(f[1]);
 if(!ok)close(f[0]);
 return ok;
}
__attribute__((visibility("default")))
bool pengvin_mod_entry(const pengvin_host_api_t *h,pengvin_mod_callbacks_t *cb){
 if(!h||!cb||h->abi_version!=1)return false;
 if(h->size<offsetof(pengvin_host_api_t,audio)+sizeof h->audio||
    !h->audio.register_apu_tap||!h->audio.unregister_apu_tap){
  if(h->size>=offsetof(pengvin_host_api_t,audio)&&h->log)
   h->log(h->ctx,PENGVIN_LOG_ERROR,PENGVIN_UTF8_LIT("GameSub: PV lacks the APU PCM tap API"));
  return false;
 }
 report_at=submitted=draws=rejected=0;apu=h->audio;canvas=lastw=lasth=pending=visible=ack=0;missed=0;
 if(!start()){
  shutdown_mod(0);
  if(h->log)h->log(h->ctx,PENGVIN_LOG_ERROR,PENGVIN_UTF8_LIT("GameSub: could not start local runtime; reinstall GameSub"));
  return false;
 }
 token=apu.register_apu_tap(apu.ctx,receive,0);
 if(!token){shutdown_mod(0);if(h->log)h->log(h->ctx,PENGVIN_LOG_ERROR,PENGVIN_UTF8_LIT("GameSub: PV refused APU tap"));return false;}
 *cb=(pengvin_mod_callbacks_t){.size=sizeof *cb,.overlay=overlay,.shutdown=shutdown_mod};
 if(h->log)h->log(h->ctx,PENGVIN_LOG_INFO,PENGVIN_UTF8_LIT("PV GameSub 1.1.4: PV playback / APU + canvas"));
 return true;
}
