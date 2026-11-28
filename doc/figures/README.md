# Figures of the NPU architecture specification

Figures of the NPU architecture. Since 2026-11-22 the single specification is
[NPU_IP_HAS_v1.0](../../reports/do_an_npu/NPU_IP_HAS_v1.0.md), which links these renders in appendix J.5.
Block diagrams are draw.io sources (`.drawio`), timing diagrams are WaveDrom sources (`.json5`).
Edit the diagram sources, then re-render.

| Figure | Source | Shows |
| --- | --- | --- |
| Figure 2-1 | `npu_top.drawio` | Top level: Blocks No. 1 to 8, CSR and supervisor register buses, AXI4 DMA master, commit and reset handshake |
| Figure 4-1 | `npu_datapath.drawio` | Compute datapath: feeder, lane skew, 8×8 PE array, collector, valid/flush pipeline |
| Figure 4-2 | `npu_isolation.drawio` | Isolation and commit guard: supervisor window, guard, DDR commit fence, ownership/reset sequencing |
| Figure 5-1 | `npu_wave_job.json5` | One single-tile job: MMIO configuration, START snapshot, five stages, commit-gated last B, DONE IRQ and W1C |
| Figure 5-2 | `npu_wave_isolation.json5` | Protocol fault, FAULT_HOLD, boundary drain, two-sample qualified ACK, RECOVER and RELEASE |

Fill colours (one synchronous clock domain `clk_i`): blue `#DAE8FC` control/CSR/DMA, orange
`#FFE6CC` compute datapath, green `#D5E8D4` scratchpad SRAM, purple `#E1D5E7` isolation/commit.

## Rendering

```sh
python render_figures.py                 # every .drawio and .json5 in this folder
python render_figures.py npu_top.drawio  # one figure
```

Tools: draw.io desktop (`DRAWIO`), wavedrom-cli 3.2.0 (`WAVEDROM_CLI`, otherwise the npm cache or
`npx`), and Edge or Chrome (`BROWSER`) for the waveform PNG. In WaveDrom node lanes, use `.` under
gap bars: every other character is a node name and is drawn.
