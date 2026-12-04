# B3 Part 1 approved corrections

The project lead approved OPEN-01 and OPEN-03 on 2026-12-02. The fixture correction is at `343783217f50014eb8ccbbffaa7c851e41318c1a`. The qualification runner and its regression are at `0615c19ea30466e649f37d0e54605844378af89c`. Both changes are on `Nguyenthanhfvinh/up-b3-dv`, based on `93ba0b1`.

The Part 2 integration target is B2 RTL `94e31ee88eba671ce90f81879515f04d375ecdb0`, recorded in handoff `803767cdc40b60a9a8896e9e2be27c21d0ddf2a0`. This follow-up used the handoff report to confirm the revision. The behavioral sources and independent golden calculation are those listed in the [oracle manifest](../dv/ORACLE_MANIFEST.md).

## OPEN-01 fixture correction

The DDR emitter reserves every rounded live allocation before adding guard words. During `--check`, it decodes the emitted file and compares the live compact or packed A, Packed-B and C initialization to their expected byte sequences, including the alignment suffix. The [historical fixture copies](../dv/oracle/history/93ba0b1/README.md) retain the original five files and SHA-256 values per campaign. The checker rejected both archived DDR images and accepted both corrected images. At `0x10010048` the eight bytes in increasing-address order are:

| Campaign | Archived | Expected and observed after correction |
|---|---|---|
| Smoke | `5a5a5a5a5a5a5a5a` | `7bc684beb5758b18` |
| Full | `5a5a5a5a5a5a5a5a` | `2e105903e82c0057` |

| Campaign | Jobs | Bins | Corrected vector aggregate SHA-256 | Corrected `b_after_suffix/ddr.txt` SHA-256 |
|---|---:|---:|---|---|
| Smoke | 75 | 91 | `bc7c83fdfb7978a818119355b0c99fd467f94c7bf6bb4f19e9c5186ca5560e45` | `5b406f39481e764debb022da77c5e2f6d21e57574070e546af883418f651d423` |
| Full | 239 | 270 | `8b21874fcf872f24b248e6be49427ca3c07272caf8149ad0a9307b8bc1d5f32a` | `8a7de68b35ccb3353dcdde4cd453b1d5ac0e89d321febf8d4f3b0b69cbd5aaa4` |

Manifest comparison found exactly one changed file digest per campaign, the adjacent case's DDR image. The oracle commands below exited 0. The original `dv/build/freeze` outputs were preserved.

```powershell
python -B p3/08_window_gen/dv/oracle/wg_oracle.py p3/08_window_gen/dv/build/approved_fixes --campaign smoke --check
python -B p3/08_window_gen/dv/oracle/wg_oracle.py p3/08_window_gen/dv/build/approved_fixes --campaign full --check
```

The following replay commands regenerated and checked both freezes before simulation. Questa 10.7c and WSL Verilator 5.032 each compiled for single-bank and ping-pong in both campaign invocations. Across the two campaigns, all 32 targeted `b_after_suffix` runs exited natively with 0 and produced the expected checker-failure marker, classified as `EXPECTED_STUB_FAIL`. Both wrapper commands exited 0. Each campaign × simulator × bank combination ran ideal seed 1 and randomized seeds 1, 2 and 3. Each run selected one job and found zero of 108 expected commits against the inert stub, with 157 scoreboard errors and 10 assertion failures. This establishes fixture loading and negative checker behavior. The stub supplies no production design or coverage evidence.

```powershell
$wgRunner = 'p3/08_window_gen/dv/run_dv.py'
$wgBuild = 'p3/08_window_gen/dv/build/approved_fixes'
python -B $wgRunner --dut stub --sim both --campaign smoke --stub-case b_after_suffix --build-dir $wgBuild --timeout 60
python -B $wgRunner --dut stub --sim both --campaign full --stub-case b_after_suffix --build-dir $wgBuild --timeout 60
```

Per-run logs and native statuses are under `dv/build/approved_fixes` in `run_<sim>_<campaign>_pp*_s*_bp*.log` and `results_stub_both_<campaign>.json`.

## OPEN-03 qualification runner

Every run records the simulator process exit, timeout status, marker text and classification. Native failure, timeout, missing or malformed marker, and incorrect case metadata fail the wrapper. The RTL path always passes `+REQUIRE_COV` to the testbench, checks the full frozen job count and the required manifest bin count, and requires zero missing antecedents from the bank/backpressure policy in `wg_props.sv`. It requires at least three distinct backpressure seeds. The stub path requires a clean process exit and a checker-failure marker with a nonzero checker error count.

```powershell
python -B p3/08_window_gen/dv/tests/test_run_dv.py -v
```

The regression exited 0. It substitutes controlled native processes for simulator behavior, exercising the real subprocess exit, marker parser, JSON evidence and wrapper exit for eight runs per scenario.

| Controlled process result | Native exit | Classification, 8/8 for each row | Wrapper exit |
|---|---:|---|---:|
| RTL PASS marker with complete counters | 7 | `PROCESS_EXIT` | 1 |
| RTL PASS marker with a missing required bin | 0 | `COVERAGE_MISS` | 1 |
| RTL PASS marker with a missing required antecedent | 0 | `COVERAGE_MISS` | 1 |
| RTL exits without a marker | 0 | `NO_RESULT` | 1 |
| RTL emits a PASS marker and exceeds the watchdog | Unavailable | `TIMEOUT` | 1 |
| RTL PASS marker with all required counters covered | 0 | `PASS` | 0 |
| Stub-style FAIL marker | 7 | `PROCESS_EXIT` | 1 |
| Stub-style FAIL marker with checker failures | 0 | `EXPECTED_STUB_FAIL` | 0 |

## Part 2 readiness

OPEN-01 and OPEN-03 are resolved for the Part 1 fixture and runner scope. OPEN-02 and OPEN-04 through OPEN-06 remain open in the [Part 1 report](B3_PART1.md) and [RTM](../dv/RTM.md). The adapter and observation bindings for the pinned RTL, directed fault and drain cases, dynamic protocol coverage closure, B-D11 measurements and the mutation sweep remain Part 2 work. Real RTL compilation and simulation, system tests, synthesis and board work were NOT_RUN in this follow-up. Human property review and evidence/release gates remain pending.
