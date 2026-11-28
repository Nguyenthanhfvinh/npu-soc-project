#include "npu_hal.h"
#include <stdint.h>

/* Separate firmware: the qualified regression firmware stays unchanged. */
static volatile const uint64_t *const params=(const uint64_t *)0x80100000;
static const int8_t *const a=(const int8_t *)0x80101000;
static const int8_t *const b=(const int8_t *)0x80180000;
static int32_t output[5408] __attribute__((section(".noinit")));
static volatile uint64_t *const mail=(uint64_t *)0x807ff000;
static volatile uint64_t *const metrics=(uint64_t *)0x807cf000;
static void finish(uint64_t code){npu_hal_fence();mail[0]=code;for(;;)__asm__ volatile("wfi");}
void machine_trap(void){finish(0xbad00001);}
static uint64_t cycles(void){uint64_t v;npu_hal_fence();__asm__ volatile("rdcycle %0":"=r"(v)::"memory");return v;}
static uint64_t instructions(void){uint64_t v;__asm__ volatile("rdinstret %0":"=r"(v)::"memory");return v;}
int main(void){
 unsigned m=params[0],n=params[1],k=params[2],mode=params[3];
 if(!m||!n||!k||m>676||n>100||k>1352||m*n>5408||mode>1)finish(0xbad00002);
 unsigned nt=(n+7)/8,mt=(m+7)/8,words=((k+63)/64)*64;
 struct npu_hal hal;
 if(mode && npu_hal_init(&hal,0)!=0)finish(0xbad00003);
 uint64_t i0=instructions(),t0=cycles(),t1=t0,t2=t0;
 if(!mode){
  for(unsigned i=0;i<m;i++)for(unsigned j=0;j<n;j++){
   int32_t sum=0;for(unsigned q=0;q<k;q++)sum+=(int32_t)a[i*k+q]*(int32_t)b[q*n+j];
   output[i*n+j]=sum;
  }
 }else{
  volatile uint64_t *packed=(uint64_t *)0x80400000;
  /* Static weights B are prepacked offline. Pack dynamic activations once per
     row tile, then replicate exactly as the existing V0 firmware does. */
  for(unsigned mi=0;mi<mt;mi++){
   unsigned base=mi*nt*words;
   for(unsigned q=0;q<words;q++){
    uint64_t word=0;
    if(q<k)for(unsigned lane=0;lane<8;lane++)if(mi*8+lane<m)
     word|=(uint64_t)(uint8_t)a[(mi*8+lane)*k+q]<<(lane*8);
    packed[base+q]=word;
   }
   for(unsigned nj=1;nj<nt;nj++)for(unsigned q=0;q<words;q++)packed[base+nj*words+q]=packed[base+q];
  }
  t1=cycles();
  struct npu_job job={0x80400000,0x80600000,0x807c0000,m,n,k};
  if(npu_hal_submit(&hal,&job)!=0||npu_hal_wait(&hal,200000)!=0)finish(0xbad00004);
  t2=cycles();
  volatile const int32_t *c=(const int32_t *)0x807c0000;
  for(unsigned i=0;i<m;i++)for(unsigned j=0;j<n;j++)output[i*n+j]=c[((i/8)*nt+j/8)*64+(i%8)*8+j%8];
 }
 uint64_t t3=cycles(),i3=instructions();
 /* Export and compare outside the timing interval, for both execution modes. */
 volatile int32_t *exported=(int32_t *)0x807c8000;
 const int32_t *golden=(const int32_t *)0x80200000;
 for(unsigned q=0;q<m*n;q++){if(output[q]!=golden[q])finish(0xbad00005);exported[q]=output[q];}
 metrics[0]=0x4e505542;metrics[1]=t3-t0;metrics[2]=mode?t1-t0:0;
 metrics[3]=mode?t2-t1:0;metrics[4]=mode?t3-t2:0;metrics[5]=i3-i0;
 mail[1]=m*n;finish(0x600d0000);return 0;
}
