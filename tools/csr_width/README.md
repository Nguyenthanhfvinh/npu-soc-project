# CSR width reduction verification

The only changed design RTL is `p4/rtl/npu_csr.sv`. Its public ports, MMIO map,
state/priority updates and START/snapshot `always_ff` are unchanged, apart from
using a proved-equivalent action-count expression in the state update.
Shape arithmetic is narrowed; uint64 address checks remain complete.

The widths cover every in-range dimension combination before applying the
action cap: 128 M-tiles, 32 N-tiles, 64 K-chunks, 4,096 output tiles and
794,624 candidate actions. Hence the temporary action product is 20 bits,
not an accepted-job-only 17-bit truncation. A/B byte length needs 28 bits
(up to 2^27), C length 21 bits (up to 2^20). Full 32-bit dimension checks
reject invalid high-bit aliases before any snapshot can be accepted.

From the project root in native WSL:

```bash
python tools/csr_width/verify.py --run
python tools/csr_width/prove.py --invalid-only
python tools/csr_width/prove_composed.py
```

`verify.py` compiles the actual old/new CSR in one assertion-enabled Verilator
miter. Each mode runs all 262,144 legal tile/chunk triples, raw-dimension alias,
uint64 span, error-priority and width/allowlist boundaries, plus one million
arbitrary cycles. Public outputs are compared before and after every edge;
same-edge START/BUSY/snapshot behavior is checked explicitly.

The combinational argument has four parts: SAT quotient equivalence for raw
32-bit dimensions; exhaustive arithmetic on the actual RTL over every legal
tile/chunk triple; SAT on address overflow/overlap/width/allowlist and error
priority with those arithmetic cuts; SAT on all invalid raw dimensions.
This is not a monolithic sequential proof of the SoC. The earlier monolithic
in-range SAT experiment timed out and is retained as diagnostic evidence;
it is not required or counted as PASS.

When RTL changes, refresh the generic P4, HAL/RTL and CVA6/Cheshire suites and
run the Vivado implementation with unchanged constraints. The publisher refuses
stale records or changed CPU observables, including cycles, across all 223
executions in each mode. The firmware load image must remain byte-identical;
nonloaded ELF symbol-string metadata may differ after a rebuild.

```bash
python tools/csr_width/publish.py --run
python tools/csr_width/publish.py --check
python -O tools/csr_width/publish.py --check
```

Current evidence is in `reports/csr_width_20261021/`. Fixed original RTL and expected CPU observables are in `tools/csr_width/reference/`; old report copies are not retained.
The `--check` commands are read-only and do not rerun suites.

Additional validation-function replay is available with:

```bash
python tools/csr_width/validate_followup.py --run
python tools/csr_width/validate_followup.py --check
python -O tools/csr_width/validate_followup.py --check
```

This compiles a separate old/new miter with a direct assertion comparing
`validation_error`, and reuses the public-output checker and independent
uint128 oracle. Each mode runs 561 buffer/address/allowlist boundary cases
and 40,000 random jobs using four fixed seeds. Every seed must exercise
success and validation errors 1, 2, 3, 4 and 9. No DUT RTL is changed.
The followup report binds the actual post-change RTL/HAL/CPU regression
records to the current CSR hash; those runs are distinct from freshness
checks. The publisher also checks this additional evidence before publication.
