#include "npu_hal.h"
#include "cpu_ops.h"
#include <stdint.h>
#include <stddef.h>
typedef struct { uint64_t kind,m,n,k,fault,input,w1,w2,bias1,bias2,mult,shift,expected[16]; } parameters;
static const parameters *const p=(const parameters*)UINT64_C(0x80100000);
static volatile uint64_t *const mail=(volatile uint64_t*)UINT64_C(0x807ff000);
static struct npu_hal hal;
static volatile uint64_t irq_seen,claim_count,complete_count;
static volatile int irq_result;
static uint64_t compares;
// Every byte is produced before use. Explicit noinit avoids clearing unused
// maximum-size tensor buffers on every independent firmware boot fixture.
#define NOINIT __attribute__((section(".noinit")))
static int32_t raw1[5408] NOINIT,biased[5408] NOINIT,rounded[5408] NOINIT,raw2[10] NOINIT,logits[10] NOINIT;
static int8_t quant[5408] NOINIT,relu_out[5408] NOINIT,pool[1352] NOINIT,cols[6084] NOINIT,weights[72] NOINIT;
static uint32_t prediction;
typedef uint64_t alias_word __attribute__((may_alias));
void *memcpy(void *d,const void*s,size_t n){unsigned char*a=d;const unsigned char*b=s;for(size_t i=0;i<n;i++)a[i]=b[i];return d;}
void *memset(void*d,int c,size_t n){unsigned char*a=d;for(size_t i=0;i<n;i++)a[i]=(unsigned char)c;return d;}
void *memmove(void*d,const void*s,size_t n){unsigned char*a=d;const unsigned char*b=s;if(a<b)for(size_t i=0;i<n;i++)a[i]=b[i];else while(n){--n;a[n]=b[n];}return d;}
static void finish(uint64_t code){mail[1]=compares;mail[2]=claim_count;mail[3]=complete_count;mail[4]=prediction;npu_hal_fence();mail[0]=code;for(;;)__asm__ volatile("wfi");}
static void must(int ok,uint64_t code){if(!ok)finish(UINT64_C(0xbad00000)+code);}
static void check(unsigned id,const void*data,size_t n){
 const uint8_t*a=data,*b=(const uint8_t*)(uintptr_t)p->expected[id];
 size_t i=0;
 if((((uintptr_t)a|(uintptr_t)b)&7u)==0)for(;i+8<=n;i+=8)
  if(*(const alias_word*)(a+i)!=*(const alias_word*)(b+i))finish(UINT64_C(0xbad10000)+id);
 for(;i<n;i++)if(a[i]!=b[i])finish(UINT64_C(0xbad10000)+id);
 ++compares;
}
void machine_trap(void){
 uint64_t cause;__asm__ volatile("csrr %0,mcause":"=r"(cause));
 must(cause==(UINT64_C(1)<<63)+11,1);
 volatile uint32_t*claim=(volatile uint32_t*)UINT64_C(0x04200004);
 uint32_t source=*claim;must(source==58,2);++claim_count;
 irq_result=npu_hal_irq(&hal);
 if(irq_result==NPU_EBUSY)*(volatile uint32_t*)UINT64_C(0x0301000c)=0;
 npu_hal_fence();__asm__ volatile("nop; nop; nop; nop");*claim=source;++complete_count;++irq_seen;
}
static void setup_irq(void){
 *(volatile uint32_t*)UINT64_C(0x040000e8)=1;
 *(volatile uint32_t*)UINT64_C(0x04002004)=UINT32_C(1)<<26;
 *(volatile uint32_t*)UINT64_C(0x04200000)=0;
 *(volatile uint32_t*)UINT64_C(0x0301000c)=3;
 __asm__ volatile("csrs mie,%0"::"r"(UINT64_C(1)<<11));
 __asm__ volatile("csrsi mstatus,8");
}
static void wait_irq(void){
 while(!irq_seen){__asm__ volatile("csrci mstatus,8");if(!irq_seen)__asm__ volatile("wfi");__asm__ volatile("csrsi mstatus,8");}
}
static void submit(unsigned m,unsigned n,unsigned k,uint64_t b){
 uint64_t a=UINT64_C(0x80400000),c=UINT64_C(0x807c0000);
 if(p->kind==0 && p->input){a=p->input;b=p->w1;c=p->w2;}
 struct npu_job j={a,b,c,m,n,k};
 irq_seen=0;setup_irq();must(npu_hal_submit(&hal,&j)==0,3);wait_irq();must(irq_result==0,4);
}
static void gemm(unsigned m,unsigned n,unsigned k,const int8_t*a,uint64_t b,int32_t*out){
 unsigned nt=(n+7)/8,q=(k+63)/64;
 volatile uint64_t*packed=(volatile uint64_t*)UINT64_C(0x80400000);
 // Pack each row tile once, then replicate its physical image for N tiles.
 // The one-row FC path has only lane 0, avoiding seven empty-lane branches.
 for(unsigned mi=0;mi<(m+7)/8;mi++){
  unsigned base=mi*nt*q*64,words=q*64;
  for(unsigned kk=0;kk<words;kk++){
   uint64_t word=0;
   if(kk<k){
    if(m==1)word=(uint8_t)a[kk];
    else for(unsigned lane=0;lane<8;lane++)if(mi*8+lane<m)
     word|=(uint64_t)(uint8_t)a[(mi*8+lane)*k+kk]<<(lane*8);
   }
   packed[base+kk]=word;
  }
  for(unsigned nj=1;nj<nt;nj++)for(unsigned kk=0;kk<words;kk++)
   packed[base+nj*words+kk]=packed[base+kk];
 }
 submit(m,n,k,b);
 volatile int32_t*c=(volatile int32_t*)UINT64_C(0x807c0000);
 for(unsigned i=0;i<m;i++)for(unsigned j=0;j<n;j++)out[i*n+j]=c[((i/8)*nt+j/8)*64+(i%8)*8+j%8];
}
static void network(void){
 const int8_t*x=(const int8_t*)(uintptr_t)p->input;int cnn=p->kind==2;
 unsigned count=cnn?5408:100,rows=cnn?676:1,channels=cnn?8:100,id=0;
 check(id++,x,784);
 if(cnn){must(npu_im2col(x,784,28,28,1,3,3,cols,6084)==0,10);check(id++,cols,6084);
  must(npu_weight_matrix((const int8_t*)(uintptr_t)p->w1,72,8,3,3,1,weights)==0,11);check(id++,weights,72);}
 gemm(rows,channels,cnn?9:784,cnn?cols:x,UINT64_C(0x80600000),raw1);check(id++,raw1,count*4);
 must(npu_bias(raw1,rows,channels,(const int32_t*)(uintptr_t)p->bias1,biased)==0,12);check(id++,biased,count*4);
 must(npu_requant(biased,count,(int32_t)p->mult,(int)p->shift,rounded,quant)==0,13);check(id++,rounded,count*4);check(id++,quant,count);
 must(npu_relu(quant,count,relu_out)==0,14);check(id++,relu_out,count);
 if(cnn){must(npu_pool2(relu_out,5408,26,26,8,pool,1352)==0,15);check(id++,pool,1352);check(id++,pool,1352);}
 else check(id++,relu_out,100);
 gemm(1,10,cnn?1352:100,cnn?pool:relu_out,UINT64_C(0x80640000),raw2);check(id++,raw2,40);
 must(npu_bias(raw2,1,10,(const int32_t*)(uintptr_t)p->bias2,logits)==0,16);check(id++,logits,40);
 must(npu_argmax(logits,1,10,&prediction)==0,17);check(id++,&prediction,4);
}
int main(void){
 must(npu_hal_init(&hal,0)==0,20);
 if(p->kind==3){
  const struct npu_job jobs[]={
   {0x803ffff8,0x80600000,0x807c0000,1,1,1},{0x80400000,0x80800000,0x807c0000,1,1,1},
   {0x807ffff8,0x80600000,0x807c0000,1,1,1},{0x100000,0x400000,0x700000,128,256,2688},
   {0x80400000,0x80600000,0x807c0000,128,256,2688},{0x80400000,0x80600000,0x807c0000,1024,8,4096},
   {0x80400000,0x80400000,0x807c0000,1,1,1}};
  for(unsigned i=0;i<7;i++){must(npu_hal_submit(&hal,&jobs[i])==NPU_EINVAL,30+i);++compares;}
 }else if(p->kind==1 || p->kind==2)network();
 else if(p->fault){
  struct npu_job j={0x80400000,0x80600000,0x807c0000,1,1,1};setup_irq();must(npu_hal_submit(&hal,&j)==0,40);
  if(p->fault==1){wait_irq();must(irq_result==NPU_EBUSY && hal.owns_buffers,41);}
  else for(volatile unsigned i=0;i<2000;i++)__asm__ volatile("nop");
  *(volatile uint32_t*)UINT64_C(0x03011000)=1;npu_hal_fence();
  must(npu_hal_reset_target(&hal,20000)==0,43);
  must(npu_hal_recover(&hal,20000)==0,42);submit(1,1,1,0x80600000);++compares;
 }else submit((unsigned)p->m,(unsigned)p->n,(unsigned)p->k,0x80600000);
 finish(UINT64_C(0x600d0000));return 0;
}
