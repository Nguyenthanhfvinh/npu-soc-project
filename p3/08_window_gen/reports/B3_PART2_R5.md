# Window generator independent verification, B3 Part 2 R5

Gate 4 remains open for lead disposition. The production RTL is pinned to `94e31ee88eba671ce90f81879515f04d375ecdb0`. R1 through R4 remain immutable. The legal HP0 stall exclusion and mandatory READY counters retain the R4 terms.

## Reconciliation

"Closed" applies to the stated evidence scope. "Test needed" identifies an unverified check or a genuine mismatch. "Lead disposition" identifies a deviation, an approval, or evidence that requires a separately authorized stage.

R1 through R4 references below identify report sections and the underlying witnesses checked in the archived logs. To read the system evidence referenced below, use `git show 3696f36:p3/08_window_gen/reports/B_SYSQUAL.md`. The B2 production evidence is tied to the same RTL pin. [B2 report](B2_RESULTS.md) [R1](B3_PART2.md) [R2](B3_PART2_R2.md) [R3](B3_PART2_R3.md) [R4](B3_PART2_R4.md)

| Requirement or plan item | Disposition | Evidence and scope |
| --- | --- | --- |
| WG-T-01 / WG-T-02 integer bytes, pad, tap order and output edges | Closed | R4 full scoreboard compares per-lane scratch and C with the scalar oracle. Cases include the Cin sweep, `impulse0`–`impulse8`, VALID/SAME, and signed extrema. |
| WG-T-02 unsupported software operator fallback | F-07. Lead disposition | System qualification sections 4 and 5.2 cover option readbacks and legacy FC on the frozen workloads. The R5 host probe uses the extracted shipping selection function with synthetic metadata. It rejected non-3x3, too-narrow, mismatched and over-capacity descriptors, but selected WG for 33x33 SAME with M=1,089. The probe covers the predicate alone, outside the frozen dispatch dataset. |
| WG-T-03 / WG-V-01 action limit | Closed for directed witnesses | Directed `action_below`, `action_max`, `action_above` use the same Q=10 and legal independent operand regions. They check 65,024, 65,536 and 69,632 actions, respectively. Legal probes abort after the first AR and read back the admitted action count. Ordinary jobs still exercise terminal count. |
| WG-A-01 physical consume tuple | Closed for focused witnesses | R4 checks ordered A commits, launch bank parity, B readiness and independent C data. R5 also scores bank and word addresses, exact A/B payloads and read counts in six focused replays. Full matrix private-monitor coverage remains unclaimed. |
| WG-A-02 padded lanes and tails | Closed | R4 `tails0`–`tails7`, VALID straddle, lane masks and direct-convolution C. System §3.2 additionally checks four physically packed C spans and zero padded lanes. |
| WG-A-03 exact ready and poisoned holes | Ready and focused hole-read observation closed | R2 `CHK_A_READY_VK` caught early A publication with 2/64 words. R4 full covers every vk. WG-A-03 leaves holes without specified scratch value or read, while the verification plan asks for a poisoned-hole read check. R5 checks no out-of-vk RAM reads in six focused replays by scoring the read address. |
| WG-A-04 A/B readiness, consume identity and accumulator clear | Readiness, focused consume identity and clear closed | R2 `CHK_B_READY_VK` detects premature publish, `CHK_COMP_NEEDS_READY` checks launch prerequisites, and the oracle compares multi-chunk C without duplicated clear. R5 checks the latched consumption bank and clear-at-first-chunk in six focused replays. |
| WG-A-04 final C B response | Closed for directed witnesses | `final_b` holds the final completion response for 20 cycles. The checker requires the successful transfer by completion, and the negative control presents a premature completion event to the same checker. P4 SVA also checks terminal B. |
| WG-F-01 private row boundaries and accepted R attribution | Private boundaries closed for directed witnesses. R attribution remains partial | Directed private-command monitor checks every observed start, length and row stopping point, including phased, 512-byte, 1,024-byte and page-start cases. R4 checks the AR beat multiset and resulting data. System §3 checks total R handshake bytes against AR bytes. Per-operand R payload attribution independent of the DDR model remains open. |
| WG-F-02 exact B/C order and AXI ownership | Closed for the matched address/length witnesses | Compare each accepted B AR and C AW address and length in channel order at matched options. R4 TME copy and ownership monitors cover contention and read credits 0–4. Legacy cross-revision replay below supplies the pre-WG trace comparison. |
| WG-C-01 WG-off trace, action timing and FC | Closed for both memory modes | Fresh Questa replay compares the pinned pre-WG revision against B2 with identical stimuli. B2 §3.3 and R4 fresh legacy runs independently passed WG-off regressions. System §5.2 reports exact MNIST FC cycles at ideal/stalled memory, WG bypass enabled for FC, plus 100/100 logit parity across eight cells. |
| WG-C-02 output/option cross, physical padding and fixed independent reference | Mode cross and padding closed. Fixed oracle scope bounded | R4 all 16 WG x VGU x trim x pipe combinations score independent C for raw/VGU. System §§3.2 and 5.2 compare full packed C spans and independent MNIST accuracy/logits across raw/fused options. Fixed-mode independent accumulator-to-all-physical-bytes oracle in the B3 harness still needs a test or explicit reliance on system evidence. |
| WG-C-02 bad active and inactive coefficient | Closed for directed witnesses | `vgu_m0_bad` and `vgu_shift_bad` exercise bad active channel 0. `vgu_inactive_bad` corrupts the first inactive channel. A valid control and reject-scoreboard negative control delimit the test. |
| WG-C-03 action advances and counter reconciliation | Private-index and named counters closed for directed witnesses | R4 checks terminal index against the independent formula. R5 samples the online index around private row traffic and reconciles LAST_TOTAL, LAST_RD and LAST_OVERLAP with job edges and physical ownership/compute observations. R5 focused consume replays check all observed advances and their terminal count. Independent stage-kind attribution remains open. |
| WG-I-01 adjacent decode and old hardware | Closed for the directed CSR witnesses | B2 section 3.2 recorded SLVERR for unmapped 0x260C. R5 explicitly checks 0x25FC SLVERR, the WG enable-bit probe and capability decode on pre-WG and current RTL. System qualification section 4 records the host explicit WG refusal exit 16 with no output and DMA option capability negatives. |
| WG-I-02 staging and isolated START | Focused replays closed. Full field and phase cross open | R4 `restage_busy` checks geometry staging, busy START reject, old job C parity and staged readback. R5 submits START after isolation acknowledgement in both Questa bank modes. Reject and no-new-work checks pass. R5 confirms the next START uses the staged invalid geometry and rejects without new work. Exhaustive field and phase combinations remain open. |
| WG-V-01 additional B/C spans | Closed for directed witnesses | R5 tests the last legal byte and one beat over the aperture on B or C in raw and packed modes. R4 `single_address` covers B/C overflow, aperture, alignment and pairwise overlap. |
| WG-V-02 address arbitration | Closed. Prior RTM entry stale | Lead approved geometry followed by per-operand alignment then wrap, overlap and aperture. R4 ran 11 mixed cases in each bank/simulator. The archived `replay_questa_mixed_address_pp1_s1_bp1.log` and matching Verilator log score both error and reason with zero scoreboard errors. No reinterpretation of priority remains pending. |
| WG-R-01 abort, response errors and correctly terminated malformed read | Closed for enumerated witnesses | R4 24-offset abort sweep, phase-reset suite, SLVERR, wrong RID and early/late RLAST cover no DONE, quiet abort or HOLD and scored successors. Truncated early RLAST follows the lead-approved hard-reset limitation. |
| WG-R-01 unsolicited R/B and malformed-B stall | B stall covered. Unsolicited HOLD interpretation needs lead disposition | R5 checks one credited discard per direction and independent successor, and issues premature B before WLAST. The B stability control corrupts the held payload only during active stall. A second stimulus adds one offer at the low-BREADY sample without changing any property or threshold. |
| WG-R-02 epoch invalidation | Closed for exercised cases | R4 complemented jobs reuse addresses and compare scratch/C after abort and fault. M10 triggers `CHK_EPOCH_CLEAR` by leaving stale row/partial/readiness state, and M30 exercises pending commit suppression on abort. |
| WG-S-01 actual layer modes and FC | Closed for frozen workloads | System §3.1 shows all four RTL cell option readbacks with FC WG off, and §3.2 records exact byte counts and SHA-256 per raw/VGU boundary and four packed spans. System §§4–5 give all eight host cell control readbacks, equal 1,000 logits and argmax at 771 correct, and MNIST 100-image parity. |
| WG-S-02 publish, ownership, suffix, abort/retry and prep | Partial. Hardware-order evidence needs lead disposition | Shipping `stage_compact_input` copies NHWC, zeros the rounded suffix, then calls the barrier under prep. The ARM driver maps it to a DSB. R4 poisons the suffix, exercises busy staging and abort/retry. System §6.5 prep is modeled. These facts do not establish a live processor-side publish/START/DONE/drain trace or measured prep. |
| WG-P-01 B-D11 and B-D12 | Traffic and routed B2 ceilings closed. Board performance NOT_RUN | System §§6.1–6.4 show matched traffic and zero expansion writes, saving 993.0 KiB/image D2-off and 743.0 KiB/image D2-on. B2 §4 tabulates +2,246 LUT, +852 FF, +0 RAMB36, +1 DSP, WNS +0.124 ns and WHS +0.065 ns, DRC 0 and actual RAM inference. Board mean, P95 and prep wall-clock remain separately authorized. The plan's single 921,600-byte threshold is superseded by the Gate B two-control decision. |
| R4 readiness and plan steps 1–5 | Lead disposition | The B1-era PENDING status is historical. B2 route and system-step evidence have the numerical scope above. Gate 3/3b property review and Gate 4 acceptance require the lead. No board authority follows here. |
| Independent protocol checker and at least 20 exercised checks | Local clean replay and all three fault controls passed | R4 exercised 20/20 Lite and 23/25 HP0 checks by mode. External checker conclusions are limited to actual independent local replays. The R4 malformed-B stall gap is treated separately above. |
| Per-requirement SVA and mutation wording | Lead disposition | The plan calls for approved per-requirement properties and an 85% Yosys score. R5 replays all 39 original source variants on each final checker. R4 sampled six independent Yosys leaf variants across the whole design. That sample cannot demonstrate a separate Yosys percentage per requirement. Obtain approval for the combined evidence or require wider per-requirement netlist sampling. |
| Planned waveform comparison | Lead disposition, NOT_RUN | No approved WaveJSON reference was found. Proposed reference set: border/wrap on `g02_t1p1`, q transition on `cin057`, multi-burst stall on `addr_pages`, `abort_mid`/restart and malformed read recovery. Define expected edges and tolerances from the spec for AR/R, row publication, bank ready, compute launch, terminal B, IRQ and isolation acknowledgement. Approve the reference set before comparison, or explicitly waive WaveJSON in favor of the scored events and preserved VCDs. |

## R5 evidence

Clean qualification matrix from one simulator slot. 48 PASS. 7,536 jobs in passing runs.

| Simulator | PP | BP | Seed | Smoke | Full |
| --- | --- | --- | --- | --- | --- |
| questa | 0 | 0 | 1 | PASS | PASS |
| questa | 0 | 0 | 2 | PASS | PASS |
| questa | 0 | 0 | 3 | PASS | PASS |
| questa | 0 | 1 | 1 | PASS | PASS |
| questa | 0 | 1 | 2 | PASS | PASS |
| questa | 0 | 1 | 3 | PASS | PASS |
| questa | 1 | 0 | 1 | PASS | PASS |
| questa | 1 | 0 | 2 | PASS | PASS |
| questa | 1 | 0 | 3 | PASS | PASS |
| questa | 1 | 1 | 1 | PASS | PASS |
| questa | 1 | 1 | 2 | PASS | PASS |
| questa | 1 | 1 | 3 | PASS | PASS |
| verilator | 0 | 0 | 1 | PASS | PASS |
| verilator | 0 | 0 | 2 | PASS | PASS |
| verilator | 0 | 0 | 3 | PASS | PASS |
| verilator | 0 | 1 | 1 | PASS | PASS |
| verilator | 0 | 1 | 2 | PASS | PASS |
| verilator | 0 | 1 | 3 | PASS | PASS |
| verilator | 1 | 0 | 1 | PASS | PASS |
| verilator | 1 | 0 | 2 | PASS | PASS |
| verilator | 1 | 0 | 3 | PASS | PASS |
| verilator | 1 | 1 | 1 | PASS | PASS |
| verilator | 1 | 1 | 2 | PASS | PASS |
| verilator | 1 | 1 | 3 | PASS | PASS |

### Directed cases

The directed replays passed 164/168. The four failed two-offer premature-B cases and fault chains are preserved below. The original negative-control set detected 20/22. All 40 R4 supplemental replays listed below passed. The boundary-discard witnesses observed a single suppressed response in the injected direction, continued with exact C output and recovered a clean response history after soft reset. They also observed HOLD=0. WG-R-01 needs lead disposition on whether a violation consumed by the boundary must raise a core HOLD. This R5 check establishes discard behavior only.

| Case | Questa single | Questa ping-pong | Verilator single | Verilator ping-pong |
| --- | --- | --- | --- | --- |
| unsolicited_r | PASS | PASS | PASS | PASS |
| after_unsolicited_r | PASS | PASS | PASS | PASS |
| unsolicited_b | PASS | PASS | PASS | PASS |
| after_unsolicited_b | PASS | PASS | PASS | PASS |
| premature_b | FAIL | FAIL | FAIL | FAIL |
| after_premature_b | PASS | PASS | PASS | PASS |
| final_b | PASS | PASS | PASS | PASS |
| row_phase | PASS | PASS | PASS | PASS |
| row_512 | PASS | PASS | PASS | PASS |
| row_1024 | PASS | PASS | PASS | PASS |
| row_page | PASS | PASS | PASS | PASS |
| vgu_m0_bad | PASS | PASS | PASS | PASS |
| vgu_shift_bad | PASS | PASS | PASS | PASS |
| vgu_inactive_bad | PASS | PASS | PASS | PASS |
| vgu_valid | PASS | PASS | PASS | PASS |
| b_last_raw | PASS | PASS | PASS | PASS |
| b_out_raw | PASS | PASS | PASS | PASS |
| b_last_packed | PASS | PASS | PASS | PASS |
| b_out_packed | PASS | PASS | PASS | PASS |
| c_last_raw | PASS | PASS | PASS | PASS |
| c_out_raw | PASS | PASS | PASS | PASS |
| c_last_packed | PASS | PASS | PASS | PASS |
| c_out_packed | PASS | PASS | PASS | PASS |
| trace_raw_trim0_pipe0_wg0 | PASS | PASS | PASS | PASS |
| trace_raw_trim0_pipe0_wg1 | PASS | PASS | PASS | PASS |
| trace_raw_trim0_pipe1_wg0 | PASS | PASS | PASS | PASS |
| trace_raw_trim0_pipe1_wg1 | PASS | PASS | PASS | PASS |
| trace_raw_trim1_pipe0_wg0 | PASS | PASS | PASS | PASS |
| trace_raw_trim1_pipe0_wg1 | PASS | PASS | PASS | PASS |
| trace_raw_trim1_pipe1_wg0 | PASS | PASS | PASS | PASS |
| trace_raw_trim1_pipe1_wg1 | PASS | PASS | PASS | PASS |
| trace_packed_trim0_pipe0_wg0 | PASS | PASS | PASS | PASS |
| trace_packed_trim0_pipe0_wg1 | PASS | PASS | PASS | PASS |
| trace_packed_trim0_pipe1_wg0 | PASS | PASS | PASS | PASS |
| trace_packed_trim0_pipe1_wg1 | PASS | PASS | PASS | PASS |
| trace_packed_trim1_pipe0_wg0 | PASS | PASS | PASS | PASS |
| trace_packed_trim1_pipe0_wg1 | PASS | PASS | PASS | PASS |
| trace_packed_trim1_pipe1_wg0 | PASS | PASS | PASS | PASS |
| trace_packed_trim1_pipe1_wg1 | PASS | PASS | PASS | PASS |
| action_below | PASS | PASS | PASS | PASS |
| action_max | PASS | PASS | PASS | PASS |
| action_above | PASS | PASS | PASS | PASS |

### Directed negative controls

| Simulator | Case | Control | Verdict |
| --- | --- | --- | --- |
| questa | unsolicited_r | unsolicited_r | DETECTED |
| questa | unsolicited_b | unsolicited_b | DETECTED |
| questa | premature_b | b_stability | MISSED |
| questa | final_b | final_b | DETECTED |
| questa | row_phase | row | DETECTED |
| questa | row_phase | action_index | DETECTED |
| questa | row_phase | perf | DETECTED |
| questa | action_max | action_limit | DETECTED |
| questa | vgu_m0_bad | coefficient | DETECTED |
| questa | b_out_packed | span | DETECTED |
| questa | c_out_raw | span | DETECTED |
| verilator | unsolicited_r | unsolicited_r | DETECTED |
| verilator | unsolicited_b | unsolicited_b | DETECTED |
| verilator | premature_b | b_stability | MISSED |
| verilator | final_b | final_b | DETECTED |
| verilator | row_phase | row | DETECTED |
| verilator | row_phase | action_index | DETECTED |
| verilator | row_phase | perf | DETECTED |
| verilator | action_max | action_limit | DETECTED |
| verilator | vgu_m0_bad | coefficient | DETECTED |
| verilator | b_out_packed | span | DETECTED |
| verilator | c_out_raw | span | DETECTED |

### B and C trace comparisons

| Simulator | PP | Pair | Baseline events | WG events | Order | Swapped sequence |
| --- | --- | --- | --- | --- | --- | --- |
| questa | 0 | trace_raw_trim0_pipe0_wg | 180 | 180 | MATCH | DETECTED |
| questa | 0 | trace_raw_trim0_pipe1_wg | 180 | 180 | MATCH | DETECTED |
| questa | 0 | trace_raw_trim1_pipe0_wg | 180 | 180 | MATCH | DETECTED |
| questa | 0 | trace_raw_trim1_pipe1_wg | 180 | 180 | MATCH | DETECTED |
| questa | 0 | trace_packed_trim0_pipe0_wg | 162 | 162 | MATCH | DETECTED |
| questa | 0 | trace_packed_trim0_pipe1_wg | 162 | 162 | MATCH | DETECTED |
| questa | 0 | trace_packed_trim1_pipe0_wg | 162 | 162 | MATCH | DETECTED |
| questa | 0 | trace_packed_trim1_pipe1_wg | 162 | 162 | MATCH | DETECTED |
| questa | 1 | trace_raw_trim0_pipe0_wg | 180 | 180 | MATCH | DETECTED |
| questa | 1 | trace_raw_trim0_pipe1_wg | 180 | 180 | MATCH | DETECTED |
| questa | 1 | trace_raw_trim1_pipe0_wg | 180 | 180 | MATCH | DETECTED |
| questa | 1 | trace_raw_trim1_pipe1_wg | 180 | 180 | MATCH | DETECTED |
| questa | 1 | trace_packed_trim0_pipe0_wg | 162 | 162 | MATCH | DETECTED |
| questa | 1 | trace_packed_trim0_pipe1_wg | 162 | 162 | MATCH | DETECTED |
| questa | 1 | trace_packed_trim1_pipe0_wg | 162 | 162 | MATCH | DETECTED |
| questa | 1 | trace_packed_trim1_pipe1_wg | 162 | 162 | MATCH | DETECTED |
| verilator | 0 | trace_raw_trim0_pipe0_wg | 180 | 180 | MATCH | DETECTED |
| verilator | 0 | trace_raw_trim0_pipe1_wg | 180 | 180 | MATCH | DETECTED |
| verilator | 0 | trace_raw_trim1_pipe0_wg | 180 | 180 | MATCH | DETECTED |
| verilator | 0 | trace_raw_trim1_pipe1_wg | 180 | 180 | MATCH | DETECTED |
| verilator | 0 | trace_packed_trim0_pipe0_wg | 162 | 162 | MATCH | DETECTED |
| verilator | 0 | trace_packed_trim0_pipe1_wg | 162 | 162 | MATCH | DETECTED |
| verilator | 0 | trace_packed_trim1_pipe0_wg | 162 | 162 | MATCH | DETECTED |
| verilator | 0 | trace_packed_trim1_pipe1_wg | 162 | 162 | MATCH | DETECTED |
| verilator | 1 | trace_raw_trim0_pipe0_wg | 180 | 180 | MATCH | DETECTED |
| verilator | 1 | trace_raw_trim0_pipe1_wg | 180 | 180 | MATCH | DETECTED |
| verilator | 1 | trace_raw_trim1_pipe0_wg | 180 | 180 | MATCH | DETECTED |
| verilator | 1 | trace_raw_trim1_pipe1_wg | 180 | 180 | MATCH | DETECTED |
| verilator | 1 | trace_packed_trim0_pipe0_wg | 162 | 162 | MATCH | DETECTED |
| verilator | 1 | trace_packed_trim0_pipe1_wg | 162 | 162 | MATCH | DETECTED |
| verilator | 1 | trace_packed_trim1_pipe0_wg | 162 | 162 | MATCH | DETECTED |
| verilator | 1 | trace_packed_trim1_pipe1_wg | 162 | 162 | MATCH | DETECTED |

### Response recovery chain

| Simulator | PP | Combined response-chain verdict | Scored legal successors |
| --- | --- | --- | --- |
| questa | 0 | FAIL | 3 |
| questa | 1 | FAIL | 3 |
| verilator | 0 | FAIL | 3 |
| verilator | 1 | FAIL | 3 |

### R4 supplemental suites rerun

| Case | Questa single | Questa ping-pong | Verilator single | Verilator ping-pong |
| --- | --- | --- | --- | --- |
| mixed_address | PASS | PASS | PASS | PASS |
| single_address | PASS | PASS | PASS | PASS |
| compat | PASS | PASS | PASS | PASS |
| faults | PASS | PASS | PASS | PASS |
| faults fault_early | PASS | PASS | PASS | PASS |
| faults fault_rid | PASS | PASS | PASS | PASS |
| resets | PASS | PASS | PASS | PASS |
| tme | PASS | PASS | PASS | PASS |
| ready_aux | PASS | PASS | PASS | PASS |
| abort_sweep | PASS | PASS | PASS | PASS |

### Directed failure diagnostics

| Simulator | PP | Case | First diagnostics |
| --- | --- | --- | --- |
| questa | 0 | premature_b | CHK_DIRTY_B_STALL_UNEXERCISED |
| questa | 1 | premature_b | CHK_DIRTY_B_STALL_UNEXERCISED |
| verilator | 0 | premature_b | CHK_DIRTY_B_STALL_UNEXERCISED |
| verilator | 1 | premature_b | CHK_DIRTY_B_STALL_UNEXERCISED |

### Malformed B third-offer replays

The two-offer stimulus reached HOLD without a B stall. Its focused VCD shows BREADY low one clock later, before isolation asserts. The three-offer stimulus puts a third malformed B beat on that edge. It changes only the responder stimulus, and uses the same final monitor, counter requirement and base RTL. Positive checks require actual stalled B with zero stability failures. A negative-control PASS means the existing stability checker reported the changed held payload.

| Simulator | PP | Replay | Verdict | Dirty B stall samples | P_B_STABLE hits/fails | Scored successors |
| --- | --- | --- | --- | --- | --- | --- |
| questa | 0 | positive | PASS | 1 | 1/0 | 0 |
| questa | 0 | negative | PASS | 1 | 1/1 | 0 |
| questa | 0 | recovery | PASS | 1 | 1/0 | 3 |
| questa | 1 | positive | PASS | 1 | 1/0 | 0 |
| questa | 1 | negative | PASS | 1 | 1/1 | 0 |
| questa | 1 | recovery | PASS | 1 | 1/0 | 3 |
| verilator | 0 | positive | PASS | 1 | 1/0 | 0 |
| verilator | 0 | negative | PASS | 1 | 1/1 | 0 |
| verilator | 0 | recovery | PASS | 1 | 1/0 | 3 |
| verilator | 1 | positive | PASS | 1 | 1/0 | 0 |
| verilator | 1 | negative | PASS | 1 | 1/1 | 0 |
| verilator | 1 | recovery | PASS | 1 | 1/0 | 3 |

### Consume, action advance and START observations

The six focused consumption replays checked 8,118 accepted A/B word pairs across the two bank modes. Isolation and next-staged-START witnesses are checked separately.

| Bank mode | Case | Check or control | Native exit | Replay marker | Witness or control verdict |
| --- | --- | --- | --- | --- | --- |
| 0 | g02_t1p1 | consume | 0 | PASS | PASS |
| 0 | cin057 | consume | 0 | PASS | PASS |
| 0 | g19_t1p1 | consume | 0 | PASS | PASS |
| 0 | g02_t1p1 | clear | 0 | FAIL | PASS |
| 0 | g02_t1p1 | a_data | 0 | FAIL | PASS |
| 0 | g02_t1p1 | b_data | 0 | FAIL | PASS |
| 0 | g02_t1p1 | bank | 0 | FAIL | PASS |
| 0 | g02_t1p1 | hole | 0 | FAIL | PASS |
| 0 | g02_t1p1 | advance | 0 | FAIL | PASS |
| 0 | ready_isolate | isolate | 0 | PASS | PASS |
| 0 | ready_isolate | isolate_negative | 0 | FAIL | PASS |
| 0 | restage_busy | stage | 0 | PASS | PASS |
| 0 | restage_busy | stage_negative | 0 | FAIL | PASS |
| 1 | g02_t1p1 | consume | 0 | PASS | PASS |
| 1 | cin057 | consume | 0 | PASS | PASS |
| 1 | g19_t1p1 | consume | 0 | PASS | PASS |
| 1 | g02_t1p1 | clear | 0 | FAIL | PASS |
| 1 | g02_t1p1 | a_data | 0 | FAIL | PASS |
| 1 | g02_t1p1 | b_data | 0 | FAIL | PASS |
| 1 | g02_t1p1 | bank | 0 | FAIL | PASS |
| 1 | g02_t1p1 | hole | 0 | FAIL | PASS |
| 1 | g02_t1p1 | advance | 0 | FAIL | PASS |
| 1 | ready_isolate | isolate | 0 | PASS | PASS |
| 1 | ready_isolate | isolate_negative | 0 | FAIL | PASS |
| 1 | restage_busy | stage | 0 | PASS | PASS |
| 1 | restage_busy | stage_negative | 0 | FAIL | PASS |

### Shipping selection predicate

The host probe scored 6 of 7 cases and exited 1. The oversized positive case reported expected bypass and actual WG selection. Reversing the valid SAME case expectation independently failed the control. Firmware and workload data are unchanged.

### Legacy trace and capability decode

Questa compared the pre-WG revision `bb5a551` with the B2 pin. Both sides omitted WG-only setup and terminal readback, then reseeded the AXI wait streams at accepted START. The payload comparison preserves each channel's order. The cycle comparison preserves the full merged trace with cycles relative to its first recorded event.

| Case | BP | Pre-WG run | Current run | Payload/order | Cycle timing | Events pre/current | Swapped trace |
| --- | --- | --- | --- | --- | --- | --- | --- |
| trace_raw_trim0_pipe0_wg0 | 0 | PASS | PASS | MATCH | MATCH | 5688/5688 | DETECTED |
| trace_raw_trim1_pipe1_wg0 | 0 | PASS | PASS | MATCH | MATCH | 5292/5292 | DETECTED |
| trace_packed_trim0_pipe0_wg0 | 0 | PASS | PASS | MATCH | MATCH | 5220/5220 | DETECTED |
| trace_packed_trim1_pipe1_wg0 | 0 | PASS | PASS | MATCH | MATCH | 4824/4824 | DETECTED |
| trace_raw_trim0_pipe0_wg0 | 1 | PASS | PASS | MATCH | MATCH | 5688/5688 | DETECTED |
| trace_raw_trim1_pipe1_wg0 | 1 | PASS | PASS | MATCH | MATCH | 5292/5292 | DETECTED |
| trace_packed_trim0_pipe0_wg0 | 1 | PASS | PASS | MATCH | MATCH | 5220/5220 | DETECTED |
| trace_packed_trim1_pipe1_wg0 | 1 | PASS | PASS | MATCH | MATCH | 4824/4824 | DETECTED |

| Capability probe | Response checks | Wrong capability expectation |
| --- | --- | --- |
| old | PASS | DETECTED |
| new | PASS | DETECTED |

### Local AXI protocol checker

| Case | Native exit | Accepted HP0/Lite witness counts | Checker flags |
| --- | --- | --- | --- |
| clean | 0 | 27/30 | None |
| lite_negative | 0 | 27/30 | LITE: 0000000000000000000000000000000000000200 |
| early_b | 0 | 12/33 | HP: 0000000000000000000000000000000100000000 |
| unsolicited_r | 0 | 156/31 | HP: 0000000000000000000080000000000000000000 |

### Source mutation and READY controls

| Simulator | Original variants killed | READY drops detected |
| --- | --- | --- |
| questa | 39/39 | 2/2 |
| verilator | 39/39 | 2/2 |

| Requirement | Questa kills | Verilator kills |
| --- | --- | --- |
| WG-A-01 | 2/2 (100%) | 2/2 (100%) |
| WG-A-02 | 3/3 (100%) | 3/3 (100%) |
| WG-A-03 | 3/3 (100%) | 3/3 (100%) |
| WG-A-04 | 5/5 (100%) | 5/5 (100%) |
| WG-C-01 | 2/2 (100%) | 2/2 (100%) |
| WG-C-02 | 2/2 (100%) | 2/2 (100%) |
| WG-C-03 | 2/2 (100%) | 2/2 (100%) |
| WG-F-01 | 2/2 (100%) | 2/2 (100%) |
| WG-F-02 | 2/2 (100%) | 2/2 (100%) |
| WG-I-01 | 3/3 (100%) | 3/3 (100%) |
| WG-I-02 | 2/2 (100%) | 2/2 (100%) |
| WG-P-01 | 2/2 (100%) | 2/2 (100%) |
| WG-R-01 | 4/4 (100%) | 4/4 (100%) |
| WG-R-02 | 3/3 (100%) | 3/3 (100%) |
| WG-S-01 | 2/2 (100%) | 2/2 (100%) |
| WG-S-02 | 2/2 (100%) | 2/2 (100%) |
| WG-T-01 | 3/3 (100%) | 3/3 (100%) |
| WG-T-02 | 2/2 (100%) | 2/2 (100%) |
| WG-T-03 | 2/2 (100%) | 2/2 (100%) |
| WG-V-01 | 2/2 (100%) | 2/2 (100%) |
| WG-V-02 | 2/2 (100%) | 2/2 (100%) |

| Source variant | Witness | Questa | Verilator |
| --- | --- | --- | --- |
| M01 | g02_t0p0 | KILLED | KILLED |
| M02 | g20_t0p0 | KILLED | KILLED |
| M03 | cin013 | KILLED | KILLED |
| M04 | g02_t1p1 | KILLED | KILLED |
| M05 | tails2 | KILLED | KILLED |
| M06 | tails1 | KILLED | KILLED |
| M07 | cin057 | KILLED | KILLED |
| M08 | cin031 | KILLED | KILLED |
| M09 | cin025 | KILLED | KILLED |
| M10 | epoch | KILLED | KILLED |
| M11 | addr_pages | KILLED | KILLED |
| M12 | g03_t1p1 | KILLED | KILLED |
| M13 | addr_ff8 | KILLED | KILLED |
| M14 | tails3 | KILLED | KILLED |
| M15 | legacy_raw | KILLED | KILLED |
| M16 | restage_busy | KILLED | KILLED |
| M17 | b_in_suffix | KILLED | KILLED |
| M18 | g04_t1p1 | KILLED | KILLED |
| M19 | tails4 | KILLED | KILLED |
| M20 | tails5 | KILLED | KILLED |
| M09B | cin025 | KILLED | KILLED |
| M09L | cin025 | KILLED | KILLED |
| M10P | epoch | KILLED | KILLED |
| M10F | epoch | KILLED | KILLED |
| M17G | e_empty_and_rowcap | KILLED | KILLED |
| M17D | e_misalign_a | KILLED | KILLED |
| M21 | g03_t0p0 | KILLED | KILLED |
| M22 | g28_t0p0 | KILLED | KILLED |
| M23 | g06_t0p0 | KILLED | KILLED |
| M24 | cin009 | KILLED | KILLED |
| M25 | legacy_raw_trim | KILLED | KILLED |
| M26 | g04_t0p0 | KILLED | KILLED |
| M27 | cin013 | KILLED | KILLED |
| M28 | g02_t0p0 | KILLED | KILLED |
| M29 | restage_busy | KILLED | KILLED |
| M30 | abort_sweep | KILLED | KILLED |
| M31 | e_mismatch_k | KILLED | KILLED |
| M32 | g05_t1p1 | KILLED | KILLED |
| M33 | legacy_raw | KILLED | KILLED |

## Gate 4 remaining decisions

- F-06 requires the lead to reconcile WG-R-01 with the boundary's unsolicited-response discard behavior. Traffic, completion and reset traces are retained.
- F-07 requires disposition of unsupported synthetic metadata in the internal firmware selection predicate. The frozen model dispatch and product qualification have narrower coverage.
- Remaining planned observations include independently attributed accepted R beats, retirement-kind attribution, the exhaustive staged-field and phase cross, and a fixed-mode physical-byte oracle in B3 or explicit reliance on system evidence.
- Lead review remains required for property approval, per-requirement mutation evidence and the proposed WaveJSON references or waiver. New netlist mutation, full WaveJSON comparison and board measurements were NOT_RUN in R5.

## Reproduction

Allocate fresh build and temp directories on the designated artifact volume. Set TEMP, TMP and TMPDIR for Windows and export TMPDIR and CCACHE_DIR into WSL through WSLENV path translation. Keep one simulator job active at a time.

```powershell
$dv = "p3/08_window_gen/dv"
python -B "$dv/run_subsystem.py" --build-dir <build> --jobs 1 --timeout 800
python -B "$dv/run_r5.py" --matrix <build> --out <replays>
python -B "$dv/run_r5_protocol.py" --matrix <build> --out <checker> --vendor-source <local-checker-source>
python -B "$dv/run_r5_burst.py" --matrix <build> --out <stalled-b>
python -B "$dv/run_r5_observations.py" --matrix <build> --out <observations>
python -B "$dv/run_r5_firmware.py" --out <host-probe>
python -B "$dv/mutate_subsystem.py" --baseline <build> --build-dir <mutants> --sim questa --jobs 1 --timeout 240
python -B "$dv/mutate_subsystem.py" --baseline <build> --build-dir <mutants> --sim verilator --jobs 1 --timeout 240
```

The wrapper self-test passed all eight controlled scenarios. The clean matrix matched the existing smoke and full fixture aggregates. The 42-case directed fixture digest also matched the updated manifest. No board activity, source changes to the pinned DUT, or tool downloads were performed. [Fixture manifest](../dv/ORACLE_MANIFEST.md)
