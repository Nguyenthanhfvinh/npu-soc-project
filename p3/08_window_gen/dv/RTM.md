# Window generator requirements traceability

Property IDs below are the numeric IDs in [wg_props.sv](tb/wg_props.sv). The adapter binds the public AXI/CSR interface and named scratch-A and compute observations declared in [wg_dut_stub.sv](stub/wg_dut_stub.sv). The scoreboard uses the frozen vectors and its own DDR model. Entries describe implemented checks and explicit evidence gaps. All DUT evidence and human property reviews are pending.

| Requirement | Property or scoreboard | Witness and remaining scope |
|---|---|---|
| WG-T-01 | P26 and `CHK_A_DATA` compare dense data as signed byte bit patterns | Extremes and irregular Cin. |
| WG-T-02 | P26 and scalar lane comparison cover tap order, border pad and VALID | Tap impulses, ramps and row crossings. Software fallback remains open. |
| WG-T-03 | P25/P33 on rejected START and P23 on accepted source reads | Directed capacity, height and width boundaries, full Cin sweep. Additional action-limit boundary cases remain open. |
| WG-A-01 | P26 and `CHK_A_ADDR/DATA/BANK_PARITY` | k boundaries, row crossing and same A for different N tiles. Tags are inferred by commit order, with compute consumption unobserved. |
| WG-A-02 | P26 and per-lane expected words | Spatial edges, all M/N residues and repeated A data. |
| WG-A-03 | P26/P29/P32, per-stage ordered scratch write comparisons and total commit count | Both bank modes and all final vk sizes in full. Compute-side hole read and exact ready boundary still need an observation. |
| WG-A-04 | P27–30 and P34 | Alternate-bank overlap, ready precedes launch, and duplicate ready check. B readiness, latched consume identity, accumulator clear, final C B-response ordering remain open. |
| WG-F-01 | P15/P17/P23 and `CHK_SRC_BEATS/ROW_ORDER` | Rounded source beat multiset, aligned span and page witnesses. Exact private command boundaries and accepted R attribution remain open. |
| WG-F-02 | P8–24, P47–53 and P55–56, C range and C/guard reconstruction | HP0 transfer attributes, write exclusion, TME contention and legal response readiness. Exact baseline B/C address order remains open. See the lead-approved legal-response exclusion below. |
| WG-C-01 | P54 and legacy A read bytes and C output | Reset default, probe and RAW→WG→RAW. Legacy trace/timing and FC parity remain open. |
| WG-C-02 | P24/P54, `CHK_B_BYTES/C_DATA/DIFF_C` and reject scoreboard | Raw, VGU and fixed modes, paired D2 and mixed settings. Full output/option cross, VGU unused bytes, fixed independent oracle and invalid coefficient case remain open. |
| WG-C-03 | `CHK_ACTIONS` and `CHK_B_BYTES/SRC_BEATS` | Check terminal index and count. Private refills, per-cycle action index and performance counter reconciliation remain open. |
| WG-I-01 | P0–7/P35–46/P54 and `csr_checks` | Reset, reserved bits, read-only fields, partial access and idle probe. Unsafe or unimplemented adjacent decode response and fallback to old hardware need explicit checks. |
| WG-I-02 | P54, staged CSR reads, normal output and `CHK_BUSY_START_REJECT` | `restage_busy` checks staging and active C. Isolation START and exact next active descriptor/concurrency need further sequences. |
| WG-V-01 | P23–25/P33 and inclusive span/error scoreboard | Aperture edge, rounded suffix, wrap, alignment and overlap. Corrected legal adjacent-source fixture is frozen. Additional B/C boundary cases and DUT evidence remain open. |
| WG-V-02 | P25/P33 and `CHK_REJECT_STATUS/IRQ/QUIET`, error and reason | 26 reject cases per campaign, including priority conflicts. Arbitration of combined wrap and cross-operand misalignment is open. |
| WG-R-01 | P8–10, P31, P47–48 and P55–57, plus abort, fault and recovery scoreboards | Phase resets, soft abort, SLVERR and malformed RID/RLAST with isolation recovery. Truncated early RLAST requires safe HOLD and hard reset. Correct successors exercise legal R/B after recovery. Unsolicited response injection remains open. |
| WG-R-02 | P28/P31/P57, per-word/C oracle and recovery scoreboards | Back-to-back and post-abort complements at the same buffer. Post-fault and post-reset successors independently check scratch/C scoring and legal R/B receipt. |
| WG-S-01 | CSR probe and expected synthetic C values at the subsystem boundary | Firmware capability fallback, staging each real layer, FC and complete image tests remain open. |
| WG-S-02 | Descriptor/options readbacks before START and static DDR fixture | Driver barriers, CPU ownership and prep-time accounting require system evidence. |
| WG-P-01 | P24 and source/B/write byte counts in synthetic jobs | B-D11 matched full workloads, performance metrics and B-D12 routing evidence are NOT_RUN. |

WG-C-03 and software/system properties lack dedicated SVA in Part 1. The table identifies the existing scoreboard coverage without implying equivalence to the missing properties. Every property in the checker includes an antecedent cover and an execution counter. See [coverage witnesses](COVERAGE.md) for conditional cover requirements.

## AXI clause map

Part 1 established the clause map below. The integrated checker includes 20 Lite interface properties and 27 HP0 protocol or profile properties, including properties of the testbench peer and 4-state sanity. R3 reports exercised counts per run, and R4 retains the two READY counters as mandatory. Integration with the project-pinned protocol checkers remains open. The clause references use ARM IHI 0022H (ID040120). [AMBA AXI and ACE Protocol Specification](https://developer.arm.com/-/media/Arm%20Developer%20Community/PDF/IHI0022H_amba_axi_protocol_spec.pdf)

| Property IDs | Basis and observable |
|---|---|
| 0–1, 35–37 and 8–10, 47–48 | A3.2.2 and B1.1. VALID and payload hold for a stalled Lite or HP0 channel. |
| 2–3, 42–44 | A3.3/A3.3.1 and B1.1. Lite response only after the corresponding accepted request parts. |
| 4–5 | A3.4.5 and B1.1. Response encodings narrowed to the subsystem decode profile. |
| 6–7, 38–41, 45–46 and 20–21, 49–52 | A2, A3.2 and B1.1. Known active fields and handshake signals are simulation hygiene checks. |
| 11–18 | A3.4.1. INCR, alignment, size, burst length and 4 KiB boundary, with stricter WG-F-02/DMA profile limits. |
| 19 | A3.2.2 and A3.4.3. WLAST matches the accepted AW length. |
| 22, 53 | A7.2 exclusive access and A3.4.5 responses. Non-exclusive profile. |
| 23–25 | WG-F-01/02 and WG-V-01/02 profile bounds and quiet rejection. |

P55 and P56 assert READY on legal solicited offers. A malformed offer invalidates both channels' legal-response classification until acknowledged recovery or hard reset. SLVERR with correct framing is a legal AXI response. The lead excludes legal-response stall antecedents from the matrix gate. P47 and P48 remain active for all stalls. The fault suite checks the observed malformed-drain R stall directly. R3 formal evidence is bounded at depth 16 for both NPU modes and proves TME on the two-state model. [Lead decision](../GATE_B_DECISIONS.md)

Bring the adapter up without reading RTL behavioral logic into the oracle. Use only integration metadata for binding and record any mismatches with the immutable stimulus and expected outputs.
