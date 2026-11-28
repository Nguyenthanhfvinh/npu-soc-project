# Configurable RISC-V NPU SoC for Multi-Model AI Inference

Standalone **INT8 Neural Processing Unit (NPU) IP v1.0** with RISC-V (CVA6 / Cheshire) and Zynq
integration support, for deterministic, bit-exact MLP and CNN inference.

This is an academic evaluation package, not a production or foundry sign-off release.
Every result below comes from [INTEGRATION_GUIDE.md](INTEGRATION_GUIDE.md), which names the
execution record behind each number.

---

## 1. Architecture

- 8×8 output-stationary INT8 systolic array (INT8 × INT8 → raw INT32, `K_TILE = 64`)
- R2 ping-pong schedule integrated in the core (`ENABLE_PINGPONG=1` by default): A/B scratchpads
  have two 512-byte banks, and COMPUTE of chunk *q* overlaps READ_A/READ_B of chunk *q+1*.
  `ENABLE_PINGPONG=0` gives the serialized R1 schedule, cycle-equivalent to R1.
- 64-bit AXI4 burst DMA, AXI isolation guard and DDR commit fence
- ABI 1.0: 25 CSRs, C11 HAL, offline model compiler for MLP/CNN

## 2. Measured results (100 MHz operating point)

| Target | Result |
| --- | --- |
| ZedBoard Zynq-7020, full PS+PL SoC | WNS +0.533 ns, WHS +0.035 ns, 12 744 LUT, 10 650 FF, 3 RAMB36E1, 3 DSP48E1; **board run: 185/185 selftests, 10 000-image MNIST bit-exact** |
| VCU118 full SoC (Cheshire + CVA6 + NPU + DDR4 MIG) | WNS +0.066 ns, WHS +0.011 ns, DRC 0 (routed; no bitstream) |
| VCU118 NPU wrapper, out-of-context | WNS +1.209 ns, WHS +0.028 ns |

## 3. Repository structure

```text
├── rtl/
│   ├── core/            # R2 core RTL (npu_top, npu_platform_wrapper, controller, DMA, CSR, ...)
│   ├── adapters/        # APB, AXI4-Lite and DDR4 MIG status bridges
│   ├── r2_extensions/   # npu_postproc (stand-alone, not instantiated in npu_top)
│   └── assertions/      # SystemVerilog assertions bound to npu_top
├── sw/                  # C11 HAL, CSR header, ABI JSON, CPU reference operators
├── compiler/            # Offline model compiler + generated outputs
├── constraints/         # Vivado out-of-context XDC (100 MHz)
├── tb/                  # Verilator testbenches + run_tests.sh
├── doc/                 # NPU_IP_HAS_v1.0 (.docx/.pdf) and figures
├── INTEGRATION_GUIDE.md # Integration steps, results and verification
├── npu.f, Bender.yml, npu.core, component.xml   # File list, Bender, FuseSoC, IP-XACT
├── package_ip.py        # Packaging script (runs inside the source project tree)
└── SHA256SUMS.txt       # Checksums of every packaged file
```

## 4. Documentation

- Hardware Architecture Specification: [doc/NPU_IP_HAS_v1.0.pdf](doc/NPU_IP_HAS_v1.0.pdf) ·
  [.docx](doc/NPU_IP_HAS_v1.0.docx)
- Figures: [doc/figures/](doc/figures/README.md)
- Integration manual: [INTEGRATION_GUIDE.md](INTEGRATION_GUIDE.md)

## 5. Quick start

Run the IP testbenches (Verilator ≥ 5 and GCC, on Linux or WSL):

```bash
bash tb/run_tests.sh
```

This lints and simulates the bus adapters, post-processing unit and MIG bridge, and runs the
ping-pong controller in lockstep against the frozen R1 controller. The script exits non-zero on
any failure.

Check file integrity:

```bash
sha256sum -c SHA256SUMS.txt
```
