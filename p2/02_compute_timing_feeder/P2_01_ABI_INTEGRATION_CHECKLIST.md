# P2-02 ↔ P2-01 ABI integration (R1)

The actual installed ABI is available at [P2-01](../01_register_abi_interfaces/README.md), including [JSON](../01_register_abi_interfaces/spec/npu_csr_abi.json) and [stage adapter](../01_register_abi_interfaces/stage_interface.py). These source files, its generated C header and its package manifest are unchanged.

Checked items below are behavioral/Python evidence, not RTL wiring approval.

- [x] Use the actual CSRController and accepted-job plan; no replacement register map. Every live command is validated with describe().
- [x] Map clear_acc on the first READ_A to one tile clear; retain accumulators between chunks. `test_live_p201_controller_drives_ddr_fc_tails_and_full_cnn` checks clear count and all packed outputs.
- [x] Map m_valid/n_valid/k_valid, chunk, last_k, address and byte count from the canonical descriptor. No -1 sentinel is emitted on ABI wires.
- [x] Preserve configured dimension/action-count/RAM-range validation and START rejection. P2-01 regression covers all CSR rules; P2-02 tests invalid M and forbidden RAM launch.
- [x] COMPUTE requires both completed operand loads. Premature compute or COLLECT fails before output access.
- [x] COMPUTE completion waits SRAM PRIME and the final enabled mesh MAC; COLLECT waits final K and all 32 packed writes.
- [x] Job DONE remains distinct: only final successful WRITE_C produces completion IRQ. No compute/collect shortcut.
- [x] Local soft reset mid-wave enters QUIESCE, drains accepted work, discards data and never starts COLLECT/WRITE_C. Hard-reset ownership revocation rejects stale work.
- [x] Injected COMPUTE/COLLECT failures use existing error codes 7/8; no new timeout/error CSR.
- [x] Integration shapes 1x10x1352, 17x19x65 and 676x8x9 match independent golden DDR C and preserve A/B. Mid-wave CE stalls preserve datapath state and stage ownership.
- [x] Run P2-01 **28/28, zero skips**, normally and with `-O`, including GCC C11 header compilation. Fresh output is saved as `P2_01_ABI_REGRESSION*.txt` here.

Remaining physical gates:

- [ ] RTL cmd_valid/ready and done_valid/ready under random stalls; no completion before command acceptance.
- [ ] RAM macro write/read ownership, enable behavior and PE freeze timing.
- [ ] Outstanding AXI drain, reset isolation, late responses and transaction ownership (P2-03/04).
- [ ] Actual CSR decode, RISC-V device ordering, cache maintenance and IRQ routing (P2-05).

The Python bridge is stage-driven with edge-stepped compute and atomic addressed DMA stages; it does not simulate a shared Regbus/AXI clock or those physical handshakes.
