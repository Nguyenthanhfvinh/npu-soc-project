#!/usr/bin/env bash
# Read-only freshness pass over every runner, normal and -O. Prints one line per check.
cd /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit || exit 2
export PYTHONDONTWRITEBYTECODE=1
fail=0
one() {
  out=$("$@" 2>&1); rc=$?
  [ $rc -eq 0 ] || fail=$((fail+1))
  printf 'rc=%s | %s | %s\n' "$rc" "$*" "$(printf '%s' "$out" | tail -1 | cut -c1-150)"
}
for o in "" "-O"; do
  for s in tools/cleanup/run_p1.py p2/05_soc_integration_verification/verify_handoff.py \
           p3/01_golden_model_vectors/run_verification.py p3/02_quantized_mlp_cnn/run_verification.py \
           p3/03_systemc_tlm_vp/run_verification.py p3/04_trained_workloads/verify_trained.py \
           p4/run_verification.py platform/cheshire_v0/verify_platform.py \
           p4/platform_integration/run_verification.py p4/soc_boot/run_verification.py \
           tools/csr_width/verify.py tools/csr_width/validate_followup.py; do
    one python3 $o $s --check
  done
done
cd fpga/vcu118 || exit 2
for st in closure_queue_full_r2_20261115 closure_queue_locality_r2_20261116 closure_queue_locality_r2_verified_20261116; do
  one python3 -c "import sys;sys.path.insert(0,'scripts');import run_closure;run_closure.check('$st');print('checked $st')"
done
one python3 -c "import sys;sys.path.insert(0,'scripts');import verify_queue_soc_lineage as v,verify_queue_soc as q;q.candidate=v.bound_candidate('closure_queue_locality_r2_20261116');v.ROOT_STAGE='closure_queue_full_r2_20261115';q.check();print('cpu gate checked')"
echo "FAILED=$fail"
