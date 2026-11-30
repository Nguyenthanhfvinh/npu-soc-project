# B1 evidence · 2026-11-30

## Operand equivalence

**PASS, host execution.** The original model at 5891731 and the proposed all-channel model both completed 100 frozen images per CIFAR convolution and 100 built-in MNIST images. Each run compiled the actual firmware packers with GCC; neither the NumPy definition nor the banked construction reads RTL. All four diagnostic input hashes matched the frozen manifest. The CLI returned 0. The original [summary](golden_summary.json) is retained. The [new compact result](b1_replay.json) records source/input digests, per-layer counts and aggregate Packed-A digests, compiler/version, RNG seed and rejected shapes. The full per-case result is reproducible in the work directory.

| Real input and firmware path | Images | Per-image compared scope | Result |
|---|---:|---|---|
| CIFAR conv1 (diagnostic.input) | 100 | 131,072 B normalized Packed-A plus 64 B guard | All firmware bytes and all staged words match |
| CIFAR conv2 (conv1.out) | 100 | 393,216 B plus guard | All match |
| CIFAR conv3 (pool1.out) | 100 | 196,608 B plus guard | All match |
| CIFAR conv4 (conv3.out) | 100 | 327,680 B plus guard | All match |
| MNIST standard / turbo | 100 | 43,520 B standard and 6,120 B consumed turbo per image | Both match; 37,400 B of poisoned turbo holes retain 0xA5 |

The rectangular/VALID cases use the independent padded-array reference. Of 60 seeded shapes, 31 square SAME cases also exercised the firmware packer, 42 used irregular channel counts above eight, 51 crossed output rows and 44 had an M tail. All comparisons and rejection cases passed. A separate directed sweep at H=3, W=8, N=9, P=1 tested Cin=1..128 against the reference, with seed 958 and the cycle model’s source-byte count. All 128 passed. These tests establish operand equivalence on their enumerated inputs. The coordinate identity in WG-A-01..03 covers the construction for the specified domain.

Reproduce from the repo root, using an existing export with the pinned hashes or the reference-generation step of [A2](../../06_upgrade_profile/A2.md). Use fresh work paths outside the repository. The work directory includes temporary firmware captures.

```powershell
python -B p3/08_window_gen/check_golden.py $ref $freshWork
python -B p3/08_window_gen/cycle_model.py
```

Python 3.12.10, NumPy 2.5.4 and GCC 16.1.0 produced the final host run. It printed `PASS {'conv1': True, 'conv2': True, 'conv3': True, 'conv4': True} mnist True generic True`. On the final executable service model, matched CIFAR traffic totals were 31,744 B of source and 1,016,832/760,832 B saved for trim off/on respectively. The fast, trimmed subtotal was 271,424 clocks. The delayed, trimmed subtotal was 453,184 clocks. These are architecture-model outputs.

## Workbook generation

**PASS, generator and standalone CSR elaboration.** CSR_Generation.py v3.4, SHA-256 `04f7b90c93d991e3f5b4a30ff7a05288caeb7f4123cb635b73015208a5e7f6ea`, processed both sheets successfully. The existing ZED_CTRL worksheet XML compared byte-identical with the parent revision. The regenerated shipping SV differed only in its generation date. The proposal generated a new enable port, pad/dimension ports, a version input and a reason input. The generated SV was kept in scratch storage. Verilator 5.032 elaborated the proposal and its generated dependencies with exit code 0. Native Excel reopened the workbook. New row heights accommodated the descriptions, and the geometry, capability and status rows were inspected in a rendered sheet excerpt.

Reproduce with Python including openpyxl in WSL, using fresh absolute output paths:

```sh
gen=/mnt/d/Intern_doc/Skill/CSR-Generator/CSR_Generation.py
book=fpga/zedboard/spec/zedboard_postproc_csr.xlsx
python3 -B "$gen" "$book" ZED_CTRL --out "$release_dir" --project NPU_ZedBoard --author 'Vinh (user)'
python3 -B "$gen" "$book" WG_B1_PROPOSAL --out "$proposal_dir" --project NPU_ZedBoard --author 'Vinh (user)'
(cd "$proposal_dir/RTL" && verilator --lint-only --top-module m_zed_ctrl_csr -f filelist.f)
```

**FAIL, ancillary debug JSON.** A separate strict JSON parse of Debug/debug.json failed at line 40, column 54 for both the released and proposed sheets. CSR_Generation.py line 857 interpolates field descriptions into quoted JSON, including literal newlines. The consumer therefore cannot parse the debug manifest. Workbook parsing, SV emission and standalone SV elaboration completed. A separate generator correction would serialize descriptions with a JSON encoder and check both outputs using a strict parser. No generator correction is included in B1.

**NOT_RUN.** Candidate WG RTL simulation, integrated CSR behavior, complete 1,000-image network parity, resource mapping, routing, physical throughput and board latency. Separate phases and human gates own those results.
