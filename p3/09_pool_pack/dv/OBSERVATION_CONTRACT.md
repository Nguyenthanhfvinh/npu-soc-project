# C3 qualification observations

Every event is sampled on the rising subsystem clock with active reset excluded. Bind actual events from the design and keep event identity through any adapter pipeline. An adapter must not synthesize an expected response from fixtures or from the separate review oracle.

| Observation | Contract |
|---|---|
| Collector, buffer write and emission read | Sample actual commits. Include padded packed collector lanes as prescribed by the VGU and fixed-MNIST fixtures. A read event pairs its returned word with its sampled request address and slot. Initialize row RAM to a documented poison pattern in simulation and exercise complementary consecutive jobs. |
| Horizontal hold, tile end and scratch write | Hold must be seen occupied in legal pooled work and empty at every tile end. A completed pooled job must observe every tile end. Scratch writes must occur in legal jobs and must be absent on rejected jobs. |
| Row emission, command and controller stage | Bind row start, slot, tile and NT, accepted command address and size, and independent WRITE_C active/silent state. Row start and first command may share an edge. Active WRITE_C must deassert outside the write phase. The controller cannot advance away from an emitting tile before the row's final successful HP0 B. Action retirements must match expected index, tile and kind, and an emitting WRITE_C cannot retire before that B. |
| Effective MMIO write | Bind the decoded write attempt, its address and data, and a separate committed-write indication. Correlate rejected busy START and blocked coefficient attempts with the request and observed phase. Validation staging antecedents use committed writes; blocked requests earn no credit. |
| RMW and abort | Expose the interval from beginning of a row-buffer RMW to its committed writeback. Record phase and outstanding bus condition at the effective abort event. Check normal DONE pulse/status continuously from the requested abort through recovery. |
| DMA cycle reference | Expose the independently decoded DMA write-command acquisition and completion edges for pooled and bypass transactions. Count cycles after acquisition through completion inclusive. The tap must come from actual command/ownership events and must not be an edge detector on the pending bit under test. Match the reference to both observed pending and LAST_DMA_WR, with HP0 activity as a secondary lower bound. |
| HP0 response status | Bind the legal response class at the real HP0 boundary. The protocol fault indication remains set until recovery. Stability properties always stay enabled. Mandatory legal-response READY properties require positive hits and clean counters, with explicit READY-drop controls. |
| Terminal status | Bind normal DONE level and pulse from actual status and terminal event. A successful job requires exactly one observed pulse. |
| PK reset, recovery, and reuse | Bind non-isolated controller soft-reset completion, isolation recovery acknowledgement, and accepted controller START independently of the pool. P76 and P77 sample the committed pool state at the rising edge after their acknowledgements. P78 samples the pre-edge pool state at the first collector word accepted after PK START. Bind physical slot ownership, horizontal hold, pending emission and pool coordinates, plus captured CSR geometry for the status readbacks. Coverage requires a dirty pre-edge sample for each cause in every unfiltered campaign. |

Qualification uses the runner's mandatory coverage mode. `+CHECK_BIND` also enables the observation checks for isolated peer controls without granting campaign credit.

For PK-F-02, observe actual COMPUTE and COLLECT launch pulses, background
completion and retirement, and the foreground retirement that can defer a
completed background report. The report identity comes from the real older
launch. The scoreboard independently enumerates the action identities and
checks the earliest missing index. Same-edge retirement and next COMPUTE
launch is legal only after actual completion on an earlier edge and
foreground retirement on that completion edge. COLLECT has a strict
deadline. Action counts and launch counts stay independently checked.

The main-CSR observation samples the wrapper-to-core transaction at its
acceptance edge. The extension observation samples the generated CSR issue
edge. P73–P75 count both independent staging paths and the four-cycle
validation window. Soft-reset and isolation effects become active in the
following cycle, when new private emissions are forbidden.

WRITE_C ownership comes from the controller stage and owner. Packed
collector data remains qualified by the captured output mode, and rejection
checks separately see all collector writes. The row-buffer read tuple comes
from the request address at the RAM wrapper input and is held to the response.
The hold-pending observation uses the parity of the pool input coordinate
for an in-range lane because the interface has no separate valid register.
The separate physical-clear check observes the held register itself.
