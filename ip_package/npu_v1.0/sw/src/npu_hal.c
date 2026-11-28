#include "npu_hal.h"
#include <stdatomic.h>
static uint32_t direct_read(void *ctx,uintptr_t address) { (void)ctx;return *(volatile const uint32_t*)address; }
static void direct_write(void *ctx,uintptr_t address,uint32_t value) { (void)ctx;*(volatile uint32_t*)address=value; }
void npu_hal_fence(void) {
#if defined(__riscv)
 __asm__ __volatile__("fence iorw, iorw" ::: "memory");
#else
 atomic_signal_fence(memory_order_seq_cst);
#endif
}
static uint32_t rd(struct npu_hal *h,uint32_t off) { return h->io.read32(h->io.context,h->csr+off); }
static void wr(struct npu_hal *h,uint32_t off,uint32_t v) { h->io.write32(h->io.context,h->csr+off,v); }
static uint32_t ir(struct npu_hal *h,uint32_t off) { return h->io.read32(h->io.context,h->iso+off); }
static void iw(struct npu_hal *h,uint32_t off,uint32_t v) { h->io.write32(h->io.context,h->iso+off,v); }
int npu_hal_init(struct npu_hal *h,const struct npu_mmio *io) {
 if (!h) return NPU_EINVAL;
 h->io=io ? *io : (struct npu_mmio){direct_read,direct_write,0};
 if (!h->io.read32 || !h->io.write32) return NPU_EINVAL;
 h->csr=(uintptr_t)NPU_PLATFORM_CSR_BASE;h->iso=(uintptr_t)NPU_PLATFORM_ISO_BASE;
 h->owns_buffers=false;h->last_error=h->last_irq=0;
 if (rd(h,NPU_REG_ID)!=NPU_ID_RESET || rd(h,NPU_REG_ABI_VERSION)!=NPU_ABI_VERSION) return NPU_EHW;
 if (rd(h,NPU_REG_STATUS)!=NPU_STATUS_IDLE) return NPU_EBUSY;
 return NPU_OK;
}
int npu_hal_validate(const struct npu_job *j) {
 if (!j || !j->m || j->m>NPU_LIMIT_M || !j->n || j->n>NPU_LIMIT_N || !j->k || j->k>NPU_LIMIT_K) return NPU_EINVAL;
 uint64_t t=((j->m+7u)/8u)*((j->n+7u)/8u),q=(j->k+63u)/64u;
 if (t*(3u*q+2u)>NPU_LIMIT_ACTIONS) return NPU_EINVAL;
 uint64_t base[3]={j->a,j->b,j->c},size[3]={t*q*512u,t*q*512u,t*256u};
 for (unsigned i=0;i<3;++i) {
  if ((base[i]&7u) || base[i]<NPU_PLATFORM_DMA_FIRST || base[i]>=NPU_PLATFORM_DMA_END ||
      size[i]>NPU_PLATFORM_DMA_END-base[i]) return NPU_EINVAL;
  for (unsigned k=0;k<i;++k) if (base[i]<base[k]+size[k] && base[k]<base[i]+size[i]) return NPU_EINVAL;
 }
 return NPU_OK;
}
int npu_hal_submit(struct npu_hal *h,const struct npu_job *j) {
 if (!h || npu_hal_validate(j)!=NPU_OK) return NPU_EINVAL;
 if (h->owns_buffers || rd(h,NPU_REG_STATUS)!=NPU_STATUS_IDLE || (ir(h,NPU_ISO_STATUS)&NPU_ISO_REQUEST)) return NPU_EBUSY;
 uint64_t base[3]={j->a,j->b,j->c};
 for (unsigned i=0;i<3;++i) { wr(h,NPU_REG_A_LO+8u*i,(uint32_t)base[i]);wr(h,NPU_REG_A_HI+8u*i,(uint32_t)(base[i]>>32)); }
 wr(h,NPU_REG_M,j->m);wr(h,NPU_REG_N,j->n);wr(h,NPU_REG_K,j->k);
 h->owns_buffers=true;h->last_error=h->last_irq=0;npu_hal_fence();wr(h,NPU_REG_CONTROL,NPU_CONTROL_START);
 return NPU_OK;
}
int npu_hal_poll(struct npu_hal *h) {
 if (!h || !h->owns_buffers) return NPU_EINVAL;
 uint32_t status=rd(h,NPU_REG_STATUS);
 if (status&NPU_STATUS_BUSY) return NPU_EBUSY;
 h->last_irq=rd(h,NPU_REG_IRQ_STATUS);h->last_error=rd(h,NPU_REG_ERROR_CODE);
 if (status&NPU_STATUS_ERROR) {
  /* ERROR terminal is quiesced; FAULT_HOLD stays BUSY|QUIESCE and cannot reach this path. */
  npu_hal_fence();h->owns_buffers=false;wr(h,NPU_REG_IRQ_STATUS,NPU_IRQ_STATUS_ERROR);return NPU_EHW;
 }
 if (status&NPU_STATUS_DONE) {
  npu_hal_fence();h->owns_buffers=false;wr(h,NPU_REG_IRQ_STATUS,NPU_IRQ_STATUS_DONE);return NPU_OK;
 }
 return NPU_EBUSY;
}
int npu_hal_wait(struct npu_hal *h,uint32_t max_polls) {
 if (!h || !max_polls) return NPU_EINVAL;
 while (max_polls--) { int result=npu_hal_poll(h);if (result!=NPU_EBUSY) return result; }
 return NPU_ETIME; /* ownership and DMA buffer lifetime remain retained */
}
int npu_hal_abort(struct npu_hal *h,uint32_t polls) {
 if (!h || !h->owns_buffers || !polls) return NPU_EINVAL;
 wr(h,NPU_REG_CONTROL,NPU_CONTROL_SOFT_RESET);
 while (polls--) if (rd(h,NPU_REG_STATUS)==NPU_STATUS_IDLE) { npu_hal_fence();h->owns_buffers=false;return NPU_OK; }
 return NPU_ETIME;
}
int npu_hal_recover(struct npu_hal *h,uint32_t polls) {
 if (!h || !h->owns_buffers || !polls) return NPU_EINVAL;
 iw(h,NPU_ISO_CONTROL,NPU_ISO_REQUEST);
 uint32_t id=ir(h,NPU_ISO_REQUEST_ID);bool ack=false;
 for (uint32_t i=0;i<polls;++i) if (ir(h,NPU_ISO_STATUS)&NPU_ISO_ACK) { ack=true;break; }
 if (!ack || ir(h,NPU_ISO_REQUEST_ID)!=id) return NPU_EISOLATION;
 /* ACK is a hardware-only signal: isolated egress plus a drained/reset response domain. */
 iw(h,NPU_ISO_CONTROL,NPU_ISO_RECOVER);ack=false;
 for (uint32_t i=0;i<polls;++i) if (ir(h,NPU_ISO_STATUS)&NPU_ISO_RECOVER_ACK) { ack=true;break; }
 if (!ack) return NPU_EISOLATION;
 iw(h,NPU_ISO_CONTROL,NPU_ISO_RELEASE);npu_hal_fence();
 ack=false;
 for (uint32_t i=0;i<polls;++i) if (!(ir(h,NPU_ISO_STATUS)&NPU_ISO_REQUEST) && rd(h,NPU_REG_STATUS)==NPU_STATUS_IDLE) { ack=true;break; }
 if (!ack) return NPU_EISOLATION;
 h->owns_buffers=false;return NPU_OK;
}
int npu_hal_reset_target(struct npu_hal *h,uint32_t polls) {
 if (!h || !h->owns_buffers || !polls) return NPU_EINVAL;
 if (!(ir(h,NPU_ISO_STATUS)&NPU_ISO_REQUEST)) return NPU_EISOLATION;
 iw(h,NPU_ISO_TARGET_RESET,1);npu_hal_fence();
 while (polls--) if (ir(h,NPU_ISO_TARGET_RESET)&2u) return NPU_OK;
 return NPU_EISOLATION;
}
int npu_hal_irq(struct npu_hal *h) {
 if (!h) return NPU_EINVAL;
 h->last_irq=rd(h,NPU_REG_IRQ_STATUS);h->last_error=rd(h,NPU_REG_ERROR_CODE);
 /* A masked/pending error in FAULT_HOLD must never surrender buffers or rearm. */
 if (rd(h,NPU_REG_STATUS)&NPU_STATUS_BUSY) return NPU_EBUSY;
 return npu_hal_poll(h);
}
