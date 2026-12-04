# Independent audit of the MNIST app and the NPU path

Conclusion: **PASS within the executed scope**. The CPU+NPU path runs RISC-V firmware on CVA6/Cheshire/NPU RTL freshly built from source. Python prepares the input, computes the golden reference for comparison and display; it does not replace the NPU's matrix multiplication.

The **Recognize** button runs the Python reference on the PC. The **Measure CPU/NPU** button runs the RTL simulator. After measurement, the digit in the UI comes from the prediction output by the CPU+NPU firmware, checked against the golden reference. The cache records the run date and is bound to the exact input/model/RTL/binary.

## Executed evidence

- Clean build: 27 project files, 644 upstream inputs; source snapshots and compiler logs are saved. The NPU arithmetic RTL is unchanged; the wrapper only adds passive monitors.
- CPU-only mode: 0 NPU MACs and 0 NPU STARTs. CPU+NPU mode: exactly the MAC count below, two CSR STARTs, real DMA reads/writes and the exact number of compute chunks.
- Both modes retire 6 rdcycle and 2 rdinstret instructions. Time comes from CPU counters written to memory; Python only converts cycles to ms at 100 MHz. The monitoring process's sleep is not part of the latency formula.
- Repeating the same ELF/input with the host watcher waiting an extra 2 seconds: cycles are unchanged for both CPU and NPU.
- **No golden loaded into the target:** the audit firmware does not read expected values, the expected parameter is 0, and the maps contain no golden tensor. Both MLP/CNN in both modes still compute all 5 tensors correctly on their own.
- **Corrupted golden:** the production firmware must fail with signature 0xbad0000d. This control correctly caught the comparison error.
- **Only the NPU packed weights set to 0:** the CPU still gives the original result; the NPU gives different logits. This case uses the no-golden firmware to observe the real result, and the auditor then detects the difference.
- **Unverified binary:** rejected before launch. Records with missing artifacts, or wrong input/clock/prediction/phase/tensor/PE-counter or RTL hash, are all rejected by the checker.
- 10 unittest groups PASS, including UI/cache/PNG/export and 8 metadata-tampering variants; the GUI → WSL → firmware → RTL → UI check and run cancellation PASS.
- QuestaSim reran the NPU RTL 8×8×64: 64 correct outputs, 128 read beats, 32 write beats, IRQ DONE, 0 SVA failures. This testbench checks the NPU standalone and does not boot CVA6.

## Freshly measured cycles on the exact final firmware

| Model / sample image 7 | CPU cycles | CPU+NPU cycles | CPU/NPU | MACs at NPU PEs |
|---|---:|---:|---:|---:|
| MLP | 1,051,196 | 491,751 | 2.1377× | 79,400 |
| CNN | 2,810,709 | 2,482,052 | 1.1324× | 62,192 |

The standalone NPU was re-synthesized/placed/routed in Vivado: setup WNS +0.885 ns, hold WHS +0.027 ns at 10 ns; 0 DRC errors and 0 blackboxes. This is a fresh run, not merely a hash edit of the old record.

## Issues found and fixed

1. The old cache did not fully bind the RTL sources and the binary's provenance. It now checks the clean-build manifest/binary, local sources, ELF, raw execution, phases and every tensor; a JSON that merely self-declares actual_cva6=true is not accepted.
2. Two uninitialized ISR mailbox slots in the polling demo left the old metadata containing 0xcdcd… from the memory initializer. The firmware now outputs 0 and the verifier checks that there is no ISR/MRET. These slots are not logits or latency counters.
3. Vivado's dfx_runtime.txt file is session metadata that the GUI modified after the build, so the old checker reported drift. The DCP and main reports are unchanged. The old records were kept as they were, the GUI workspace was separated, the list of required technical artifacts was sealed, and the full implementation was rerun to create a new record.
The initial probe runs that were stopped to fix metadata keep their failed/cancelled status and do not count toward PASS. Old results did not have their hashes edited by hand. Changing the firmware can shift the instruction/cache layout and the cycle count slightly; the table above is a fresh measurement and does not reuse old numbers.

## Limits of the conclusion

This is controlled simulation evidence, not a formal proof for every input, nor a power result or board acceptance. DDR is a target model with a queue, not physical DDR timing/latency. The NPU only performs GEMM; im2col/bias/requant/ReLU/pool/argmax are still handled by the CPU. Upstream assertion macros use ASSERTS_OFF per the existing flow; the NPU's direct SVA is enabled through --assert.
Speedup is relative to scalar C compiled with GCC -O2 on CVA6, not a CPU with an optimized SIMD library. The B weights are packed offline; the measurement includes pack A, driver/DMA/poll/unpack and network postprocessing, and excludes boot/GUI/image normalization and golden comparison. Vivado OOC uses an assumed I/O budget and does not replace full SoC/board acceptance.

## Records and how to recheck

- [Audit and negative controls](audit_20261103_232343/AUDIT.json)
- [Firmware that does not receive the golden reference](audit_20261103_232343/firmware_no_golden.c)
- [Cycle repeatability](audit_20261103_232343/repeatability/REPEATABILITY.json)
- [Clean-build manifest](rtl_build/manifest.json)
- [Overall results and SHA256](INDEPENDENT_AUDIT.json)
- [App verification](APP_VALIDATION.json)

Reopen the app to use the new verifier and result-source labels. Run `MO_APP_MNIST.cmd test` to recheck the UI/cache. `rtl_backend.py --check <result.json>` checks a record against the current sources/binary/tensors; audit_integrity.py reruns the controls in Ubuntu WSL.
