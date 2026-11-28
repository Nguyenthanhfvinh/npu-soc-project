/* Hardware-hardened standalone ARMv7-A Cortex-A9 startup for Zynq-7020 (ZedBoard):
 * - Places exception vector table at 0x0010_0000 and clears SCTLR.V (HIVECS=0) so VBAR is active
 * - Disables Zynq PL310 L2 cache if left enabled by prior boot; enables SCU + ACTLR.SMP/FW so
 *   Cortex-A9 L1 D-cache genuinely caches Shareable (S=1) Normal WBWA DDR3 pages
 * - Performs full architectural L1 I-cache, TLB, BPIALL, and CCSIDR-driven L1 D-cache Set/Way
 *   invalidation BEFORE enabling MMU and caches (prevents warm-reset / power-on tag garbage hits)
 * - Configures 8-byte AAPCS-aligned stacks for ABT, UND, FIQ, IRQ, and SVC modes
 * - Builds 4,096-entry 1-MiB section L1 MMU page table with XN=1 on DMA/MMIO/OCM and fault holes:
 *     0x0000_0000 .. 0x000F_FFFF : Normal Non-Cacheable, XN=1 (low boot / OCM)
 *     0x0010_0000 .. 0x0FFF_FFFF : Normal WBWA Shareable, Executable (ARM code/rodata/data/stack)
 *     0x1000_0000 .. 0x10FF_FFFF : Normal Non-Cacheable Shareable, XN=1 (16 MiB coherent NPU DMA)
 *     0x1100_0000 .. 0x1FFF_FFFF : Normal WBWA Shareable, XN=1 (upper DDR3)
 *     0x2000_0000 .. 0x3FFF_FFFF : Translation Fault (0x0) to catch wild pointers immediately
 *     0x4000_0000 .. 0xFFFF_FFFF : Strongly-Ordered, XN=1 (M_AXI_GP0 0x43C0_0000, UART1, AFI, GIC)
 * - Preserves 8-byte stack alignment + VFP/NEON volatile state in _irq_trampoline
 * - Routes Undefined / Prefetch Abort / Data Abort to diagnostic UART reporter zb_c_fault_handler
 */
    .syntax unified
    .arm

    .section .vectors, "ax"
    .align 5
    .global _vector_table
_vector_table:
    b   _start
    b   _undef_trampoline
    b   _swi_trampoline
    b   _pabt_trampoline
    b   _dabt_trampoline
    nop
    b   _irq_trampoline
    b   _fiq_trampoline

    .section .text.boot, "ax"
    .global _start
    .global _zb_jtag_done
    .global _hang
_start:
    /* Mask IRQ/FIQ and enter Supervisor mode (0x13) */
    cpsid   if, #0x13

    /* Disable MMU (M=0), Alignment check (A=1), D-cache (C=2), Branch pred (Z=11),
     * I-cache (I=12), and High Vectors (V=13 -> use VBAR!) */
    mrc     p15, 0, r0, c1, c0, 0
    bic     r0, r0, #(1 << 0)
    bic     r0, r0, #(1 << 1)
    bic     r0, r0, #(1 << 2)
    bic     r0, r0, #(1 << 11)
    bic     r0, r0, #(1 << 12)
    bic     r0, r0, #(1 << 13)
    mcr     p15, 0, r0, c1, c0, 0
    dsb     sy
    isb     sy

    /* Point VBAR to _vector_table */
    ldr     r0, =_vector_table
    mcr     p15, 0, r0, c12, c0, 0
    isb     sy

    /* Disable Zynq PL310 L2 cache controller (0xF8F02100 = 0) while MMU is off,
     * invalidate SCU tag RAMs (0xF8F0000C = 0xFFFF), and enable SCU (0xF8F00000 |= 1) */
    ldr     r0, =0xF8F02100
    mov     r1, #0
    str     r1, [r0]
    ldr     r0, =0xF8F00000
    ldr     r1, =0x0000FFFF
    str     r1, [r0, #0x0C]
    ldr     r1, [r0, #0x00]
    orr     r1, r1, #1
    str     r1, [r0, #0x00]
    dsb     sy

    /* Set ACTLR.SMP (bit 6) and ACTLR.FW (bit 0) so Cortex-A9 caches S=1 WBWA pages */
    mrc     p15, 0, r0, c1, c0, 1
    orr     r0, r0, #((1 << 6) | (1 << 0))
    mcr     p15, 0, r0, c1, c0, 1
    isb     sy

    /* Invalidate L1 I-cache, unified TLB, and branch predictor */
    mov     r0, #0
    mcr     p15, 0, r0, c7, c5, 0   /* ICIALLU */
    mcr     p15, 0, r0, c8, c7, 0   /* TLBIALL */
    mcr     p15, 0, r0, c7, c5, 6   /* BPIALL  */
    dsb     sy
    isb     sy

    /* Invalidate entire L1 D-cache by Set/Way (CSSELR=0 -> CCSIDR -> DCISW) */
    mov     r0, #0
    mcr     p15, 2, r0, c0, c0, 0   /* CSSELR = Level 1 Data Cache */
    isb     sy
    mrc     p15, 1, r1, c0, c0, 0   /* Read CCSIDR */
    and     r2, r1, #7
    add     r2, r2, #4              /* r2 = log2(line_bytes) */
    ldr     r4, =0x3FF
    ands    r4, r4, r1, lsr #3      /* r4 = max way index (Ways - 1) */
    clz     r5, r4                  /* r5 = bit position of way field */
    ldr     r7, =0x7FFF
    ands    r7, r7, r1, lsr #13     /* r7 = max set index (Sets - 1) */
.L_inv_set:
    mov     r9, r4
.L_inv_way:
    orr     r11, r0, r9, lsl r5
    orr     r11, r11, r7, lsl r2
    mcr     p15, 0, r11, c7, c6, 2  /* DCISW */
    subs    r9, r9, #1
    bge     .L_inv_way
    subs    r7, r7, #1
    bge     .L_inv_set
    dsb     sy
    isb     sy

    /* Initialize 8-byte aligned mode stacks */
    cps     #0x17                   /* Abort */
    ldr     sp, =_abt_stack_top
    cps     #0x1B                   /* Undefined */
    ldr     sp, =_und_stack_top
    cps     #0x11                   /* FIQ */
    ldr     sp, =_fiq_stack_top
    cps     #0x12                   /* IRQ */
    ldr     sp, =_irq_stack_top
    cps     #0x13                   /* Supervisor */
    ldr     sp, =_svc_stack_top

    /* Enable VFPv3 / NEON coprocessors CP10 & CP11 */
    mrc     p15, 0, r0, c1, c0, 2
    orr     r0, r0, #(0xF << 20)
    mcr     p15, 0, r0, c1, c0, 2
    isb     sy
    mov     r0, #0x40000000
    vmsr    fpexc, r0

    /* Populate 16-KiB L1 translation table (4096 x 1-MiB sections) directly in uncached DDR */
    ldr     r0, =_mmu_table_base
    mov     r1, #0
.L_mmu_loop:
    lsl     r2, r1, #20
    cmp     r1, #0x001
    ldrlo   r3, =0x00011DF2         /* 0x0000_0000: Normal Non-Cacheable, XN=1 */
    blo     .L_mmu_write
    cmp     r1, #0x100
    ldrlo   r3, =0x00015DE6         /* 0x0010_0000..0x0FFF_FFFF: Normal WBWA, Executable */
    blo     .L_mmu_write
    cmp     r1, #0x110
    ldrlo   r3, =0x00011DF2         /* 0x1000_0000..0x10FF_FFFF: 16 MiB NPU DMA Non-Cacheable, XN=1 */
    blo     .L_mmu_write
    cmp     r1, #0x200
    ldrlo   r3, =0x00015DF6         /* 0x1100_0000..0x1FFF_FFFF: Normal WBWA, XN=1 */
    blo     .L_mmu_write
    cmp     r1, #0x400
    movlo   r2, #0                  /* 0x2000_0000..0x3FFF_FFFF: Unmapped Fault */
    movlo   r3, #0
    blo     .L_mmu_write
    ldr     r3, =0x00000C12         /* 0x4000_0000..0xFFFF_FFFF: Strongly-Ordered MMIO, XN=1 */
.L_mmu_write:
    orr     r2, r2, r3
    str     r2, [r0, r1, lsl #2]
    add     r1, r1, #1
    cmp     r1, #4096
    blo     .L_mmu_loop
    dsb     sy

    /* Domain 0..15 = Manager (0xFFFFFFFF), TTBR0 = _mmu_table_base (WBWA Shareable walk), TTBCR = 0 */
    mvn     r0, #0
    mcr     p15, 0, r0, c3, c0, 0   /* DACR */
    ldr     r0, =_mmu_table_base
    orr     r0, r0, #0x5B
    mcr     p15, 0, r0, c2, c0, 0   /* TTBR0 */
    mov     r0, #0
    mcr     p15, 0, r0, c2, c0, 2   /* TTBCR */
    dsb     sy
    isb     sy

    /* Enable MMU (M), D-cache (C), Branch Predictor (Z), and I-cache (I) */
    mrc     p15, 0, r0, c1, c0, 0
    orr     r0, r0, #(1 << 0)
    orr     r0, r0, #(1 << 2)
    orr     r0, r0, #(1 << 11)
    orr     r0, r0, #(1 << 12)
    mcr     p15, 0, r0, c1, c0, 0
    dsb     sy
    isb     sy

    /* Clear .bss (now running at full L1 WBWA speed) */
    ldr     r0, =__bss_start
    ldr     r1, =__bss_end
    mov     r2, #0
.L_bss_loop:
    cmp     r0, r1
    strlo   r2, [r0], #4
    blo     .L_bss_loop
    dsb     sy

    bl      main

_zb_jtag_done:
    dsb     sy
    isb     sy
_hang:
    wfe
    b       _hang

/* AAPCS 8-byte stack-aligned IRQ trampoline preserving volatile GPRs and VFP/NEON d0-d7 */
_irq_trampoline:
    sub     lr, lr, #4
    stmfd   sp!, {r0-r3, r12, lr}   /* 24 bytes (sp % 8 == 0) */
    vmrs    r0, fpscr
    vmrs    r1, fpexc
    stmfd   sp!, {r0, r1}           /*  8 bytes (sp % 8 == 0) */
    vpush   {d0-d7}                 /* 64 bytes (sp % 8 == 0) */
    bl      zb_c_irq_handler
    vpop    {d0-d7}
    ldmfd   sp!, {r0, r1}
    vmsr    fpexc, r1
    vmsr    fpscr, r0
    ldmfd   sp!, {r0-r3, r12, pc}^

_undef_trampoline:
    sub     r1, lr, #4
    mov     r0, #1
    b       zb_c_fault_handler

_swi_trampoline:
    sub     r1, lr, #4
    mov     r0, #2
    b       zb_c_fault_handler

_pabt_trampoline:
    sub     r1, lr, #4
    mov     r0, #3
    b       zb_c_fault_handler

_dabt_trampoline:
    sub     r1, lr, #8
    mov     r0, #4
    b       zb_c_fault_handler

_fiq_trampoline:
    sub     r1, lr, #4
    mov     r0, #5
    b       zb_c_fault_handler
