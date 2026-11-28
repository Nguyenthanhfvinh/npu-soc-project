# Parent README status updates (manual, no overwrite)

Your live project root and `p1/README.md` are not directly accessible here; add the following entries instead of applying blind replacements.

In root README's P1 status table:

- P1-01: System architecture — draft.
- P1-02: PE Array / GEMM — R1, numerical Python verified.
- P1-03: Scratchpad & DMA — R1, DDR scoreboard / valid-mask Python verified.
- P1-04: CSR, Controller & IRQ — R0, behavioral Python verified; pending RTL/AXI.
- P1-05: Performance & HAS review — next.

In `p1/README.md` add the linked folder:

`[P1-04 — CSR, Controller & Interrupt](04_csr_controller/README.md)`

Note that the next task is **P1-05**, not P1-04. Keep earlier R0 archives as-is.
