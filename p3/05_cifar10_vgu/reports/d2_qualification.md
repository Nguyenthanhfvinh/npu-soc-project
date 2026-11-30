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

Pending at the time of this commit: chained RTL cosim (`qual/chain_cosim.py`), Verilator
layer cosim with options off (A/B cycles), `compare_firmware.py` against the on runs.
