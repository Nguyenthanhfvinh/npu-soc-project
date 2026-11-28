#!/usr/bin/env bash
# Cycle baseline for the csr_width parity gate on the ping-pong datapath:
# full CVA6/Cheshire corpus (normal and -O) with the ORIGINAL wide CSR
# (tools/csr_width/reference/npu_csr_original.sv) in place of p4/rtl/npu_csr.sv.
# Runs in an isolated copy with its own HOME so neither the project tree, its
# reports nor the current simulator build are touched.
set -u
SRC=/mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit
B=$HOME/npu-baseline-origcsr
REAL_HOME=$HOME
rm -rf "$B"; mkdir -p "$B/root/reports/soc_boot_20261018" "$B/root/tools" "$B/root/p2/01_register_abi_interfaces" "$B/home/npu-tests" "$B/root/platform"
EX="--exclude=__pycache__ --exclude=reports --exclude=archive --exclude=build --exclude=obj_dir"
rsync -a $EX "$SRC/p4" "$SRC/p3" "$B/root/" || exit 2
rsync -a $EX "$SRC/platform/cheshire_v0" "$B/root/platform/" || exit 2
rsync -a $EX "$SRC/tools/soc_milestone" "$B/root/tools/" || exit 2
rsync -a "$SRC/p2/01_register_abi_interfaces/include" "$B/root/p2/01_register_abi_interfaces/" || exit 2
cp "$SRC/tools/csr_width/reference/npu_csr_original.sv" "$B/root/p4/rtl/npu_csr.sv" || exit 2
ln -s "$REAL_HOME/npu-tests/cheshire-boot" "$B/home/npu-tests/cheshire-boot"
ln -s "$REAL_HOME/npu-tests/tools" "$B/home/npu-tests/tools"
sha256sum "$B/root/p4/rtl/npu_csr.sv" "$SRC/p4/rtl/npu_csr.sv"
# every other design/firmware/test input must be identical to the project tree
( cd "$B/root" && find p4 p3 platform p2 tools -type f ! -path p4/rtl/npu_csr.sv -print0 | sort -z | xargs -0 sha256sum ) > "$B/copy.sha"
( cd "$SRC" && sha256sum -c "$B/copy.sha" --quiet ) || { echo "COPY MISMATCH"; exit 2; }
echo "copy verified: $(wc -l < "$B/copy.sha") files identical, CSR replaced"
export HOME=$B/home PYTHONDONTWRITEBYTECODE=1
unset PYTHONOPTIMIZE
cd "$B/root" || exit 2
echo "=== $(date -u +%FT%TZ) build"
python3 tools/soc_milestone/build_boot.py || exit 3
echo "=== $(date -u +%FT%TZ) corpus normal + -O"
python3 p4/soc_boot/verify_boot.py --out reports/soc_boot_20261018/normal.json > reports/soc_boot_20261018/normal.txt 2>&1 &
P1=$!
python3 -O p4/soc_boot/verify_boot.py --out reports/soc_boot_20261018/optimized.json > reports/soc_boot_20261018/optimized.txt 2>&1 &
P2=$!
wait $P1; R1=$?; wait $P2; R2=$?
echo "=== $(date -u +%FT%TZ) done normal=$R1 optimized=$R2"
[ $R1 -eq 0 ] && [ $R2 -eq 0 ] || { tail -5 reports/soc_boot_20261018/normal.txt reports/soc_boot_20261018/optimized.txt; exit 4; }
D=$SRC/reports/pingpong_20261115/csr_baseline_origcsr
mkdir -p "$D"
cp reports/soc_boot_20261018/normal.json reports/soc_boot_20261018/optimized.json reports/soc_boot_20261018/normal.txt reports/soc_boot_20261018/optimized.txt reports/soc_boot_20261018/firmware.bin reports/soc_boot_20261018/firmware.elf "$B/copy.sha" "$D/"
sha256sum "$B/root/p4/rtl/npu_csr.sv" > "$D/csr_used.sha"
echo BASELINE_DONE
