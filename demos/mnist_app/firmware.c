#include "npu_hal.h"
#include "cpu_ops.h"
#include <stdint.h>
#include <stddef.h>

typedef struct {uint64_t model,mode,input,w1,w2,bias1,bias2,mult,shift,expected;} parameters;
static const parameters *const p=(const parameters *)0x80100000;
static volatile uint64_t *const mail=(uint64_t *)0x807ff000;
static volatile uint64_t *const metrics=(uint64_t *)0x807cf000;
static struct npu_hal hal;
#define NOINIT __attribute__((section(".noinit")))
static int32_t raw1[5408] NOINIT,biased[5408] NOINIT,rounded[5408] NOINIT;
static int32_t raw2[10] NOINIT,logits[10] NOINIT;
static int8_t quant[5408] NOINIT,activation[5408] NOINIT,pool[1352] NOINIT,cols[6084] NOINIT;
static uint32_t prediction;
void *memcpy(void*d,const void*s,size_t n){unsigned char*a=d;const unsigned char*b=s;for(size_t i=0;i<n;i++)a[i]=b[i];return d;}
void *memset(void*d,int c,size_t n){unsigned char*a=d;for(size_t i=0;i<n;i++)a[i]=(unsigned char)c;return d;}
static void finish(uint64_t code){mail[2]=0;mail[3]=0;npu_hal_fence();mail[0]=code;for(;;)__asm__ volatile("wfi");}
void machine_trap(void){finish(0xbad00001);}
static void must(int ok,uint64_t code){if(!ok)finish(0xbad00000+code);}
static uint64_t cycles(void){uint64_t v;npu_hal_fence();__asm__ volatile("rdcycle %0":"=r"(v)::"memory");return v;}
static uint64_t instructions(void){uint64_t v;__asm__ volatile("rdinstret %0":"=r"(v)::"memory");return v;}
static void gemm(unsigned m,unsigned n,unsigned k,const int8_t*a,const int8_t*b,uint64_t bp,int32_t*out){
 if(!p->mode){
  for(unsigned i=0;i<m;i++)for(unsigned j=0;j<n;j++){
   int32_t sum=0;for(unsigned q=0;q<k;q++)sum+=(int32_t)a[i*k+q]*(int32_t)b[q*n+j];out[i*n+j]=sum;
  }
  return;
 }
 unsigned nt=(n+7)/8,words=((k+63)/64)*64;
 volatile uint64_t *packed=(uint64_t *)0x80400000;
 for(unsigned mi=0;mi<(m+7)/8;mi++){
  unsigned base=mi*nt*words;
  for(unsigned q=0;q<words;q++){
   uint64_t word=0;
   if(q<k){
    if(m==1)word=(uint8_t)a[q];
    else for(unsigned lane=0;lane<8;lane++)if(mi*8+lane<m)word|=(uint64_t)(uint8_t)a[(mi*8+lane)*k+q]<<(lane*8);
   }
   packed[base+q]=word;
  }
  for(unsigned nj=1;nj<nt;nj++)for(unsigned q=0;q<words;q++)packed[base+nj*words+q]=packed[base+q];
 }
 struct npu_job job={0x80400000,bp,0x807c0000,m,n,k};
 must(npu_hal_submit(&hal,&job)==0,3);must(npu_hal_wait(&hal,200000)==0,4);
 volatile const int32_t*c=(const int32_t *)0x807c0000;
 for(unsigned i=0;i<m;i++)for(unsigned j=0;j<n;j++)out[i*n+j]=c[((i/8)*nt+j/8)*64+(i%8)*8+j%8];
}
int main(void){
 must(p->model<=1 && p->mode<=1,2);
 if(p->mode)must(npu_hal_init(&hal,0)==0,5);
 const int8_t*x=(const int8_t *)(uintptr_t)p->input;
 int cnn=p->model==1;
 unsigned rows=cnn?676:1,channels=cnn?8:100,count=rows*channels,fc_k=cnn?1352:100;
 uint64_t inst0=instructions(),t0=cycles();
 if(cnn)must(npu_im2col(x,784,28,28,1,3,3,cols,6084)==0,6);
 uint64_t t1=cycles();
 gemm(rows,channels,cnn?9:784,cnn?cols:x,(const int8_t *)(uintptr_t)p->w1,0x80600000,raw1);
 uint64_t t2=cycles();
 must(npu_bias(raw1,rows,channels,(const int32_t *)(uintptr_t)p->bias1,biased)==0,7);
 must(npu_requant(biased,count,(int32_t)p->mult,(int)p->shift,rounded,quant)==0,8);
 must(npu_relu(quant,count,activation)==0,9);
 if(cnn)must(npu_pool2(activation,5408,26,26,8,pool,1352)==0,10);
 uint64_t t3=cycles();
 gemm(1,10,fc_k,cnn?pool:activation,(const int8_t *)(uintptr_t)p->w2,0x80640000,raw2);
 uint64_t t4=cycles();
 must(npu_bias(raw2,1,10,(const int32_t *)(uintptr_t)p->bias2,logits)==0,11);
 must(npu_argmax(logits,1,10,&prediction)==0,12);
 uint64_t t5=cycles(),inst5=instructions();
 /* All export/comparisons happen after measured full-network inference. */
 const int32_t*expected=(const int32_t *)(uintptr_t)p->expected;
 volatile int32_t*exported=(int32_t *)0x807c8000;
 for(unsigned i=0;i<10;i++){must(logits[i]==expected[i],13);exported[i]=logits[i];}
 exported=(int32_t *)0x807c0000;for(unsigned i=0;i<count;i++)exported[i]=raw1[i];
 volatile int8_t*bytes=(int8_t *)0x807c6000;for(unsigned i=0;i<count;i++)bytes[i]=activation[i];
 bytes=(int8_t *)0x807c9000;for(unsigned i=0;i<fc_k;i++)bytes[i]=(cnn?pool:activation)[i];
 exported=(int32_t *)0x807c8100;for(unsigned i=0;i<10;i++)exported[i]=raw2[i];
 metrics[0]=0x4d4e495354;metrics[1]=t5-t0;metrics[2]=t1-t0;metrics[3]=t2-t1;
 metrics[4]=t3-t2;metrics[5]=t4-t3;metrics[6]=t5-t4;metrics[7]=inst5-inst0;
 metrics[8]=prediction;metrics[9]=p->model;metrics[10]=p->mode;
 mail[1]=5;mail[4]=prediction;finish(0x600d0000);return 0;
}
