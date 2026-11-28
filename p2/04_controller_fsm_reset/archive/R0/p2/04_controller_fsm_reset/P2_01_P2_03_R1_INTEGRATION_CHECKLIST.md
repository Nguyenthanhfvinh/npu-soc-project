# P2-04 R0 → Installed P2-01/02/03 R1 integration

Do not replace P2-01 generated `abi_v1.json`/C header or change its 25 register offsets. Inspect the installed P2-01 controller interface and adapt only the `StageAction` / completion shim.

1. Run `python p2/01_register_abi_interfaces/generate_abi.py --check` and its 28-test regression including C11.
2. Run P2-02 R1 38-test regression and P2-03 R1 63-test regression, both regular and `-O`, zero skips.
3. On each `valid && ready` stage acceptance, record the full live `(kind,tile,chunk,addr,size)` tuple; use *exactly these accepted values* to drive P2-03 DMA sessions or P2-02 compute/collector.
4. Map stage completion only after P2-03 R1's AXI cycle model truly finishes its last R/RLAST or final successful B response. For malformed RLAST or protocol_fault and quiesced=False, keep `FAULT_HOLD` and do not issue a reset-release acknowledgement.
5. For `COMPUTE` and `COLLECT`, use P2-02 R1 stage-level start/done without inventing a new packed output image. P2-02 output bytes must become P2-03 WDATA, and stage ends on B success.
6. Compare DDR C physical bytes and logical `M×N` outputs against independent P1-03 R1 scoreboard; A/B must be unchanged. Run FC (1,10,1352), Conv GEMM (676,8,9), and tails (17,19,65).
7. Fault injection: stall AR/AW/R/B, early/missing RLAST, early BRESP, read SLVERR, write DECERR, soft reset during READ_A and WRITE_C, late completion after reset, partial C before reset. Require no ghost DONE; output invalid after error.
8. **Important:** `token=(epoch,stage_idx)` is solely a Python adapter lifetime check, NOT a bus AXI ID. Integrator must prove actual RTL old-done suppression and AXI outstanding/isolation management.
9. Runtime counters/IRQ W1C priority must come from P2-01 ABI 1.0 specification and be tested for simultaneous set/clear. This package does not override it.

Completion gate: functional and fault tests pass using installed live P2-03 R1 traces and P2-02 R1 data, plus formal RTL plan for reset-isolation. Stage-model PASS alone is insufficient.
