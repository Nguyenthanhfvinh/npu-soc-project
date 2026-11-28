#include "npu_csr.h"

_Static_assert(NPU_REG_ID == 0x000, "ID ABI");
_Static_assert(NPU_REG_ABI_VERSION == 0x01c, "ABI version offset");
_Static_assert(NPU_REG_A_LO == 0x020 && NPU_REG_K == 0x040, "config ABI");
_Static_assert(NPU_REG_JOB_COUNT == 0x04c, "P1 counter ABI");
_Static_assert(NPU_LIMIT_ACTIONS == 65536, "17-bit count must fit");
_Static_assert(NPU_STATUS_IDLE == 16 && NPU_IRQ_STATUS_ERROR == 2, "status ABI");

int main(void) {
    uint32_t mmio[NPU_CSR_WINDOW_BYTES / sizeof(uint32_t)] = {0};
    uintptr_t base = (uintptr_t)&mmio[0];
    npu_csr_write_address(base, NPU_REG_A_LO, UINT64_C(0x123456789abcdef0));
    if (npu_csr_read(base, NPU_REG_A_LO) != UINT32_C(0x9abcdef0)) return 1;
    if (npu_csr_read(base, NPU_REG_A_HI) != UINT32_C(0x12345678)) return 2;
    npu_csr_write(base, NPU_REG_CONTROL, NPU_CONTROL_START);
    return npu_csr_read(base, NPU_REG_CONTROL) == NPU_CONTROL_START ? 0 : 3;
}
