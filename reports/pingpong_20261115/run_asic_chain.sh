#!/usr/bin/env bash
# Re-run the ASIC branch (asic/README.md order) on the ping-pong RTL. Stops at the first failing stage.
cd "$(dirname "$0")/../.." || exit 2
LOG=reports/pingpong_20261115/asic_chain.log
: > "$LOG"
step() {
  echo "=== $(date -u +%FT%TZ) START $*" | tee -a "$LOG"
  "$@" >> "$LOG" 2>&1
  rc=$?
  echo "=== $(date -u +%FT%TZ) END rc=$rc $*" | tee -a "$LOG"
  return $rc
}
for s in "$@"; do
  case "$s" in
    front)
      step python3 -B asic/tools/check_openroad.py || exit 1
      step python3 -B asic/verify_rtl.py || exit 1
      step python3 -B asic/synthesize.py || exit 1
      step python3 -B asic/verify_gate.py || exit 1 ;;
    route)
      step python3 -B asic/physical.py --route || step python3 -B asic/continue_route.py || step python3 -B asic/finish_reports.py || exit 1 ;;
    back)
      step python3 -B asic/postroute_timing.py || exit 1
      step python3 -B asic/audit_constants.py || exit 1
      step python3 -B asic/streamout.py || exit 1
      step python3 -B asic/check_drc.py || exit 1 ;;
  esac
done
echo "=== CHAIN DONE" | tee -a "$LOG"
