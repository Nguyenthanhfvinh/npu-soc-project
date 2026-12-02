# Window generator requirements traceability

Property IDs below are the numeric IDs in [wg_props.sv](tb/wg_props.sv). The adapter binds the public AXI/CSR interface and named scratch-A and compute observations declared in [wg_dut_stub.sv](stub/wg_dut_stub.sv). The scoreboard uses the frozen vectors and its own DDR model. Entries describe implemented checks and explicit evidence gaps. Integrated DUT evidence is recorded in R1 through R5. Gate 3/3b property review and Gate 4 disposition remain with the lead.

| Requirement | Property or scoreboard | Witness and remaining scope |
|---|---|---|
| WG-T-01 | P26 and `CHK_A_DATA` compare dense data as signed byte bit patterns | Extremes and irregular Cin. |
| WG-T-02 | P26 and scalar lane comparison cover tap order, border pad and VALID | Tap impulses, ramps and row crossings. System qualification exercises legacy FC on the frozen workloads. R5 host predicate probes reject several unsupported shapes and select WG for synthetic M=1,089, pending F-07 disposition. |
| WG-T-03 | P25/P33 on rejected START and P23 on accepted source reads | Capacity, height and width boundaries and full Cin sweep. R5 exercises below, at and above the action limit. |
| WG-A-01 | P26 and `CHK_A_ADDR/DATA/BANK_PARITY` | Committed data and launch evidence span the matrix. Six focused Questa runs additionally score every observed scratch A/B read word and bank in both bank modes. |
| WG-A-02 | P26 and per-lane expected words | Spatial edges, all M/N residues and repeated A data. |
| WG-A-03 | P26/P29/P32, per-stage ordered scratch write comparisons and total commit count | Both bank modes and every final vk in full. R2 checks exact ready-at-vk. Six focused R5 runs score consumed address order and require no reads at or above vk. |
| WG-A-04 | P27 through P30, P34, ready/launch scoring and `CHK_R5_DONE_BEFORE_B` | Exact A/B readiness and launch prerequisites. R5 checks the consume bank and accumulator clear in focused runs and verifies completion with the final C B response delayed. |
| WG-F-01 | P15/P17/P23, source beats and `CHK_R5_PRIVATE_ROW` | R4 checks rounded source traffic and page witnesses. R5 observes private command starts, lengths and row ends. System qualification reconciles total accepted R bytes. Independent per-operand R attribution remains open. |
| WG-F-02 | P8–24, P47–53 and P55–56, C range and C/guard reconstruction | HP0 attributes, write exclusion, TME contention, read credits and legal READY. R5 matches all 32 paired B/C traces and passes the local checker clean replay and deliberate error controls. |
| WG-C-01 | P54 and legacy A read bytes and C output | Reset default, probe and RAW/WG/RAW. R5 compares pre-WG and current accepted traffic, payload and action timing in matched memory schedules. System qualification covers MNIST and CIFAR FC parity. |
| WG-C-02 | P24/P54, `CHK_B_BYTES/C_DATA/DIFF_C` and reject scoreboard | All 16 raw/VGU compatibility configurations and four system VGU packed spans. R5 covers active and inactive coefficients. Independent fixed-mode physical bytes in the B3 oracle remain open. |
| WG-C-03 | `CHK_ACTIONS`, `CHK_R5_PRIVATE_INDEX` and LAST counter scoreboards | Terminal formula in R4, private-index and LAST counters in R5, and one-step closed action counts in six focused consume replays. Independent attribution to every retirement kind remains open. |
| WG-I-01 | P0–7/P35–46/P54 and `csr_checks` | Reset, reserved bits, read-only fields, partial accesses and idle capability. B2 exercises unmapped 0x260C. R5 exercises 0x25FC and pre/post-WG capability decoding. Host explicit WG refusal exits 16 on absent capability. |
| WG-I-02 | P54, staged CSR reads, normal output and `CHK_BUSY_START_REJECT` | R4 checks staging and busy reject with the active C result. R5 rejects isolated START and confirms the next START consumes staged invalid geometry. Exhaustive field and phase crosses remain open. |
| WG-V-01 | P23–25/P33 and inclusive span/error scoreboard | R4 covers wrap, alignment, overlap, aperture and corrected rounded suffix. R5 checks B/C aperture endpoints in raw and packed modes. |
| WG-V-02 | P25/P33 and `CHK_REJECT_STATUS/IRQ/QUIET`, error and reason | WG geometry and address priority are scored against the lead-approved order. R4 archived mixed_address replays cover 11 mixed cases per simulator and bank. |
| WG-R-01 | Abort/fault scoreboards, P47/P48, P55 through P57 and unsolicited response controls | R4 covers phase resets, soft abort, SLVERR and malformed read recovery. R5 exercises malformed-B stall, held-B payload detection and recovery. Unsolicited R/B is discarded without HOLD, pending F-06 disposition. |
| WG-R-02 | P28/P31/P57, per-word/C oracle and recovery scoreboards | Back-to-back and post-abort complements at the same buffer. Post-fault and post-reset successors independently check scratch/C scoring and legal R/B receipt. |
| WG-S-01 | CSR probe and expected synthetic C values at the subsystem boundary | System qualification covers four CIFAR RTL cells, both MNIST output paths, FC fallback and frozen output parity. The R5 synthetic metadata predicate issue F-07 is outside that dataset. |
| WG-S-02 | Descriptor/options readbacks before START and static DDR fixture | Shipping code stages and zeros the rounded suffix before the ARM barrier. R4 covers suffix, staged writes and reset/retry. Live processor-side ordering and measured prep remain separate system evidence. |
| WG-P-01 | P24 and source/B/write byte counts in synthetic jobs | System qualification measures both B-D11 traffic pairs in simulation and zero expansion writes. B2 full-SoC route meets B-D12. Physical mean, P95 and prep wall-clock remain NOT_RUN. |

WG-C-03 and software/system properties lack dedicated SVA in Part 1. The table identifies the existing scoreboard coverage without implying equivalence to the missing properties. Every property in the checker includes an antecedent cover and an execution counter. See [coverage witnesses](COVERAGE.md) for conditional cover requirements.

## AXI clause map

Part 1 established the clause map below. The integrated checker includes 20 Lite interface properties and 27 HP0 protocol or profile properties, including properties of the testbench peer and 4-state sanity. R3 reports exercised counts per run, and R4 retains the two READY counters as mandatory. R5 reports the scope and outcome of the independent locally installed AXI protocol-checker replays. The clause references use ARM IHI 0022H (ID040120). [AMBA AXI and ACE Protocol Specification](https://developer.arm.com/-/media/Arm%20Developer%20Community/PDF/IHI0022H_amba_axi_protocol_spec.pdf)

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

R5 separates closed evidence, directed replay verdicts, remaining tests and proposed lead dispositions. See the reconciliation table for actual outcomes and the WaveJSON reference proposal. [R5 evidence](../reports/B3_PART2_R5.md)
