#!/usr/bin/env bash
# Build and run the IP-package testbenches with Verilator (Linux / WSL).
#   tb/npu_r2_tb.sv + tb/sim_r2_main.cpp  : bus adapters, post-processing unit, MIG status bridge
#   tb/npu_controller_tb.sv               : stage controller vs frozen R1 controller (lockstep + ping-pong checks)
# Exit status is non-zero if any build or test fails. Build products go to tb/obj_dir (not packaged).
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PKG="$(dirname "$HERE")"
OUT="${OUT:-$HERE/obj_dir}"
JOBS="${JOBS:-$(nproc)}"
rm -rf "$OUT"
mkdir -p "$OUT"
cd "$PKG"

R2_SOURCES=(
  rtl/core/npu_sram_macro.sv rtl/core/npu_scratchpad.sv rtl/core/npu_csr.sv
  rtl/adapters/npu_apb_bridge.sv rtl/adapters/npu_axil_bridge.sv rtl/adapters/npu_mig_retire_bridge.sv
  rtl/r2_extensions/npu_postproc.sv
  tb/npu_r2_tb.sv
)
PP_SOURCES=(
  tb/reference/npu_controller_r1.sv rtl/core/npu_controller.sv tb/npu_controller_tb.sv
)

echo "== lint: adapters, R2 extension and controller"
verilator --lint-only -Wall -Wno-DECLFILENAME -Wno-UNUSEDSIGNAL -Wno-UNUSEDPARAM -Wno-PINCONNECTEMPTY \
  --top-module npu_r2_tb "${R2_SOURCES[@]}"
verilator --lint-only -Wall -Wno-DECLFILENAME -Wno-UNUSEDSIGNAL -Wno-WIDTHEXPAND -Wno-WIDTHTRUNC \
  --top-module npu_controller rtl/core/npu_controller.sv

echo "== build + run: npu_r2_tb"
gcc -std=c11 -O2 -Wall -Wextra -Werror -Isw/include -c sw/src/cpu_ops.c -o "$OUT/cpu_ops.o"
verilator --cc --exe --build -j "$JOBS" --assert -Wno-fatal -Wno-lint -Wno-style \
  -Mdir "$OUT/r2" --top-module npu_r2_tb -CFLAGS "-I$PKG/sw/include -O1" \
  "${R2_SOURCES[@]}" tb/sim_r2_main.cpp "$OUT/cpu_ops.o" > "$OUT/r2_build.log"
"$OUT/r2/Vnpu_r2_tb"

echo "== build + run: npu_controller_tb"
verilator --binary --timing --timescale 1ns/1ps --assert -j "$JOBS" -Wno-fatal -Wno-lint -Wno-style \
  -Mdir "$OUT/pp" --top-module npu_controller_tb "${PP_SOURCES[@]}" > "$OUT/pp_build.log"
"$OUT/pp/Vnpu_controller_tb"

echo "== all IP-package tests PASS"
