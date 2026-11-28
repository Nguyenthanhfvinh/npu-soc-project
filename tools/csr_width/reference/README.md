# Fixed equivalence test inputs

These are inputs consumed by active checks, not old report versions:

- `npu_csr_original.sv`: exact original RTL for the old/new Verilator miter and SAT extraction.
- `expected.json`: expected CPU observables for 223 executions in each mode,
  firmware load/section hashes, unchanged clock-constraint hash and measured
  pre-optimization timing numbers used by the current comparison table.

The values were extracted from the actual pre-optimization baseline before its
report snapshots were removed at the user's request. Logs and report copies are
not stored here. Do not regenerate expectations from the current DUT outputs.
