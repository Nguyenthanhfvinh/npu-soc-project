# Pool and pack oracle freeze

Baseline `c727d05` plus SPEC clarification `e130f5a` (`ed6ee3d`) and lead confirmation of literal validation readings `d79c4fe` (`e21b666`), Gate C approved 2026-12-02 (C-D1..C-D11 approved, C-D12 deferred). Part 1 stimulus uses synthetic and directed inputs derived exclusively from the approved specification documents below. The C2 RTL branch was neither opened nor inspected.

Expected values are computed independently from `SPEC.md` (`direct_conv` / `A @ B`, big-integer `vgu_requant`, literal scalar `scalar_pool_nhwc`, `scalar_row_commands`, and `scalar_emit_reads`) and `PP-01..PP-05` for legacy fixed MNIST (`pk_off_fixed_mnist_{ref,badgeom}`). `golden.py` is used only as a `--check` cross-check (`reference_pool` and `reject_reasons`); `golden.pool_stream()`, `golden.pool_job()`, and `cost_model.py` are never imported or used as expected-value oracles. `--check` also verifies `PK-O-01` (`pool(requant(acc)) == requant(pool(acc))`), decodes every emitted `ddr.txt` image to verify live payload bytes and strict guard-word non-overlap against `guards.txt`, and runs built-in negative self-tests for guard overlap, unsigned-max comparison, `e130f5a` fault precedence, and `d79c4fe` confirmed literal validation rules (`M > 1024` matching `Hout*Wout`, `N = 0` alone, simultaneous bad WG + bad PK).

## Source digests

SHA-256 of UTF-8 text normalized to LF line endings at commit `e21b666` (base `c727d05` + `e130f5a` + `d79c4fe`):

| Repository path | SHA-256 |
|---|---|
| `p3/09_pool_pack/SPEC.md` | `bbae19b49d2a68f0854e569e6165cb32567c059bd7fb57d047a3849a54972b0b` |
| `p3/09_pool_pack/ARCHITECTURE.md` | `3e53c51a78d672a25f7872b362d35fce85789e8930f36eca48b38ddd876809bb` |
| `p3/09_pool_pack/VERIFICATION.md` | `7648f1dc3b5b19d891eff9c6783d0368f9e7e351a23f13ef4e3fa781c6a18b0f` |
| `p3/09_pool_pack/golden.py` | `de8a94bc6d4bed4e56dcdfec8264c707d9e0ba79dd6a533790963573f5cb61b6` |
| `p3/09_pool_pack/GATE_C_DECISIONS.md` | `b1b14cf7d94f3e1c0a823615091d7e4b01f4a32fb4a47056bfc47811f63586aa` |
| `p3/05_cifar10_vgu/SPEC.md` | `e91adcc4a20c646729f29d62b32d2a2c2a93908e71a2de32b432d8a6ab6ed99f` |
| `p3/08_window_gen/SPEC.md` | `7ec5a357df76727e4ed5b9c15dbc68283ca8d2d25074c0557692e5176166644e` |
| `p3/08_window_gen/golden.py` | `7029d4c727ea81ee45d7882aafac243801f3cb418830edd3fb3e27951a0e91e4` |

The bus protocol basis is ARM IHI 0022H (ID040120), matching Phase B3. See the clause map in [RTM.md](RTM.md).

## Replay and refrozen digests

Run from the repository root with Python 3.12.10 and NumPy 2.5.4:

```text
python -B p3/09_pool_pack/dv/oracle/pk_oracle.py <build> --campaign smoke --check
python -B p3/09_pool_pack/dv/oracle/pk_oracle.py <build> --campaign full --check
```

The master seed base is `20261202`. Paired D2 off/on and fixed-MNIST reference/bad-geom jobs share the same data seed. Each job records its parameters, seed, error expectations, guard word count, pooled digest, and per-file digests in `manifest.json`. The vector aggregate SHA-256 hashes the ordered concatenation of per-job `files` maps serialized via `json.dumps(..., sort_keys=True)` (`job.txt`, `ddr.txt`, `guards.txt`, `exp_c.txt`, `exp_cmd.txt`, `exp_col.txt`, `exp_buf.txt`, `exp_emit_rd.txt`). `run_dv.py` independently rehashes every fixture file on disk AND verifies `campaign.txt`, `required_bins.txt`, and the aggregate SHA-256 directly against the published digests below before each simulator build/matrix.

| Campaign | Jobs | Required job bins | Vector aggregate SHA-256 |
|---|---:|---:|---|
| smoke | 144 | 102 | `a4d5fb8fa276a649c9680e8c231c20dbb598480ad1c651c64e427ab92e2bf266` |
| full | 176 | 103 | `009c0e5061c4c94f2639e7ab1e951a668b996a56cbd5afe7bad90fc47c4d2d54` |

| File or aggregate | Smoke SHA-256 | Full SHA-256 |
|---|---|---|
| Campaign order (`campaign.txt`) | `db2802ee04954ade1877ce2948dddad4e3fea3e95a4d7819a6af3c7ee91560cc` | `cf685a48e2429437624a7e84852ac4787f09aee1813146b38bd06a812b6c153e` |
| Required bins (`required_bins.txt`) | `cca0126446cfd4a1c979f18559e0b15ebeb3793e8f4dc508078811a612c7cdc2` | `496e644972b9648a03458d4b093e563f0cad3bdb4fcb3e7cabf671823dde3df1` |
| Pooled C spans aggregate | `ca2bf7fe8dfc72ad760003b1e92f13d3627297ec51275ab0ce43fd4f6569419b` | `083ba5e7a699f36cdaca558ac8bf8839129e7ab554237e8b84407f8e23345461` |

`smoke` contains 85 legal jobs and 59 rejected jobs (102 ping-pong bins); `full` contains 117 legal jobs and 59 rejected jobs (103 ping-pong bins, adding `env_max_actions_65536` at the exact 65,536-action legal ABI endpoint). Every VGU reject job carries 32 known-valid VGU coefficients (`M0=0x40000000`, `S=31`, `bias=0`). All three confirmed Gate C validation readings (`d79c4fe`) are vectored and cross-checked against `golden.py`: `rej_abi_m_over_1024` (`code 1, PK_STS 0`), `rej_abi_n0_pk_ok` (`code 1, PK_STS 0`), and `rej_both_wg_and_pk_bad` (`code 1, PK_STS 3, WG_STS 1`).

The Part 2 replay adds 16 joint PK × WG × VGU × D2 bins. PK-on/VGU-off combinations must reject with the mode reason. Slot peak expectations use interior pooled-row boundaries (PK-B-02).

The lead's PK-I-02 decision excludes only `restage_phase_val` on the serialized AXI-Lite attachment. The former validation pair now performs and consumes collection-phase staging with the same inputs and all during-job protections. P73–P75 require validation and both the main and extension effective staging-write antecedents.

The audit fixtures cover actual deferred COMPUTE reporting, a multi-command abort and PK_STS clearing at accepted START. Three bank-specific overlap bins are required in ping-pong and forbidden in single-bank.

The reset-clear replay appends `idle_recover_dirty_hold`. It checks recovery with dirty held state after a completed PK job. Earlier case ordering and bins remain unchanged.

The second-audit replay appends six descriptors for N=12, two widened M
mismatches, a non-final command error, PK-off range checking, and QUIESCE
coefficient protection. It makes the idle-recovery shape leave nonzero pool
coordinates and gives `pp_coincident_edge` enough background launches to
sweep HP0 read stalls. Required bins are unchanged. Expected A/B totals use
accepted R bytes. WG-A volume includes the independently aligned interval
for every source row, including a shared boundary beat when present.
Packed-A broadcast keeps a smaller A allocation and fetches that strip again
for each N tile, as specified in the [upgrade profile](../06_upgrade_profile/PROFILE.md).
