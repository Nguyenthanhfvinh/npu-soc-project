# P1-03 R1 — Review Fixes and Evidence

| Review item | Revision | Regression evidence |
|---|---|---|
| Dirty K padding changed GEMM | Explicit K-bound loop and M/N masks, independent of actual padding bytes; canonical zero-padding checker is optional | `test_valid_mask_k_tail_dirty_padding`, `test_masked_memory_execution_dirty_k_padding` |
| Invalid M/N lanes | Mask row and column tail and store zero in padded output lanes | `test_valid_mask_m_n_tail_dirty_padding`, `test_packed_c_padding_vs_logical_output` |
| Planner not tied to address bytes | `AddressedDDR`, `execute_dma_plan`, `run_ddr_scoreboard`; replay reads/writes; independent expected transfer trace; independently computed golden C bytes | `test_scoreboard_multitile_1x10_k1352`, tests in `check()` |
| Wrong tile addresses undetected | Inject wrong READ_A/READ_B in later tile and WRITE_C to tile 0; reject trace and prevent overlap | `test_detect_wrong_second_tile_read_a`, `test_detect_wrong_second_tile_read_b`, `test_detect_c_write_overlap_second_tile` |
| C padding mismatch P1-02/P1-03 | C packed DDR **always** 256 B, padded INT32 lanes zero; logical unpack yields exactly M×N. No writes to compact logical padding | `test_packed_c_padding_vs_logical_output` |
| Parent READMEs stale | Corrected table precedence and stale overview text; preserve next-step links, code blocks and line endings; synchronized both project README files | `test_sync_parent_readmes.py` (9 tests), `PARENT_README_UPDATES.md` |

**Numerical ABI unchanged:** signed INT8 inputs/weights and raw INT32 results; no ReLU or requantization in NPU V0. 8×8 output-stationary, K_TILE=64, 512B A/B, 256B packed C, serialized stages remain unchanged.

**Scope of evidence:** Python unit and DDR byte-array replay only. AXI ready/valid, response errors, reset/recovery, CSR/IRQ and real memory timing remain pending P2/P3/P4.

## Project integration — 2026-10-15

- The source R1 package's 19 checksum entries were verified before import. The 9 existing workspace R0 files were preserved byte-for-byte in [archive/R0/](archive/R0/).
- The installed `scratchpad_dma_reference.py` is unchanged from the reviewed R1 model. Its 29 tests pass in normal and optimized Python modes, and all 32 P1-02 cross-check cases pass in the project tree.
- The corrected README synchronizer passes 9 regression tests in both modes. It updated the actual root/P1 README files after creating byte-for-byte backups; repeated synchronization makes no further changes.
- HAS links and the standalone Mermaid diagram follow the project layout. `SHA256SUMS.txt` describes the installed files after integration, including this documentation and the preserved R0 archive.
- See [P1_03_INTEGRATION_CHECK.txt](P1_03_INTEGRATION_CHECK.txt) for the local verification summary. The supplied model test logs remain the imported R1 evidence; local results are recorded separately.
