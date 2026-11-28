# Parent README integration status

The project root README and `p1/README.md` now report P1-05 R1 analytical verification and the proposed P2-01 next step. Pre-update contents are retained beside each parent in `.p105-r1.bak` files. Current status:

```text
P1-01 System Architecture — R0 draft
P1-02 Compute Engine — R1, Python verified
P1-03 Scratchpad & DMA — R1, Python verified
P1-04 CSR / Controller / IRQ — R1, Python verified
P1-05 Performance & HAS Review — R1, 7 workloads, 15 Python tests; zero skips
NEXT: P2-01 — Register ABI & Interfaces (MAS)
```

Do not claim P1 fully signed off on FPGA performance: target board, Cheshire configuration, AXI timing, clock/reset/interrupt physical behavior and SRAM implementation are open. Preserve P1-02/03/04 R1 source files and their R0 archives; this P1-05 package does not replace them.

The installed parent files have been updated directly during this review. No synchronizer script is required for P1-05. [P2 handoff](P2_HANDOFF_DECISIONS.md) remains a proposal with open decisions.
