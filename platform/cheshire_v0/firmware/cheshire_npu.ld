OUTPUT_ARCH(riscv)
ENTRY(_start)
MEMORY {
 CODE (rwx) : ORIGIN = 0x80000000, LENGTH = 1M
 PARAM (r) : ORIGIN = 0x80100000, LENGTH = 2M
 STACK (rw) : ORIGIN = 0x80300000, LENGTH = 1M
 DMA (rw) : ORIGIN = 0x80400000, LENGTH = 4M
}
SECTIONS {
 .text : { KEEP(*(.text.start)) *(.text .text.*) } > CODE
 .rodata : { *(.rodata .rodata.*) } > CODE
 .data : { __global_pointer$ = . + 0x800; *(.sdata .sdata.* .data .data.*) } > CODE
 .bss (NOLOAD) : ALIGN(8) { __bss_start = .; *(.bss .bss.* .sbss .sbss.* COMMON) . = ALIGN(8); __bss_end = .; } > CODE
 .noinit (NOLOAD) : ALIGN(8) { *(.noinit) } > CODE
 .dma (NOLOAD) : { __dma_start = .; . += 0x400000; __dma_end = .; } > DMA
 __stack_top = ORIGIN(STACK) + LENGTH(STACK);
 ASSERT(__dma_start == 0x80400000 && __dma_end == 0x80800000, "DMA carve-out changed")
 ASSERT(__bss_end < 0x80100000, "code/data collides with immutable test inputs")
 /DISCARD/ : { *(.comment .eh_frame .riscv.attributes) }
}
