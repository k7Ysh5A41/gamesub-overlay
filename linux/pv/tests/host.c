// Minimal test fixture for the public mod ABI. Run only in a test HOME.
#include "../src/pengvin_mod.h"
#include <assert.h>
#include <dlfcn.h>
#include <unistd.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
static pengvin_pcm_tap_fn tap;
static uint64_t reg(uintptr_t ctx,pengvin_pcm_tap_fn cb,uintptr_t user){tap=cb;return 9;}
static bool unreg(uintptr_t ctx,uint64_t handle){tap=NULL;return handle==9;}
static int draws,uploads;static uint32_t width,height;
static uint32_t create(uintptr_t ctx,uint32_t w,uint32_t h){assert(w&&h);width=w;height=h;return 1;}
static void destroy(uintptr_t ctx,uint32_t id){assert(id==1);}
static int32_t update(uintptr_t ctx,uint32_t id,const uint8_t*px,size_t n,uint32_t stride){
 assert(width<=2048&&height<=2048);assert(n==width*height*4 && stride==width*4);
 size_t solid=0;for(size_t i=3;i<n;i+=4)solid+=px[i]>100;
 if(solid>40&&uploads++<6){
 char file[100];sprintf(file,"frame%d-%ux%u.rgba",uploads,width,height);
 FILE*f=fopen(file,"wb");assert(f);fwrite(px,1,n,f);fclose(f);fprintf(stderr,"%s pixels=%zu\n",file,solid);}
 return 1;
}
static int32_t draw(uintptr_t ctx,uint32_t id,float x,float y,float w,float h,float r,float g,float b,float a){
 assert(id==1&&x>=0&&y>=0&&x+w<=2560.1f&&y+h<=1440.1f);++draws;return 1;}
int main(int argc,char**argv){
 assert(argc>=3);
 void*mod=dlopen(argv[1],RTLD_NOW);if(!mod){puts(dlerror());return 1;}
 bool (*entry)(const pengvin_host_api_t*,pengvin_mod_callbacks_t*)=dlsym(mod,"pengvin_mod_entry");assert(entry);
 pengvin_host_api_t host={.size=sizeof host,.abi_version=1,.audio={.register_apu_tap=reg,.unregister_apu_tap=unreg}};
 pengvin_mod_callbacks_t cb={0};
 pengvin_overlay_t ov={.size=sizeof ov,.width=2560,.height=1440,.canvas_create=create,.canvas_destroy=destroy,.canvas_update=update,.canvas_draw=draw};
 assert(entry(&host,&cb)&&tap);
 FILE*input=fopen(argv[2],"rb");assert(input);
 // Actual PV callback ABI: stream ID, channels, PCM, frame count.
 // Feed two simultaneous decoder workers with distinct packet sizes.
 float lr[1920],mono[960],saved[1920];
 int voices=argc>3?2:1;
 for(int i=0;i<960;i++)mono[i]=0.015f*((i%12)-6);
 unsigned long long n=0;
 while(fread(lr,4,1920,input)==1920){
 memcpy(saved,lr,sizeof lr);
 if(voices==2){tap(0,0,1,mono,480);tap(0,0,1,mono+480,480);}
 tap(0,7,2,lr,960);
 assert(!memcmp(saved,lr,sizeof lr));
 cb.overlay(0,&ov);
 if(++n%3==0)usleep(60000);
 }
 fclose(input);cb.shutdown(0);assert(!tap);dlclose(mod);
 printf("voices=%d, unchanged, draws=%d, uploads=%d\n",voices,draws,uploads);return draws&&uploads?0:1;
}
