OUTPUT_FORMAT("elf32-littlearm")
OUTPUT_ARCH(arm)
ENTRY(_start)

MEMORY
{
    DDR_CACHED (rwx) : ORIGIN = 0x00100000, LENGTH = 0x0EF00000
}

SECTIONS
{
    /* Place ARMv7-A exception vector table strictly at 0x0010_0000 (32-byte aligned) */
    .vectors 0x00100000 : ALIGN(32) {
        KEEP(*(.vectors))
    } > DDR_CACHED

    .text : ALIGN(64) {
        *(.text.boot)
        *(.text*)
        *(.rodata*)
    } > DDR_CACHED

    .ARM.exidx : ALIGN(8) {
        __exidx_start = .;
        *(.ARM.exidx*)
        __exidx_end = .;
    } > DDR_CACHED

    .data : ALIGN(64) {
        *(.data*)
    } > DDR_CACHED

    .bss (NOLOAD) : ALIGN(64) {
        __bss_start = .;
        *(.bss*)
        *(COMMON)
        . = ALIGN(64);
        __bss_end = .;
    } > DDR_CACHED

    .mmu_tbl (NOLOAD) : ALIGN(16384) {
        _mmu_table_base = .;
        . += 16384;
    } > DDR_CACHED

    .stack (NOLOAD) : ALIGN(64) {
        . += 0x04000;
        _abt_stack_top = .;
        . += 0x04000;
        _und_stack_top = .;
        . += 0x04000;
        _fiq_stack_top = .;
        . += 0x10000;
        _irq_stack_top = .;
        . += 0x80000;
        _svc_stack_top = .;
    } > DDR_CACHED

    /DISCARD/ : {
        *(.note*)
        *(.comment*)
    }
}
