#ifndef NPU_HAL_H
#define NPU_HAL_H
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include "npu_csr.h"
#define NPU_PLATFORM_CSR_BASE UINT64_C(0x03010000)
#define NPU_PLATFORM_ISO_BASE UINT64_C(0x03011000)
#define NPU_PLATFORM_DMA_FIRST UINT64_C(0x80400000)
#define NPU_PLATFORM_DMA_END UINT64_C(0x80800000)
#define NPU_PLATFORM_PLIC_BASE UINT64_C(0x04000000)
#define NPU_PLATFORM_PLIC_SOURCE UINT32_C(58)
#define NPU_ISO_CONTROL 0u
#define NPU_ISO_STATUS 4u
#define NPU_ISO_REQUEST_ID 8u
#define NPU_ISO_READ_PENDING 12u
#define NPU_ISO_WRITE_PENDING 16u
#define NPU_ISO_TARGET_RESET 20u
#define NPU_ISO_REQUEST 1u
#define NPU_ISO_RECOVER 2u
#define NPU_ISO_RELEASE 4u
#define NPU_ISO_ACK 2u
#define NPU_ISO_RECOVER_ACK 4u
enum npu_result { NPU_OK=0,NPU_EINVAL=-1,NPU_EBUSY=-2,NPU_ETIME=-3,NPU_EHW=-4,NPU_EISOLATION=-5 };
struct npu_job { uint64_t a,b,c; uint32_t m,n,k; };
struct npu_mmio {
 uint32_t (*read32)(void*,uintptr_t);
 void (*write32)(void*,uintptr_t,uint32_t);
 void *context;
};
struct npu_hal { struct npu_mmio io; uintptr_t csr,iso; bool owns_buffers; uint32_t last_error,last_irq; };
/* Default MMIO callbacks are usable only on the pinned bare-metal platform.
 * Host tests must pass callbacks. DMA carve-out is uncached by the supplied
 * Cheshire patch; FENCE orders accesses and is NOT a cache clean operation. */
int npu_hal_init(struct npu_hal*,const struct npu_mmio*);
int npu_hal_validate(const struct npu_job*);
int npu_hal_submit(struct npu_hal*,const struct npu_job*);
int npu_hal_poll(struct npu_hal*);
int npu_hal_wait(struct npu_hal*,uint32_t max_polls);
int npu_hal_abort(struct npu_hal*,uint32_t max_polls);
int npu_hal_recover(struct npu_hal*,uint32_t max_polls);
/* Physical target-domain extension: request reset, retain buffers, wait for
 * hardware-complete. Only legal while the supervisor REQUEST is active. */
int npu_hal_reset_target(struct npu_hal*,uint32_t max_polls);
/* Captures error before exact W1C. Does not complete the PLIC claim itself. */
int npu_hal_irq(struct npu_hal*);
void npu_hal_fence(void);
#endif
