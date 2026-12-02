# Window generator oracle freeze

Baseline `a586fde`, Gate B approved 2026-12-01. The Part 1 stimulus uses synthetic inputs and reads only the approved behavioral sources listed below. The B2 branch was neither opened nor used. The checker evaluates `golden.reference_span` against the independent scalar coordinates for every consumed WG lane and compares direct convolution with the im2col matrix product for every legal job. None of the reference calculations uses the line-store placement, scheduler or cycle model.

## Source digests

SHA-256 of UTF-8 text with LF line endings, or exact bytes for the workbook.

| Repository path | SHA-256 |
|---|---|
| `p3/08_window_gen/SPEC.md` | `67062ecb299166d336cec2a9f140fda96842b788c6d3fb56f8ed3801fa313d2b` |
| `p3/08_window_gen/ARCHITECTURE.md` | `45cd5315d0059d4cd26bec3359b70eb382406a9aa3516976d0e28430f0d2c510` |
| `p3/08_window_gen/VERIFICATION.md` | `89149c2d5f918da2bd80b0f6aa48f951afb99c15d8df42e514614a7ba2c42457` |
| `p3/08_window_gen/golden.py` | `7029d4c727ea81ee45d7882aafac243801f3cb418830edd3fb3e27951a0e91e4` |
| `p3/08_window_gen/GATE_B_DECISIONS.md` | `6520b7064080c00f6f4725c99064b2082eef9bdf8689197eb706410827bdb4dd` |
| `fpga/zedboard/spec/zedboard_postproc_csr.xlsx` (`WG_B1_PROPOSAL`) | `e1e665ebd8875821601ff84d47aa9f98c80d9bfa118fc79bcf646b69b673177b` |
| `p3/05_cifar10_vgu/SPEC.md` (requantization) | `e91adcc4a20c646729f29d62b32d2a2c2a93908e71a2de32b432d8a6ab6ed99f` |
| `p3/08_window_gen/dv/COVERAGE.md` | `48b2b9385df6e109b10b94b3a5d02590df788670a5131cf8f0a3f743e1c80d46` |
| `p3/08_window_gen/dv/RTM.md` | `202cd1856d7fd23acb59ec00d64daef61a30e8990c068726547d40f2d3fc0495` |

The protocol basis is the repository-pinned specification, ARM IHI 0022H (ID040120). See the [clause map](RTM.md). [AMBA AXI and ACE Protocol Specification](https://developer.arm.com/-/media/Arm%20Developer%20Community/PDF/IHI0022H_amba_axi_protocol_spec.pdf)

## Replay and expected digests

Run from repository root using Python 3.12.10 and NumPy 2.5.4.

```text
python -B p3/08_window_gen/dv/oracle/wg_oracle.py p3/08_window_gen/dv/build/r2_freeze --campaign smoke --check
python -B p3/08_window_gen/dv/oracle/wg_oracle.py p3/08_window_gen/dv/build/r2_freeze --campaign full --check
```

The stimulus seed base is 20261201. Each job records its data seed and case parameters in `manifest.json`. Matching D2 pairs use the same data seed. The aggregate is SHA-256 of the ordered concatenation of the per-job file-digest maps serialized using `json.dumps(..., sort_keys=True)`. Each map identifies the descriptor, initial DDR image, scratch-A stream, source beat sequence and C expectation. The per-job `packed_a_sha256` hashes the normalized span, including specified zero holes. Its aggregate below hashes the concatenated nonempty manifest values in order as hexadecimal text.

| Campaign | Jobs | Required job bins | Vector aggregate SHA-256 |
|---|---:|---:|---|
| smoke | 75 | 91 | `92c212b5228d8f76b3ded35ac86d37e980ff9ea93f3a88db7e1c8bf8757ed8f7` |
| full | 239 | 270 | `7dfecc2a3399ed85b5e7df3ef54cc099086a2378979f1b5d5133ee61a1eababf` |

| File or aggregate | Smoke SHA-256 | Full SHA-256 |
|---|---|---|
| Campaign order | `60513a1c01bbdc518b1a3be9524cf7dd7fde2bf12a417f7965d744aa4ccd976e` | `abd37e929b29d005ee74f7c361930a770be6e5391f1f3065338750f37cc60c49` |
| Required bins | `d2f2e888e70da242cdf03660de4b5d7c6c15f4839641cf60c4faddb436f61ee3` | `e5fa46ba6256d1f25c75a1b023ecd98fd74a4e5b65fcb560b955499a810d39c4` |
| Normalized Packed-A | `ef276a0ac208cc39ecd421ef4b79e738a409b9d61df824faccf62eaafd541e70` | `f83592e4a88bacd6a728c08cd48c1cb79bf3c975c4535b41c73988ef255f3eb7` |

The Part 1 correction changed only the `b_after_suffix/ddr.txt` record in each campaign. The DDR image is decoded after emission and compared byte for byte against the compact or normalized A, Packed-B, and initial C payloads, including alignment tails. The [historical fixtures](oracle/history/93ba0b1/README.md) preserve the original failing DDR and hashes. Fixed MNIST C uses comparison against the paired legacy job. VGU C compares valid bytes against the requantization reference.

The Part 2 R2 freeze adds defined coefficients for the two rejected VGU descriptors. The approved per-operand alignment/wrap priority is applied to the separately generated mixed-address vectors.


## R5 directed fixture freeze

The additional directed cases retain separate coverage from smoke and full. Their digest hashes an ordered-key JSON map of job names and final normalized text-file SHA-256 values, including the admission-only and invalid-coefficient overrides used by the simulator.

| Campaign | Jobs | Vector aggregate SHA-256 |
|---|---|---|
| r5_directed | 42 | `6af5862668f0381eaf2155fa2ed5adc59b5eed015c8d55cef4f3242d233e262f` |
