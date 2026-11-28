# P2-05 assertion obligations in the RTL

| Obligation | Implemented checks / directed evidence | Remaining boundary |
|---|---|---|
| SVA-01 | offered VALID/payload holds through READY/reset; RTL test04 | Liveness needs target fairness |
| SVA-02 | single controller owner; completion requires OWNED; no same-edge accept/complete; tests04/05 | No external completion token port; routing is direct wires |
| SVA-03 | abort completion cannot generate stage; burst after abort terminates; tests04/05/06/07 | Permanent stalls require isolation |
| SVA-04 | independent AR/AW/W stability; aligned/burst/page geometry; all four AW/W orders in test03 | Full protocol VIP and arbitrary IDs deferred; selected fixedID0 |
| SVA-05 | B retirement follows AW/allW; exact RLAST/RID failure forces protocol fault and no success; tests06/07/08 | Target is testbench responder, not board DDR |
| SVA-06 | final successful B observed and final index before DONE; tests01/05/07 | All environment schedules not formally proven |
| SVA-07 | each PE a/b/valid/acc, skew registers, SRAM read response and issue counters hold on CE0; zero invalid lanes and retained chunk sums checked by independent golden test01/03 | Primitive-specific clock gating/timing deferred |
| SVA-08 | complete A/B before COMPUTE; all chunks before COLLECT; all32 words before WRITE_C | Synchronous generic RAM contract |
| SVA-09 | pre-edge STATUS; completion set dominates W1C; pending/mask IRQ equation; test09 | Real PLIC/cache ordering deferred |
| SVA-10 | FAULT_HOLD remains until qualified hardware recovery; test08 attempts W1C/START/reset/early RECOVER | Hardware proof pins must be produced by fabric supervisor |
| SVA-11 | cap/index bounds; snapshot stable while owned; independent21 START checks cover overflow/overlap/range/precedence | Selected physical48-bit wrapper integration deferred |
| SVA-12 | recovery needs isolation/request/suppression; source VALID clamped after ACK; outstanding counters and owner reset through supervisor; test08 | Authentic interconnect/reset producer and no late physical write require SoC-level evidence |
| SVA-13 | scratchpad bank never written while the compute engine reads it; background compute keeps ownership; read bank stable during a background compute; every background compute counted before DONE; controller lockstep against the frozen R1 controller with `ENABLE_PINGPONG=0`; `tb/npu_controller_tb.sv`, tests01/03/05 on multi-chunk vectors | Behavioural engine models in the controller testbench; overlap across tiles not implemented |

All12 P2-05 groups and SVA-13 contain executable SVA; local PE/skew/RAM/DMA assertions supplement
the top monitor. Covers identify offer stalls, CE holds, completion and recovery.
Merged Verilator coverage is execution evidence, not an assertion waiver or
full functional coverage closure. No claim of completed physical SVA-12 proof.
