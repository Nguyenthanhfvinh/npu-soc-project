# C1 evidence · 2026-12-02

## Pool and layout equivalence

**PASS, host execution.** `check_golden.py` compiled the unmodified CIFAR firmware (host build of `baseline.c`) into a harness and compared, for every image, the firmware `unpack_c8()` + `pool2()` result, the NumPy definition `reference_pool()`, the hardware-order model `pool_stream()` and the frozen pool tensor. Neither model imports firmware, RTL or reference code. The diagnostic inputs matched their pinned SHA-256 in `goldens.json`. The 1,000-image board set was re-derived with the independent integer reference and accepted only after its logits and argmax matched the pinned `board.logits.bin` and `board.argmax.bin` byte for byte. [Summary](golden_summary.json)

| Set and layer | Images | Compared per image | Result |
|---|---:|---|---|
| Diagnostic pool1 (conv2.out, 32×32×16) | 100 | 4,096 pooled bytes from the 16,384-byte VGU tile span | firmware = model = reference = frozen pool1.out; all C bytes written once |
| Diagnostic pool2 (conv4.out, 16×16×32) | 100 | 2,048 pooled bytes from 8,192 | identical as above |
| Board pool1 | 1,000 | as diagnostic | identical |
| Board pool2 | 1,000 | as diagnostic | identical |

The concatenated pooled spans of the 100 diagnostic images have SHA-256 `da069f17…` (pool1) and `637b83d7…` (pool2), equal to the pinned `diagnostic.pool1.out.bin` and `diagnostic.pool2.out.bin` digests. Each CIFAR job emits one 256-byte command per pooled row (16 and 8 rows), and 240/120 WRITE_C stages are silent. Peak live row slots is 1 on these shapes.

## Consumer contracts

| Check | Images | Result |
|---|---:|---|
| pool1 span = firmware `stage_compact_input()` bytes for conv3 (WG-S-02 source) and the 64-byte guard untouched | 1,100 | PASS |
| conv3 WG geometry 16×16×16 SAME is legal (`reject_reasons` empty, source 4,096 B, no suffix) | — | PASS |
| WG golden `generate()` from the pooled span = WG `reference_span()` from frozen pool1.out | 100 | PASS |
| pool2 span = frozen flatten view | 1,100 | PASS |
| firmware FC `pack_input()` on the pooled span = on frozen flatten (32,768-byte Packed-A), guard untouched | 1,100 | PASS |

## Generic shapes, rejections and negative controls

Seed 20261202 drew 80 legal geometries and four fixed ones (MNIST 26×26×8, 2×128×8, 32×32×32, 4×12×24), with random, all −128 and ±extreme signed data. 84 shapes passed against the reference; 23 square shapes also matched the firmware `pool2()`; 60 had row-straddling tiles, 25 had an M tail, 61 were non-square and 26 needed more than one command per row. Ten out-of-envelope descriptors (raw mode, fixed MNIST mode, reserved op, Wout = 6 and 130, odd Hout, M mismatch, N = 10 and 40, M > 1024) all produced a rejection reason.

Mutated copies of the hardware model were detected as follows. An unsigned compare and a single row slot pass every CIFAR ReLU case and are caught only by the signed/straddling generic shapes, which is why the verification plan requires those populations. Reordering lanes 1↔2 and swapping channel groups are caught by both. Swapping the two lanes of a horizontal pair is equivalent by construction and is correctly not flagged.

Reproduce from the repository root with an existing verified export (`verify.py` output; see [A2](../../06_upgrade_profile/A2.md)) and a fresh work path outside the repository:

```powershell
python -B p3/09_pool_pack/check_golden.py $ref $freshWork
python -B p3/09_pool_pack/cost_model.py
```

Python 3.12.10, NumPy 2.5.4 and GCC 16.1.0 (MSYS2) produced the committed run: `PASS {'diagnostic.pool1': True, 'diagnostic.pool2': True, 'board.pool1': True, 'board.pool2': True} generic True negative True` in 65 s. The work directory holds the firmware build, harness and binary records; only the JSON summary is committed.

## Cost model

`cost_model.py` reuses the A1 estimator unchanged and the measured B2 VGU+WG D2-on cycles. Central shipping baseline 4,527 µs/image; C saves 407.5 µs (9.0 %), 7.6–11.1 % across the A1 sweep; pooled-layer ARM time −98.0 %; HP0 −18,432 B. [Output](cost_model.json)

**NOT_RUN.** Candidate RTL, CSR workbook sheet and generation, simulation, synthesis, routing, network parity on hardware and board latency. Separate phases and human gates own those results.
