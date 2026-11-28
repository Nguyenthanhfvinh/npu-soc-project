# Suggested parent README updates (manual, non-destructive)

After installing `p1/05_performance_has_review`, update the project root README and `p1/README.md` to reflect:

```text
P1-01 System Architecture — R0 draft
P1-02 Compute Engine — R1, Python verified
P1-03 Scratchpad & DMA — R1, Python verified
P1-04 CSR / Controller / IRQ — R1, Python verified
P1-05 Performance & HAS Review — R0, Python analytical/cross-stage verified
NEXT: P2-01 — Register ABI & Interfaces (MAS)
```

Do not claim P1 fully signed off on FPGA performance: target board, Cheshire configuration, AXI timing, clock/reset/interrupt physical behavior and SRAM implementation are open. Preserve P1-02/03/04 R1 source files and their R0 archives; this P1-05 package does not replace them.

No parent README is modified automatically.
