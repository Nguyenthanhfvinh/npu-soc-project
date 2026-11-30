# D2: TRIM_K + DMA_PIPE in the CIFAR-10 firmware

Decision 2026-11-30: option 1 only (TRIM_K + DMA_PIPE, EXT_CTRL bits 2/3) on raw and VGU
dispatch. ABI 1.0 512-byte chunk spacing is kept. No production RTL change. Board capture is
NOT_RUN (see [A2](../../06_upgrade_profile/A2.md)).

Firmware source digest `27038069d1b778ba501fd5a69edf5416ab4dc5c9aff66bf19f75b053cff6b8d9`,
model `ee39c15b…96b2`. Fresh directories, frozen reference (verify.py digests match).

| Check | Result |
|---|---|
| `vgu_selftest` (host) | 82 checks, 0 failures |
| Host runs raw/VGU x off/on/auto | all PASS, 771/1000 each; readbacks off 0x0x5 / 0x60x4,0x0; on and auto 0xcx5 / 0x6cx4,0xc |
| Raw vs VGU, each setting | 11 common diagnostic boundaries byte-exact on 100 images; VGU packed spans match convN.out; identical 1000-image logits and argmax |
| Off vs on, each mode (`--dma-ab`) | all 15 boundaries, logits, argmax and predictions identical |
| Capability fallback (`test_dma_policy.py`) | PASS: absent, TRIM_K-only, DMA_PIPE-only → auto clears both, explicit on fails with status 15 |
| Layer cosim, QuestaSim, 100 images (raw 10), options on | PASS 540 jobs, VGU 400/400, fc10 logits/argmax 100/100 |
| Layer cosim, Verilator, 100 images (raw 100), options on | PASS |
| Layer cosim, Verilator, 20 images, RD_LAT=16 + stalls, on | PASS |
| QuestaSim subsystem + SVA (TB adds a 0xC paired-cycle case) | PASS, SVA_TOTAL=177 SVA_FAILS=0, XCHECK 0 X/Z, 66 accepted / 9 rejected Gate 3b jobs |
| Verilator regression (`run_regression.py`) | PASS (includes MNIST 100-image MLP/CNN C parity) |
| Legacy MNIST `verify_trained.py --check` | TRAINED PASS |
| ARM board builds (bench, vgutest) | compile; bench digest equals host |

## D2 evidence follow-up, 2026-11-30

All three checks pending at `daeb628` now have passing evidence. The original chained
Verilator run finished at 22:54:34 local time, after the prior worker's handoff. Its
`chain rc=0`, final log line and result JSON agree. The matched Verilator off/on runs had also
finished. All simulations below reuse those completed runs from `up-d-gemm-trace`.

| Check | Result and scope |
|---|---|
| Chained RTL, options on | PASS. Each of 100 diagnostic images entered two independent chains as pixels. Each chain ran conv1–conv4 and raw fc10, for 500 RTL jobs per chain. The 14 raw and 10 VGU computed boundary digests match the frozen manifest, including fc10 accumulators, logits and argmax. Raw convolution requantization, pooling, flatten, final bias and argmax ran in Python as applicable. [Chain record](d2_evidence/chain.json) |
| Host firmware vs Questa, options on | PASS. Five job geometries matched for diagnostic image 0, including EXT_CTRL readback and A/B/C byte counts. All four VGU convolution output spans matched the host by length and SHA-256 across the full ordered set of 100 images (4,915,200 bytes). [Comparison](d2_evidence/firmware-q100-on.json) |
| Host firmware vs Verilator, options on | PASS on the same five geometries and four full-set packed spans. Both comparisons used the same VGU host executable and run. The 20-image stall test has a different population from the 100-image host digest. [Comparison](d2_evidence/firmware-v100-on.json) |

### Verilator PL cycles

Each entry is the per-job `total` cycle counter with `RD_LAT=1` and stalls disabled.
All 100 image pairs returned the same count for each layer and mode. Both 900-job runs used
the same image order, model, RTL, assertions and testbench. The retained A/B buffers and
parameter tables matched byte-for-byte by SHA-256, and all paired C span digests matched.
Enabling both options changes raw and fc10 EXT_CTRL from 0x00 to 0x0c, and VGU convolution
from 0x60 to 0x6c.

| Layer | Raw off | Raw on | VGU off | VGU on |
|---|---:|---:|---:|---:|
| conv1 | 95,744 | 56,832 | 71,168 | 44,032 |
| conv2 | 173,312 | 129,792 | 148,736 | 116,992 |
| conv3 | 86,656 | 64,896 | 74,368 | 58,496 |
| conv4 | 128,896 | 102,528 | 116,608 | 96,128 |
| fc10 (shared raw job) | 10,556 | 9,284 | 10,556 | 9,284 |
| **Five-job sum per image** | **495,164** | **363,332** | **421,436** | **324,932** |

The five-job sums fell **26.62% for raw** and **22.90% for VGU**. The simulator counted fc10
once per image in the mixed 900-job stream, giving 90,604,400 cycles off and 67,898,000 on.
These counters exclude firmware preparation, CPU postprocessing and host transfers. Board
end-to-end latency and board qualification remain **NOT_RUN**. Human gate status is unchanged.
[Off counters](d2_evidence/verilator-off.txt), [on counters](d2_evidence/verilator-on.txt)

### Commands and provenance

The runs used a local build directory outside the repository.
In the commands below, `E` denotes that directory in the invoking shell's path syntax,
`P=p3/05_cifar10_vgu`, and `O=$P/reports/d2_evidence`. The other temporary D2 directory
`cifar_d2_20261130_222430` contained an empty chain log and was excluded.

The first four commands are transcribed from the historical launchers
`../wsl.sh`, `../verilator.sh` and `../questa.sh` relative to `E`.
Their individual exit codes are recorded in `E/status.txt`. The WSL chain command ran from
`$P/qual`. The three layer commands ran from the original repository root using Windows
Python. The default option was on.

```sh
python3 -B chain_cosim.py "$E/ref" "$E/chain-on"                                             # exit 0
python -B "$P/qual/layer_cosim.py" "$E/ref" "$E/v100-off" --images 0-99 --raw-images 0-99 --sim verilator --dma-options off  # exit 0
python -B "$P/qual/layer_cosim.py" "$E/ref" "$E/v100-on"  --images 0-99 --raw-images 0-99 --sim verilator  # exit 0
python -B "$P/qual/layer_cosim.py" "$E/ref" "$E/q100-on"  --images 0-99 --raw-images 0-9 --sim questa     # exit 0
```

The following commands ran in the follow-up worktree from the repository root against
`daeb628b4c4cf9700c2d0503232406c2b97651cc`, with Windows Python 3.12.10. Each comparison
wrote its own fresh JSON. The record audit read the original evidence and checked it
against the frozen inputs and current source files. Its first draft included labels among
computed boundaries and exited 1 during inventory validation. The final audit excludes
inputs and labels from computed outputs and checks both against their manifest hashes.

```sh
python -B "$P/qual/compare_firmware.py" "$E/q100-on" "$E/fw-host" "$E/fw-vgu-on" "$O/firmware-q100-on.json"  # exit 0
python -B "$P/qual/compare_firmware.py" "$E/v100-on" "$E/fw-host" "$E/fw-vgu-on" "$O/firmware-v100-on.json"  # exit 0
python -B "$O/check_records.py" "$E"  # exit 0
```

| Original record or input | SHA-256 of original bytes |
|---|---|
| `ref/manifest.json` and repository `reports/goldens.json` | `581bd4da31b8ba2270d6f04cc8e7c48c69735522b6ec054aa88e3a45d74726b5` |
| Frozen INT8 checkpoint | `ee39c15b24adc62b153e2fb82dcd2abdfe4884c63fb76315d877d03e5b8896b2` |
| `status.txt` | `33aa78237527cb19210e9a2d7d747bba9d0786cb9e94d49d7c6e60e65144e908` |
| `chain-on/chain.json` | `d2cceceeed9d6db5f714f8b5c8ae1bf984ea5cc7c82cc02abd2d54fac9d8a3a2` |
| `v100-off/layer_cosim.json` | `5ed3ba89c30cd9294015e5660ab96e9f8c8f2684d66c89d02a82cea4e5dcf47b` |
| `v100-on/layer_cosim.json` | `4425224dddbb5a520017ca5be87cd9f435387da1ae39150a522199f06f9ae669` |
| `q100-on/layer_cosim.json` | `97e63b940c0d16e1db6e59ee7ededf44b62df5f921b1910bd36b5d1040f5db81` |
| `fw-host/build.json` | `bd84804bb510c8d175a364f0627f2b7d85daceeb71d0787ff2db0d5b12a63a27` |
| `fw-vgu-on/summary.json` | `a2851b1281618c5b06f47a1cd4768ba422c231f1e6ec65000c28b63560ca2999` |
