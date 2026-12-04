# P2-04 Live Integration — INT-01 to INT-09

**Python gate: PASS in normal and `-O` modes, 9/9, none skipped.** This gate connects the implemented models; it is not an RTL sign-off or proof of hardware isolation. P2-05 has not been implemented in this change.

Before this change the repository had no table assigning the names INT-01…INT-09. The table in section 3 defines nine test groups for this gate, traced to the existing P2-04 checklist; it is not treated as an ID set from an external document that has not been provided.

## 1. Implemented

- [controller_fsm_live_integration.py](controller_fsm_live_integration.py): an adapter that receives jobs through the real CSR, lets the P2-04 FSM decide stage acceptance, forwards payloads to the implemented engines and returns completions from the engine results.
- [test_controller_fsm_live.py](test_controller_fsm_live.py): nine INT groups, with many subcases and real GEMM data; FSM/DMA are not mocked and SKIP is not used in place of dependencies.
- [tests/test_live_integration.py](tests/test_live_integration.py): adds these same nine groups to the existing discovery command. The P2-04 discovery total is **51 tests = 42 R1 unit + 9 INT**; running INT separately does not add nine other tests.
- Normal and optimized text/JSON logs are in `reports/P2_04_LIVE_INT_RESULTS*`; baseline/discovery logs and checksums were updated in P2-04.

The R1 FSM source and the P1/P2-01/02/03 packages are unchanged. No FSM, DMA, multiplier or fake memory was added to replace them.

## 2. Binding and ownership

| Component used directly | Actual role in the adapter |
|---|---|
| `controller_fsm_reference.Controller` | Generates stages on demand; holds VALID/ownership; decides acceptance, QUIESCE, FAULT_HOLD and the recovery gate |
| P2-01 `CSRController`, `Request`, `Completion`, `stage_interface.describe` | MMIO, snapshot/RAM validation, IRQ/W1C, action index/job count and ABI payload forwarding |
| P2-02 `TileWave` | PRIME, skew/PE, CE freeze, INT32 accumulator and the real collector |
| P2-03 `DMASession`, `Signals`, `protocol_trace_check`, `ImageMemory` | AXI beat-level data/handshake, error/abort/quiesced, independent traces and the real DDR image |
| P1-03 packing/plan/golden | Independent oracle for all five action fields and all output bytes |

The CSR model still keeps its existing behavioral counters/plan to check the ABI view, but it does not dispatch work to the engines. Only the Action value returned by **FSM.step(ready=True)** creates a DMASession/begin_chunk. When READY is low, there is no new DDR or engine access. Each action must match both the live CSR action and the P1-03 plan before touching data; the token must match the engine's owner.

READ_A/B only commit the whole buffer to the scratchpad when the session succeeds, never a prefix of a failed stage. WRITE_C takes exactly the C returned by TileWave.collect_packed. Verification checks that DDR C was actually written per beat, A/B are unchanged, beat/command/index counts are correct and tokens are not duplicated. No atomic DDR write is replayed to pass the scoreboard.

A matching completion in RUN/QUIESCE is not injected from outside unless a real engine result exists. Stale/wrong-kind callbacks are sent only to check suppression; a matching callback in FAULT_HOLD goes through the original FSM and is not treated as isolation proof. Engines do not run on the acceptance edge; a stage cannot be accepted and completed on the same edge.

### MMIO and FAULT_HOLD

Each step uses CSRController.cycle with the real request and completion on the same edge, preserving pre-edge STATUS/START and set-dominant W1C. A soft reset is forwarded to the offered/owned stage before the engine advances that edge; no next burst/stage is issued.

FAULT_HOLD has no dedicated encoding in ABI 1.0. The adapter projects it onto **existing fields**: STATUS=BUSY|QUIESCE, IRQ_STATUS.ERROR=1, ERROR_CODE=5/6 for the corresponding DMA. For this binding, the adapter uses the CSR model's `_raise_error` and sets the QUIESCE phase; no offset, bit or error code is added. Because the fault source is still latched, W1C.ERROR is set again on the same edge and START/config are not reopened. This is a projection policy checked by INT-08, not a replacement CSR implementation.

`report_verified_isolation(True)` calls the **FSM's existing gate** with an external confirmation stimulus. It does not set DMASession.quiesced to True: the failed session still keeps protocol_fault/quiesced=False in the audit. Only on confirmation does the adapter drop the old ownership and synchronize ERROR or the IDLE reset to the CSR. INT-08 proves locking/release through this stimulus interface; it does not prove that the fabric has been isolated outside the hardware.

## 3. Acceptance matrix

| ID | Content and evidence |
|---|---|
| INT-01 | FC 1x10x1352: full tuples, 136 stages, 90 DMA sessions, packed golden C and beat counts; 3,430 internal + 6,052 DMA = 9,482 modeled cycles |
| INT-02 | CNN 676x8x9/425 stages; tail 17x19x65, 1x10x9, K=4096; MAC count, one clear per tile and every C padding lane equal to zero |
| INT-03 | READY hold does not dispatch the engine; a stale callback on the same acceptance is still accepted exactly once; CE holds RAM/skew/PE/acc; random/periodic/dependent AWREADY stalls and a base near the 4KiB boundary keep golden C |
| INT-04 | RRESP SLVERR/DECERR in READ_A/B: drains exactly one burst, code 5, does not commit the failed buffer, no subsequent COMPUTE or output writes |
| INT-05 | BRESP SLVERR/DECERR on a tile after the first: code 6, partial C is not rolled back but the inference is invalid; no DONE or next tile |
| INT-06 | Reset while VALID is not yet accepted, AR/R is stalled and compute is CE-held: keeps the offer/owner, drains the real stage/burst, then resets IRQ masks/counters; no new collector/store |
| INT-07 | Reset with W before AW, W stalled, final B not yet received and the collector accepted: keeps the correct ownership/handshake, no next burst or ghost DONE |
| INT-08 | Early/missing RLAST, including after an earlier RRESP error: keeps FAULT_HOLD and the owner; callback quiesced=True/W1C/START/reset do not re-arm on their own; only the explicit recovery gate releases |
| INT-09 | W1C/START/STATUS together with final B, pre-edge read and sticky mask/rejection; unproven callbacks are blocked; epoch after ACK/reset, stale callback together with a new handshake; action mutation before DDR and invalid START from the CSR |

The tests use the real classes (type identity is checked), actual bus traces, actual wave state and an independent golden. The payload change in one INT-09 subcase is only a mutation test to make sure the adapter rejects it before DDR; it does not replace the engines of the verification tests.

## 4. How to run and results

From the project root, Python 3.10+, standard library:

```powershell
python p2/04_controller_fsm_reset/test_controller_fsm_live.py -v
python -O p2/04_controller_fsm_reset/test_controller_fsm_live.py -v
python -m unittest discover -s p2/04_controller_fsm_reset/tests -v
python -O -m unittest discover -s p2/04_controller_fsm_reset/tests -v
python p2/04_controller_fsm_reset/test_against_p103.py -v
python -O p2/04_controller_fsm_reset/test_against_p103.py -v
```

| Suite | Normal | -O | Skip |
|---|---:|---:|---:|
| INT-01…INT-09 alone | 9/9 | 9/9 | 0 |
| P2-04 discovery, including 9 INT | 51/51 | 51/51 | 0 |
| P1-03 full tuple crosscheck | 5/5 | 5/5 | 0 |
| P2-01 Python/C baseline | 28/28 | 28/28 | 0 |
| P2-02 baseline | 38/38 | 38/38 | 0 |
| P2-03 baseline | 63/63 | 63/63 | 0 |

The normal/-O JSON records the result of each INT and the fingerprints of the source actually used; the text logs record the invocation, Python version and unittest output. The ABI generator and performance report --check must match. The P2-01/02/03 manifests are unchanged; the P2-04 manifest was regenerated.

## 5. Limits and remaining work

The **Python-level Live Integration** gate is closed within the scope above. The adapter does not call the old P2-03 runner to emulate results with a different FSM; it uses the real engines directly and lets the new FSM control acceptance.

The P2-02 collector is currently a batch function of 32 writes. The adapter keeps exactly that function and its cost of 32; one control step that executes the collector must not be interpreted as one physical SRAM clock. `cycles` is the harness's control-edge count; `modeled_cycles` is the DMA ledger + internal cost, not CPU/SoC end-to-end latency. Physical buffer port latency, a cmd/done RTL BFM and arbitrary AXI ID traffic remain out of scope.

An invalid START is blocked by the CSR before the sequencer owns the job; the FSM stays in IDLE and the IRQ/error of that request is managed by the CSR. The numeric API prepares DDR from a matrix; verify_result requires the job snapshot to match the prepared matrix. It is not a generic IOMMU/coherent host runtime.

RTL/SVA must preserve: offered VALID stays stable across reset; the owner token/handshake is not swallowed by stale callbacks; DONE only after the last B; FAULT_HOLD cannot be bypassed by W1C or timeout; isolation proof must come from the real interconnect/reset design. These obligations are in the MAS/checklist but have not been proven on RTL. There is no FPGA/timing/cache/IRQ routing sign-off, and P2-05 has not started.


## Technical cleanup — 2026-10-18

The active recovery API is now IsolationPins/isolation_edge, not report_verified_isolation(True). INT-08 additionally rejects wrong owner, absent isolation/request/suppression, zero-count without reset acknowledgement and interrupted qualification. Fresh WSL structured 9 INT/51 discovery/5 crosscheck records replace mutable logs; original report/log bytes are preserved in the cleanup before snapshot. Physical proof producer is still a SoC gate.
