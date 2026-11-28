# P2-03 Integration Checklist (requires the user's installed P2-01/P2-02 R1)

**Not yet executed against the Windows project:** These actual files were not uploaded/mounted.

1. Confirm P2-01 ABI `generate_abi.py --check` produces the same 25-register C header and JSON schema.
2. Map installed P2-01 `current_action` into `StageAction(kind,tile,chunk,addr,size)` with no field reordering. Assert all fields before touching memory.
3. P2-01 `READ_A` / `READ_B` StageAction -> `DMASession` read, then commit returned bytes to P2-02 A/B SRAM on success **only**.
4. P2-02 `COLLECT` completes and packed C output is available -> P2-01 `WRITE_C` stage -> DMA writes provided packed bytes. Do not mark stage done until successful final `B` handshake.
5. Inject stalls on AR, R, AW, W and B. Check `VALID/payload` hold, no dropped W/R beats and identical GEMM.
6. Inject RRESP/BRESP errors and soft abort during each stage. No subsequent actions; no false job DONE; packed C from a failed job must be treated invalid.
7. Run `M=676,N=8,K=9` (85 output tiles) and `M=1,N=10,K=1352` (2 tiles, 22 K-chunks) against P1-03 addressed DDR scoreboard.
8. Test RTL bus-width/ID parameters against chosen Cheshire Cfg (initial design assumes 64-bit data, one ID).
9. Run P2-01 original **28/28** tests and installed P2-02 R1 **38/38** tests again after integration; no skipped crosschecks.
10. RTL and AXI BFM remain separate mandatory gates; the Python model cannot sign these off.
