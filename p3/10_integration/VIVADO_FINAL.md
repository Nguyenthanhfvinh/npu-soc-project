# Phase E final Vivado run (PLAN Section 4)

**Result: FAILED in block design on all four attempts (two at the default output location, two at a short output path). No synthesis, route, endpoint query, bitstream or XSA was produced; every Section 4.3 criterion is NOT_RUN.** No constraint, RTL or script was changed. Nothing was loaded onto a board, and no hardware server was opened.

Lead approval for the run: 2026-12-04.

## Lead decision (2026-12-04, reviewer: Vinh Thanh Nguyen - lead)

* The C2 route of `4da1d20` (`p3/09_pool_pack/reports/C2_RESULTS.md` Section 5: 22,999 LUT, 16,640 FF, 4 RAMB36, 14 DSP, WNS +0.170 ns, WHS +0.024 ns, 0 failing endpoints, DRC 0) is **accepted as the implementation evidence for the integrated RTL**, which is byte-identical to `4da1d20`. It meets every Section 4.3 criterion.
* The final route, the PK/bypass endpoint queries and the BIT/XSA/`ps7_init` SHA-256 values are **DEFERRED to immediately before board bring-up**, because A2 needs them.
* The block-design failure (4 attempts below; cause unproven, Defender on-access scanning suspected) is recorded as an **open host issue**. It must be resolved before the deferred run.

## Setup

* Revision: `af6a0b8` (branch `Nguyenthanhfvinh/up-e-int`), clean worktree. RTL equals `4da1d20`.
* Tool: Vivado v2025.1 (64-bit), SW Build 6140274 (May 22 2025), batch mode.
* Command (PLAN 4.1 run 1), from a fresh git-ignored directory `<out>` on drive D, with TEMP and TMP under `<out>/tmp`:
  `vivado.bat -mode batch -nojournal -log <out>/vivado_build.log -source fpga/zedboard/scripts/build_zedboard_soc.tcl -tclargs 100 <out>/soc_100mhz`
* Host: no other simulator or Vivado process was running (checked before each attempt; WSL stopped). Drive D had 29 GB free.
* **Memory warning:** free RAM was 3.02 GB at the start of attempt 1, under the 6 GB the run asks for. It was 6.75 GB at the start of attempt 2. The memory was held by processes outside this run.

## Attempts

| Attempt | Exit | Time | Free RAM start / min | Failed stage | First error | Stdout log SHA-256 |
|---|---:|---:|---|---|---|---|
| 1 | 1 | 25s | 3.02 / 2.69 GB | `block_design` (`create_bd_cell processing_system7`) | `couldn't read file ".../Vivado/data/rsb/iprepos/intf_aximm_v1_0/xgui/aximm_v1_0.tcl": invalid argument`, then `IP_Flow 19-3428` and `Common 17-39` | `318714528e37010ce45d9469bd68636e83dd65ae0d972de67af2693587e0c74f` |
| 2 (retry) | 1 | 10s | 6.75 / 6.15 GB | `block_design` (`create_bd_design`) | `couldn't read file ".../Vivado/scripts/ipintegrator/mig_utils.tcl": no such file or directory`, then `invalid command name "bd::utils::dbg"` (BD 41-68, BD 41-1273, Ip 78-90) | `32e3b12dc4c1b51987aea26341c6aac526bdca76c65cb28dfd31897dc6228a94` |

Observations (not a diagnosis):

* Both files the tool could not read exist in the installation and read normally from the shell after each failure (`aximm_v1_0.tcl` 24,273 bytes; `mig_utils.tcl` 4,410 bytes, dated May 22 2025). The failing file differed between attempts.
* This is the same failure class as the discarded C2 attempts (`p3/09_pool_pack/reports/C2_RESULTS.md` Section 5: "couldn't read file" on installed Vivado files during block design). There it coincided with 1.2–1.7 GB free; here attempt 2 failed with more than 6 GB free, so low memory alone does not explain it.
* Vivado also reported `ProjectBase 1-489` (project path longer than 80 characters; the 260-character OS limit may affect IP and block design files). The failing reads were of installation files, not project files.
* No Vivado process remained after either attempt. Per the run rules, no further retry and no workaround (shorter path, environment or script change) was attempted.

## Retry with a short output path (coordinator dispatch, 2026-12-04)

Only the output location changed: a new folder directly under the drive root of D (`<short>` = `D:\vf\e1`, then `D:\vf\e2`), outside git, project path `<short>/soc/project` (well under 80 characters), TEMP and TMP under `<short>/tmp`, and `vivado.bat` started from `<short>`. Same revision (`b099494`, RTL `4da1d20`), tool, script and arguments (`-tclargs 100 <short>/soc`). Before each attempt no other simulator or Vivado process ran (WSL stopped), and the attempt started only after three readings of at least 6 GB free. `ProjectBase 1-489` (long path) no longer appeared.

| Attempt | Exit | Time | Free RAM start / min | Failed stage | First error | Stdout log SHA-256 |
|---|---:|---:|---|---|---|---|
| 3 (short path, 1st) | 1 | 10s | 6.69 / 5.99 GB | `block_design` (`create_bd_design`) | `couldn't read file ".../Vivado/data/ip/xilinx/roe_framer_v3_0/automation/auto_utils.tcl": invalid argument` (BD 41-69); 4 such read errors in the log, including `.../Vivado/scripts/xguifrmwork/init.tcl` | `cd2be7e28c1881080ac2d50b8c17b31a185a206cb84db0f2330735b39e6d06da` |
| 4 (short path, 2nd) | 1 | 10s | 6.65 / 6.06 GB | `block_design` (`create_bd_design`) | `couldn't read file ".../Vivado/scripts/ipintegrator/gt_utils.tcl": no such file or directory` (BD 41-68) | `5c9f008f4957afe7a3c077a634d0e00178f887b1fd385ad707f4c7f444344289` |

All files named in these errors exist in the installation (`auto_utils.tcl` 124,546 bytes, `init.tcl` 369 bytes, `gt_utils.tcl` 178,194 bytes) and read normally from the shell. The failing file again changed from attempt to attempt. With a short path and more than 6 GB free, neither path length nor free memory explains the failure. Per the dispatch, no further attempt was made. No Vivado process remained, and the short output folder was deleted after its logs were kept out of git.

### Windows Defender status (read only, no setting changed)

* Microsoft Defender Antivirus is active: service, antivirus, real-time protection, on-access protection, IOAV protection and behaviour monitoring all enabled, running mode Normal; `DisableRealtimeMonitoring` False, `ScanAvgCPULoadFactor` 50.
* Exclusions (`ExclusionPath`, `ExclusionProcess`) cannot be read without administrator rights, so it is unknown whether the Vivado installation or `vivado.exe` is excluded.
* No threat detections in the last two days. The Defender operational log for the last three hours shows only health and signature events (IDs 1150, 1151, 2010): no detection, block or quarantine event.
* Conclusion: real-time scanning is enabled and can open the installation files while Vivado sources them, which fits intermittent "invalid argument" / "no such file or directory" reads of different files on each run. This is not proven, because Defender logs no event for a scan that does not detect anything. Confirming it needs an administrator to read the exclusions, or to test a run with the Vivado installation excluded. That is a security-setting decision outside this run.

## Results against PLAN Section 4.3

| Metric | Criterion | C2 reference (`4da1d20`) | Phase E |
|---|---|---:|---|
| Slice LUT | <= 23,182 | 22,999 | NOT_RUN |
| Slice FF | <= 16,967 | 16,640 | NOT_RUN |
| RAMB36E1 | <= 4 (`row_ram` one RAMB36E1, SDP) | 4 | NOT_RUN |
| DSP48E1 | <= 15 | 14 | NOT_RUN |
| WNS at 100 MHz | >= 0, 0 failing endpoints | +0.170 ns | NOT_RUN |
| WHS at 100 MHz | >= 0, 0 failing endpoints | +0.024 ns | NOT_RUN |
| DRC errors / latches / routing errors | 0 / 0 / 0 | 0 / 0 / 0 | NOT_RUN |

## Endpoint query and digests

* Post-route endpoint query (PLAN 4.1 run 2; C2 NOT_RUN item 1; Gate 4 of C deferral of the PK/bypass endpoint queries): NOT_RUN, no routed checkpoint. A read-only query script was prepared out of git for the next run. It covers collector to `hmax_q`, `csr/a_o` to `csr/phase_q`, VAL2 sums to `phase_q`, into `c_sum_v2_q`, `csr/pk_sts_reason_o`, `csr/wg_sts_reason_o`, all `csr/pk_*` and `u_pool_pack` registers (setup and hold), the `row_ram` RAMB36E1 attributes and the `u_window_gen` LUTRAM count.
* SHA-256 of `zedboard_soc_wrapper.bit`, `zedboard_soc_wrapper.xsa` and `ps7_init.tcl`: NOT_RUN, not produced.
* Optional OOC reference (PLAN 4.1 run 3): NOT_RUN.

## Status

The C2 implementation result on `4da1d20` (`C2_RESULTS.md` Section 5: 22,999 LUT, 16,640 FF, 4 RAMB36, 14 DSP, WNS +0.170 ns, WHS +0.024 ns, 0 failing endpoints) stays the latest routed evidence for this RTL. The Phase E final route, the endpoint queries and the BIT/XSA/`ps7_init` digests for A2 staging remain open. They need a working Vivado block-design step on this host (see the Defender status above).

## Host investigation, 2026-12-04 (after the lead decision)

Further checks on the block-design failure, no design, constraint or script change:

* A Tcl loop inside Vivado read 62 installed IP integrator and xgui files 1,240 times without an error.
* A reduced flow (project, block design, Zynq7 cell, automation, interconnect) passed 9 of 9 runs in fresh Vivado processes. Variants of the build prefix (with and without the part check, SystemVerilog sources, Verilog wrapper, constraints, compile-order update, thread setting) failed and passed in no repeatable pattern; each failure named a different installed file ("invalid argument" or "no such file or directory").
* The full build script failed at block design on every run: 4 more times, including from a short working directory.
* With Windows Defender real-time, on-access and IOAV protection turned off by the lead, the build failed again ("Failed to load feature 'ipintegrator'"), so Defender is not the cause. Protection was turned back on.
* After a host restart the build failed again at block design (`scripts/ipintegrator/utils.tcl`, "no such file or directory").
* No Vivado user initialization script and no Tcl or Xilinx environment override exist on the host.

The cause remains unknown. The next step is a repair of the Vivado 2025.1 installation before the deferred final route. The lead decision above stands.

## Final route, 2026-12-04: PASS

The lead ran the unchanged build command from an ordinary Command Prompt on the same host. It completed. Every earlier failure was a Vivado process started from an automated agent session, so the block-design failure is specific to that launch environment, not to the design, the script or the Vivado installation. **Block-design builds on this host must be started by the lead from an ordinary terminal.** Checkpoint queries without a block design run normally from an agent session.

* Revision `b752714` (RTL `4da1d20`), Vivado v2025.1 SW Build 6140274, `build_zedboard_soc.tcl -tclargs 100 <out>`.
* Result line: `ZEDBOARD_SOC_RESULT: status=PASS_BITSTREAM_AND_XSA_READY, freq=100MHz, setup=0.170ns, hold=0.024ns, LUT=29426, FF=16640, DSP=14, BRAM=4, DRC=0`. The script's LUT field counts LUT cells by prefix; Slice LUTs in the utilization report are 22,999.

| Metric | Criterion | C2 reference | Phase E final | Verdict |
|---|---|---:|---:|---|
| Slice LUT | <= 23,182 | 22,999 | 22,999 | PASS |
| Slice FF | <= 16,967 | 16,640 | 16,640 | PASS |
| RAMB36E1 | <= 4 | 4 | 4 (RAMB36E1 only) | PASS |
| DSP48E1 | <= 15 | 14 | 14 | PASS |
| WNS at 100 MHz | >= 0, 0 failing | +0.170 ns | +0.170 ns, 0 of 54,236 failing | PASS |
| WHS at 100 MHz | >= 0, 0 failing | +0.024 ns | +0.024 ns, 0 of 54,236 failing | PASS |
| DRC errors / latches / routing errors | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 (34,373 of 34,373 nets routed) | PASS |

### Endpoint queries (PLAN 4.1 run 2; Gate 4 of C deferral; C2 open item 1)

Read-only queries on the routed checkpoint, all with 0 failing paths:

| Query | Setup slack | Hold slack | Paths |
|---|---:|---:|---:|
| collector to `u_pool_pack/hmax_q` | 0.876 ns | 0.385 ns | 128 |
| bypass `csr/a_o` to `csr/phase_q` | 1.192 ns | 1.709 ns | 3 |
| VAL2 sums to `csr/phase_q` | 0.982 ns | 1.361 ns | 3 |
| into `csr/c_sum_v2_q` | 2.389 ns | 0.233 ns | 195 |
| into `csr/pk_sts_reason_o` | 0.196 ns | 0.789 ns | 9 |
| into `csr/wg_sts_reason_o` | 0.196 ns | 0.702 ns | 6 |
| into CSR `pk_*` registers | 0.196 ns | 0.168 ns | 195 |
| into `u_pool_pack` | 0.448 ns | 0.067 ns | 1,033 |
| design worst | 0.170 ns | 0.024 ns | — |

The "from `u_pool_pack`" query returned no path because the script passes an empty `-to`; it is a query limitation, and the paths into the pool registers above cover the block. LUTRAM: line buffer 960, command buffer 108 cells.

### Digests (for A2 staging; not loaded onto any board)

| File | SHA-256 |
|---|---|
| `zedboard_soc_wrapper.bit` | `1bb7021f32f810cb0b8cd488f2976e8ff9357e1ba305670f717e54efc0700685` |
| `zedboard_soc_wrapper.xsa` | `10dd37858b68a72f2338081e95e63be5635f63fc3825fc18de4f8b62f960cd4b` |
| `ps7_init.tcl` | `201e974807d65371f57914804803fbeff5f7cf964d129d42e576945e205bdce5` |
| `zedboard_soc_routed.dcp` | `9585abaeb190956468a900857e6cf01c2a77a5c8fe833f311d3e92baf133544c` |

The files are kept outside git in the local evidence archive with a SHA256SUMS list. No hardware server was opened and nothing was loaded.
