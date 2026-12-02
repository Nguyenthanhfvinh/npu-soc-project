# Window generator oracle freeze

Baseline `a586fde`, Gate B approved 2026-12-01. The Part 1 stimulus uses synthetic inputs and reads only the approved behavioral sources listed below. The B2 branch was neither opened nor used. The checker evaluates `golden.reference_span` against the independent scalar coordinates for every consumed WG lane and compares direct convolution with the im2col matrix product for every legal job. None of the reference calculations uses the line-store placement, scheduler or cycle model.

## Source digests

SHA-256 of UTF-8 text with LF line endings, or exact bytes for the workbook.

| Repository path | SHA-256 |
|---|---|
| `p3/08_window_gen/SPEC.md` | `7ec5a357df76727e4ed5b9c15dbc68283ca8d2d25074c0557692e5176166644e` |
| `p3/08_window_gen/ARCHITECTURE.md` | `45cd5315d0059d4cd26bec3359b70eb382406a9aa3516976d0e28430f0d2c510` |
| `p3/08_window_gen/VERIFICATION.md` | `89149c2d5f918da2bd80b0f6aa48f951afb99c15d8df42e514614a7ba2c42457` |
| `p3/08_window_gen/golden.py` | `7029d4c727ea81ee45d7882aafac243801f3cb418830edd3fb3e27951a0e91e4` |
| `p3/08_window_gen/GATE_B_DECISIONS.md` | `0e7930d8a0ed282d42b12083e8a615dc77f547121cbd7a2c4aeeae9e7d344f6a` |
| `fpga/zedboard/spec/zedboard_postproc_csr.xlsx` (`WG_B1_PROPOSAL`) | `e1e665ebd8875821601ff84d47aa9f98c80d9bfa118fc79bcf646b69b673177b` |
| `p3/05_cifar10_vgu/SPEC.md` (requantization) | `e91adcc4a20c646729f29d62b32d2a2c2a93908e71a2de32b432d8a6ab6ed99f` |

The protocol basis is the repository-pinned specification, ARM IHI 0022H (ID040120). See the [clause map](RTM.md). [AMBA AXI and ACE Protocol Specification](https://developer.arm.com/-/media/Arm%20Developer%20Community/PDF/IHI0022H_amba_axi_protocol_spec.pdf)

## Replay and expected digests

Run from repository root using Python 3.12.10 and NumPy 2.5.4.

```text
python -B p3/08_window_gen/dv/oracle/wg_oracle.py p3/08_window_gen/dv/build/approved_fixes --campaign smoke --check
python -B p3/08_window_gen/dv/oracle/wg_oracle.py p3/08_window_gen/dv/build/approved_fixes --campaign full --check
```

The stimulus seed base is 20261201. Each job records its data seed and case parameters in `manifest.json`. Matching D2 pairs use the same data seed. The aggregate is SHA-256 of the ordered concatenation of the per-job file-digest maps serialized using `json.dumps(..., sort_keys=True)`. Each map identifies the descriptor, initial DDR image, scratch-A stream, source beat sequence and C expectation. The per-job `packed_a_sha256` hashes the normalized span, including specified zero holes. Its aggregate below hashes the concatenated nonempty manifest values in order as hexadecimal text.

| Campaign | Jobs | Required job bins | Vector aggregate SHA-256 |
|---|---:|---:|---|
| smoke | 75 | 91 | `bc7c83fdfb7978a818119355b0c99fd467f94c7bf6bb4f19e9c5186ca5560e45` |
| full | 239 | 270 | `8b21874fcf872f24b248e6be49427ca3c07272caf8149ad0a9307b8bc1d5f32a` |

| File or aggregate | Smoke SHA-256 | Full SHA-256 |
|---|---|---|
| Campaign order | `60513a1c01bbdc518b1a3be9524cf7dd7fde2bf12a417f7965d744aa4ccd976e` | `abd37e929b29d005ee74f7c361930a770be6e5391f1f3065338750f37cc60c49` |
| Required bins | `d2f2e888e70da242cdf03660de4b5d7c6c15f4839641cf60c4faddb436f61ee3` | `e5fa46ba6256d1f25c75a1b023ecd98fd74a4e5b65fcb560b955499a810d39c4` |
| Normalized Packed-A | `ef276a0ac208cc39ecd421ef4b79e738a409b9d61df824faccf62eaafd541e70` | `f83592e4a88bacd6a728c08cd48c1cb79bf3c975c4535b41c73988ef255f3eb7` |

The 2026-12-02 freeze changes only the `b_after_suffix/ddr.txt` record in each campaign. The DDR image is decoded after emission and compared byte for byte against the compact or normalized A, Packed-B, and initial C payloads, including alignment tails. The [historical fixtures](oracle/history/93ba0b1/README.md) preserve the original failing DDR and hashes. Fixed MNIST C uses comparison against the paired legacy job. VGU C compares valid bytes against the requantization reference.
