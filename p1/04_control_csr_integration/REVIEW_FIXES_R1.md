# P1-04 R1 — Review resolution

## Issue 1 — M limit rejected full Conv2D GEMM

**R0:** `MAX_M=256`; `M=676,N=8,K=9` returned `BAD_DIM`.  
**R1:** `MAX_M=1024`; the same complete Conv2D-layer shape is now a legal **single GEMM job**. `MAX_N=256` and `MAX_K=4096` remain. An additional **MAX_ACTIONS=65536** prevents constructing huge Python tuples for large configurations. Rejects exceeding this bounded model profile with `BAD_DIM`. Provisional limits to be frozen in P2.

`676/8` ceiling = **85 output tiles**; K=9 requires **1 K chunk**, giving 85×(3×1+2) = **425 actions**. Packed A and B each use **43,520 B**, C uses **21,760 B**, total **108,800 B** transfer traffic (including padding and repeated operands). These are profile calculations, not FPGA measurements.

## Issue 2 — false-positive integration tests

**R0:** called full DDR scoreboard before invoking controller and only compared `kind`.  
**R1:** `ControllerDDRRunner` drives DDR *after* START, one `current_action` at a time; checks all 5 fields against P1-03 `dma_plan` **before** action side effects; uses that action's `addr`/`size` for addressed memory access; accumulates/masks, collects packed INT32 and writes tile to C. Final C compared with independent `matmul_golden` and `pack_logical_c`.

Mutation verifies altered address on tile 1, altered each of `kind,tile,chunk,addr,size`, and modified DDR input bytes. Fault/reset tests show no new stages after failure or quiesce. Output after failure/reset is **not guaranteed atomic or valid**. WRITE_C success still represents a whole-stage completion callback, not a bit-accurate AXI BRESP.

## Results

- **Controller unit tests:** 28/28 PASS, regular and optimized Python.
- **Integration tests:** 11/11 PASS, regular and optimized Python; includes 32 independently generated shapes and full convolution `676×9 × 9×8`.
- R0 files preserved under `archive/R0/`; review package does not overwrite your project root README.

## Open gates

- AXI AR/R/AW/W/B valid-ready, RRESP/BRESP and outstanding tracking.
- Regbus response/wstrb semantics, physical address filtering, real IRQ to PLIC.
- Reset/quiesce with concurrent in-flight bus transactions.
- RTL synthesis, clock performance, physical memory bandwidth.

## Local project integration — 2026-10-15

- Verified all 17 entries in the received R1 manifest before import. Python cache files were excluded from installation; the regenerated project manifest excludes `__pycache__` and `.pyc`/`.pyo` files.
- Preserved the eleven original workspace R0 files byte-for-byte in [archive/R0/](archive/R0/). The three R1 Python source files remain unchanged from the reviewed package.
- Removed the repeated HAS section 7.1 and corrected the README example to `676×9 × 9×8`. Updated parent-document links and synchronized both diagrams with the HAS blocks.
- Updated the project-root and P1 status tables: P1-04 R1 is available; P1-05 is next. Parent README backups are retained as `.p104-r1.bak`.
- Model and integration logs are regenerated from normal/optimized runs of the installed code against the existing P1-03 R1 dependency. The results remain Python-level evidence only.
