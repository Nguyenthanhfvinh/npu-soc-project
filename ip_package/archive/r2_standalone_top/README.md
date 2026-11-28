# Archived: stand-alone R2 top (`npu_top_r2`)

These files come from the `ver_1` branch of the former stand-alone IP repository, which was retired on 2026-11-28.
They are kept for reference only.

| File | Content |
| --- | --- |
| `rtl/npu_top_r2.sv` | Alternative R2 top level built from the stand-alone ping-pong modules |
| `rtl/npu_controller_pingpong.sv` | Stand-alone overlapped controller (READ of chunk c+1 during COMPUTE of chunk c) |
| `rtl/npu_scratchpad_pingpong.sv` | Two-bank scratchpad with independent read/write bank select |
| `tb/npu_top_r2_tb.sv`, `tb/sim_top_r2_main.cpp` | End-to-end Verilator testbench for `npu_top_r2` |
| `Makefile`, `npu_ip.f` | Build rules and file list from that branch, with the paths of the old package layout |

**Superseded.** The current core (`ip_package/npu_v1.0`, `p4/rtl`) integrates the R2 ping-pong
schedule directly in `npu_controller` and `npu_scratchpad` (`ENABLE_PINGPONG=1`). These modules are not used by
the current package and were not re-verified after the integration.

To run them again, copy `rtl/` and `tb/` into a copy of the old package layout. The `Makefile` and
`npu_ip.f` expect `rtl/core/`, `rtl/adapters/` and `rtl/r2_extensions/` relative to the working
directory.
