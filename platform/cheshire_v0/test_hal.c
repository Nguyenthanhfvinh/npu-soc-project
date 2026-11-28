#include "npu_hal.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
struct fixture { uint32_t csr[25],iso[5];bool proof;unsigned starts,acks; };
static uint32_t read32(void *p,uintptr_t a) {
 struct fixture *f=p;
 if (a>=NPU_PLATFORM_ISO_BASE && a<NPU_PLATFORM_ISO_BASE+20) return f->iso[(a-NPU_PLATFORM_ISO_BASE)/4];
 assert(a>=NPU_PLATFORM_CSR_BASE && a<NPU_PLATFORM_CSR_BASE+100);return f->csr[(a-NPU_PLATFORM_CSR_BASE)/4];
}
static void write32(void *p,uintptr_t a,uint32_t v) {
 struct fixture *f=p;
 if (a>=NPU_PLATFORM_ISO_BASE) {
  if (v==1) {f->iso[1]=1|(f->proof?2:0);++f->iso[2];}
  if (v==2 && (f->iso[1]&2)) {f->iso[1]|=4;f->csr[2]=NPU_STATUS_IDLE;}
  if (v==4 && (f->iso[1]&4)) f->iso[1]=0;
  return;
 }
 unsigned i=(a-NPU_PLATFORM_CSR_BASE)/4;
 if (i==1 && v==NPU_CONTROL_START) {++f->starts;f->csr[2]=NPU_STATUS_BUSY;}
 else if (i==4) {f->csr[4]&=~v;++f->acks;if (!f->csr[4]) f->csr[2]=NPU_STATUS_IDLE;}
 else if (i!=1) f->csr[i]=v;
}
int main(void) {
 struct fixture f={0};f.csr[0]=NPU_ID_RESET;f.csr[7]=NPU_ABI_VERSION;f.csr[2]=NPU_STATUS_IDLE;
 struct npu_mmio io={read32,write32,&f};struct npu_hal h;
 struct npu_job j={UINT64_C(0x80400000),UINT64_C(0x80600000),UINT64_C(0x807c0000),1,10,1352};
 assert(npu_hal_init(&h,&io)==0);assert(npu_hal_validate(&j)==0);
 assert(npu_hal_submit(&h,&j)==0 && h.owns_buffers && f.starts==1);
 assert(npu_hal_wait(&h,3)==NPU_ETIME && h.owns_buffers);
 assert(npu_hal_submit(&h,&j)==NPU_EBUSY);
 f.csr[2]=NPU_STATUS_DONE;f.csr[4]=1;
 assert(npu_hal_irq(&h)==0 && !h.owns_buffers && h.last_irq==1 && f.acks==1);
 assert(npu_hal_submit(&h,&j)==0);f.csr[2]=NPU_STATUS_BUSY|NPU_STATUS_QUIESCE;f.csr[4]=2;f.csr[5]=5;
 assert(npu_hal_irq(&h)==NPU_EBUSY && h.owns_buffers && f.acks==1);
 assert(npu_hal_recover(&h,3)==NPU_EISOLATION && h.owns_buffers);
 f.proof=true;assert(npu_hal_recover(&h,3)==0 && !h.owns_buffers);
 assert(npu_hal_submit(&h,&j)==0);f.csr[2]=NPU_STATUS_ERROR;f.csr[4]=2;f.csr[5]=6;
 assert(npu_hal_poll(&h)==NPU_EHW && h.last_error==6 && !h.owns_buffers);
 j.a=UINT64_C(0x80000000);assert(npu_hal_validate(&j)==NPU_EINVAL);
 j.a=j.b;assert(npu_hal_validate(&j)==NPU_EINVAL);
 j.a=UINT64_C(0x80400000);j.m=1024;j.n=256;j.k=4096;assert(npu_hal_validate(&j)==NPU_EINVAL);
 puts("HAL contract PASS: validation, MMIO, W1C, timeout ownership and supervised recovery; host only");
}
