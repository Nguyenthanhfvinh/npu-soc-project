# C3 P76 reset-clear remediation

Baseline `a73f031`. The check and fixture revision is `2333845`. Production
RTL remains pinned at `4da1d20`. The
original P76 triggered on the pool's own `clear_w`. Removing a source of
that pulse also removed the obligation to check its effect. C3 now uses
controller and CSR observations independent of the pool clear.

## Requirement and timing

[`SPEC.md` PK-R-01 and PK-R-02](../SPEC.md#4-proposed-programmer-interface)
require stopping new emission, suppressing normal completion, draining
already offered or accepted transactions, and clearing pool state on
reset/recovery and before reuse. The physical observation checks row-buffer
ownership, horizontal hold register contents, pending emission and its slot,
current and tile-origin coordinates, the drained row-update pipeline and
the idle emission state. Captured PK geometry is checked separately at the
software-observed IDLE or recovered status. Normal job completion and ordinary
abort or error alone have no independent physical-clear deadline in these
clauses. Abort/error drain and no-DONE checks stay active. Recovery and later
PK reuse still have their own clear checks.

| Cause | Independent event at edge N | Sampling and liveness evidence |
|---|---|---|
| Non-isolated soft reset of active work | Controller reset completion handshake qualified by absence of isolation request | P76 reads the committed pool state at the next rising edge, before any new CSR action. The six existing directed aborts produce dirty pre-edge observations in smoke. |
| Isolation recovery | Controller recovery acknowledgement, observed independently of the pool | P77 reads the committed pool state at the next rising edge. `idle_recover_dirty_hold` finishes a 4x8, N=8 NONE job with nonzero hold data, isolates an idle controller, observes isolation ACK, and requests RECOVER before any new START. The earlier active isolation fixture remains required. |
| Accepted PK START | Controller accepted START pulse after descriptor validation | P78 samples pre-edge state when the pool takes its first collector word. Dirty state is recorded at START and counts only when the associated first word is observed. Consecutive PK jobs provide dirty STARTs. |

PK-R-02 does not specify a cycle count. The check uses reset completion and
recovery acknowledgement as the completion boundaries for clear-on-reset and
clear-on-recovery. Sampling on the next rising edge observes state committed
at the acknowledgement edge, before any state updates at the sampling edge.
A clear between accepted START and the first word can satisfy the before-reuse
clause. It cannot satisfy an earlier
acknowledged reset or recovery. The checks impose no particular clear pulse
or internal pipeline structure.

`C3_POOL_DIRTY` has a separate required nonzero counter per cause. Each
counter requires a dirty pre-edge sample. Clear of an already empty pool
still checks the assertion and earns zero dirty-state credit. The TB and
qualification runner enforce this on unfiltered smoke and full-shard runs.
Filtered endpoint, fault, and peer runs exercise only their observed causes
and earn no campaign credit. No existing required bin was removed.

## Remaining SPEC decision

**OPEN: idle soft reset.** The existing CSR accepts `CONTROL.SOFT_RESET`
while IDLE, remains IDLE, and does not ask the controller to drain or raise
the reset-completion handshake. P76 consequently covers controller-acknowledged
resets of active work. PK-R-02 does not explicitly define a completion edge
for an idle CSR reset. The lead needs to confirm whether idle write acceptance
or its bus response is the clear boundary, or whether clear before reuse is
sufficient for this no-owner case. No exclusion or release credit is granted.
`npu_csr.sv:349` qualifies the reset request to an active engine.
`npu_pool_pack.sv:39` clears on synchronization clear or accepted START.
An isolated Questa probe completed `idle_recover_dirty_hold`, wrote `CONTROL.SOFT_RESET`, and read IDLE with no subsequent START. The pool-empty observation stayed 0 for the 16-cycle sample and the reset acknowledgement counter stayed 0. The later isolation recovery took the normal path. The raw trace is `idle-reset-probe/run_questa_smoke_s1_bp0.log`.

## Related antecedent audit

The inventory below groups all C3 properties and runtime event coverage by
how they become applicable. Only the old P76 used the very pulse whose
presence had to be proved to trigger its consequence.

| Properties or credit | Trigger and independent protection against lost activity |
|---|---|
| P0–P1, P8–P10, P20–P22, P44–P45 | Protocol stability starts at a presented VALID stalled by READY. AXI4/AXI4-Lite require the source to hold the offer from that point. Independent CSR transaction deadlines and expected HP0 transfer counts catch an offer that disappears before it starts. P22/P45 retain their approved conditional legal-response antecedent treatment and always-on stability checks. |
| P2–P6, P11–P19, P23–P37, P40–P41, P46–P52, P54, P71–P72 | Attribute, credit, payload and READY checks apply to a presented transaction or accepted beat. Expected CSR response, AW/AR/W, bytes and output accounting plus transaction deadlines require those events in legal work. P71/P72 require nonzero legal-response antecedents even in ideal runs. |
| P7, P38–P39, P42, P53, P55, P64, P68 | Always enabled or triggered by the testbench reset, expected reject/abort interval or CSR sample. The DUT output under check cannot remove the triggering obligation. |
| P43, P56, P63 | Actual DONE or IRQ triggers a causal/terminal check. Required terminal status, IRQ checks, a bounded completion wait and exact DONE pulse count catch absence. Abort and error paths independently forbid DONE. |
| P57–P61, P65–P66, P69–P70 | Actual tile end, buffer commit, emission/read or command starts the per-event obligation. Frozen expected collector and tile counts, buffer and read counts, emissions, commands and pending-final-B accounting catch missing events. P66 applies throughout the observed row emission through the independently scored final B. |
| P62, P67 | Observed silent WRITE_C or action retirement starts a local check. `CHK_SILENT_RETIREMENT`, `CHK_ACTION_COUNT`, action identity, and launch counts independently require the actions. |
| P73–P75 | Validation phase triggers the staging prohibition. Effective staging paths independently trigger the phase check. Required validation/main/extension antecedents, issued writes, timed checks and readback catch missing phase/staging observations. The existing forced write control remains required. |
| P76–P78 | Reset completion, recovery acknowledgement, or accepted START followed by the first accepted collector word triggers the check. Mandatory dirty-state witnesses catch a missing trigger in every unfiltered campaign. The pool state is the consequence and cannot suppress the assertion. |
| Runtime bins in `pk_tb_top.sv` | Abort, isolation, restage, retained staging, delayed B, BRESP, slot peaks and ping-pong credit are conditioned on observed events. Each required bin is compared to the frozen bin set and a missing observation fails. `pk_sts_clear_on_start` is credited only after its directed readback succeeds. The separately scored endpoint requires exactly 65,536 actions, and filtered jobs earn no campaign credit. |

The pinned DUT's local pool assertions (PK_B01, PK_B02, PK_B04, PK_F01,
PK_F02 in `npu_pool_pack.sv:162–175`) remain unchanged. Their predicates
check relationships within events and in-flight operations. They do not
establish the independent reset/recovery obligation. C3 requires actual
traffic, an exact action set, non-vacuous required bins and physical state
checks from the three independent cause bindings.

## Focused replay

`ORACLE_MANIFEST.md` refreezes 138 smoke and 170 full descriptors. The
independent review oracle reported zero descriptor mismatches on both
manifests. Its existing limitations are physical burst layout absent from
the manifest and masked expected C data in two legacy fixed-mode jobs per
campaign. This task ran smoke only.

All clean rows ran the refrozen 138-case smoke campaign at seed 1, ideal traffic. Each had native exit 0, exactly one PASS marker, no job, scoreboard or SVA errors, and no unexercised required antecedents.

| Simulator | Bank | Verdict | Required bins | P76/P77/P78 antecedents | Dirty reset/recovery/START |
|---|---|---|---:|---:|---:|
| Questa | single | PASS | 99/99 | 6 / 2 / 69 | 6 / 1 / 57 |
| Questa | pingpong | PASS | 102/102 | 6 / 2 / 69 | 6 / 1 / 57 |
| Verilator | single | PASS | 99/99 | 6 / 2 / 69 | 6 / 1 / 57 |
| Verilator | pingpong | PASS | 102/102 | 6 / 2 / 69 | 6 / 1 / 57 |

M05a–e use scratch RTL only. For M05a, M05b and M05c, the
`u_pool_pack.sync_clear_i` connection in `npu_top.sv:187` is respectively
`recovery_ack_o`, `reset_ack`, and `1'b0`. Other reset and recovery
connections remain intact. M05d removes only the START term of pool
`clear_w` in `npu_pool_pack.sv:39`. M05e substitutes a one-cycle delayed
reset-completion pulse on the same pool instance connection, leaving the
observed controller handshake untouched. These controls map to PK-R-01 and
PK-R-02 in [MUTATION_PLAN.md](../dv/MUTATION_PLAN.md).

M05f retains the captured CSR geometry on IDLE entry. M05g forces the emission FSM to WAIT when the other clear assignments execute.

| Control | Named diagnostic(s) | Questa counts | Verilator counts |
|---|---|---:|---:|
| M05a | `P_POOL_RESET_CLEAR` | KILLED (6) | KILLED (6) |
| M05b | `P_POOL_RECOVERY_CLEAR` | KILLED (1) | KILLED (1) |
| M05c | `P_POOL_RESET_CLEAR`, `P_POOL_RECOVERY_CLEAR` | KILLED (6 / 2) | KILLED (6 / 2) |
| M05d | `P_POOL_START_CLEAR` | KILLED (61) | KILLED (61) |
| M05e | `P_POOL_RESET_CLEAR` | KILLED (6) | KILLED (6) |
| M05f | `CHK_RESET_CAPTURED_GEOMETRY`, `CHK_RECOVERY_CAPTURED_GEOMETRY` | KILLED (6 / 2) | KILLED (6 / 2) |
| M05g | `P_POOL_RESET_CLEAR`, `P_POOL_RECOVERY_CLEAR` | KILLED (6 / 2) | KILLED (6 / 2) |

The scratch runner selects one variant per replay with `+P76_FAULT=<1..7>`. The same instrumented binaries pass smoke without a fault selected. They retain the pre-existing DUT `SVA_06_last_b` as a warning in scratch so a cascading START fault can reach the independent C3 result footer. No such warning appeared in the instrumented clean controls. All seven directed fault runs per engine returned native exit 0 and one FAIL marker with the named checker evidence above. Raw logs are `final-word/questa/controls/fault{1..7}.log` and `final/verilator/controls/fault{1..7}.log` under the scratch directory. These are focused controls and do not establish a per-requirement mutation score.

Host `test_run_dv.py` and `test_qualification.py` each passed three tests. The qualification controls reject a missing, duplicate or zero dirty-cause witness. The Questa peer suite `test_high_controls.py -v` passed 13 tests. A preliminary mock-runner invocation used Windows default TEMP. The recorded host reruns and all simulator builds used the D: scratch directory. The raw clean production smoke logs are `final-word/<sim>/<bank>/clean.log`.

Scratch scripts and cited logs are under the ignored `obj_dir/c3-p76`.
The audit scratch directory was left untouched. The 48-cell matrix,
endpoints and full per-requirement mutation campaign are **NOT_RUN** for
this remediation. No Gate 4 verdict is claimed.
