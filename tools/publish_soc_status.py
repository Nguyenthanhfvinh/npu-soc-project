"""Publish only measured SoC CPU/DDR gates; preserve a separate FPGA timing gate."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
import argparse, hashlib, json, os, re, statistics, subprocess, sys

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'reports/soc_boot_20261018'
CHECKS = ['tools/cleanup/run_p1.py',
          'p2/05_soc_integration_verification/verify_handoff.py',
          'p3/01_golden_model_vectors/run_verification.py',
          'p3/02_quantized_mlp_cnn/run_verification.py',
          'p3/03_systemc_tlm_vp/run_verification.py',
          'p3/04_trained_workloads/verify_trained.py', 'p4/run_verification.py',
          'platform/cheshire_v0/verify_platform.py',
          'p4/platform_integration/run_verification.py', 'p4/soc_boot/run_verification.py']

def now(): return datetime.now(timezone.utc).isoformat()
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p): return json.loads((ROOT / p).read_text(encoding='utf-8-sig'))
def save(p, d): p.write_text(json.dumps(d, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
def require(ok, msg):
    if not ok: raise ValueError(msg)
def integer(n): return f'{n:,}'.replace(',', ' ')
def number(n): return integer(int(n)) if n == int(n) else f'{n:,.1f}'.replace(',', ' ')

def active_sources():
    files = set()
    for name in ('p0','p1','p2','p3','p4','platform','tools','fpga'):
        folder = ROOT/name
        files.update(p for p in folder.rglob('*') if p.is_file() and
                     not any(part in ('reports','archive','__pycache__') for part in p.relative_to(folder).parts)
                     and p.name != 'SHA256SUMS.txt' and
                     (name != 'fpga' or (not any(t in ('build','.Xil') for t in p.relative_to(folder).parts)
                      and (p.suffix in ('.py','.sv','.tcl','.json','.md','.h') or p.name in ('Makefile','.gitignore')))))
    return {p.relative_to(ROOT).as_posix():sha(p) for p in sorted(files)}

def execution_artifacts():
    files = {ROOT/'reports/technical_cleanup_20261018/p0_p1_regression.json'}
    for name in ('p0','p1','p2','p3','p4','platform','fpga'):
        folder = ROOT/name
        files.update(p for p in folder.rglob('*') if p.is_file() and
                     'reports' in p.relative_to(folder).parts and
                     not any(part in ('archive','__pycache__','build','.Xil') for part in p.relative_to(folder).parts))
    for mode in ('normal','optimized'):
        files.update((OUT/(mode+'_cases')).glob('*.txt'))
    progress=ROOT/'fpga/vcu118/reports/implementation_progress.json'
    if progress.exists():
        active=json.loads(progress.read_text())
        execution=progress.parent/(active['stage']+'_execution.json')
        if active['state']=='FINISHED':
            require(execution.exists() and sha(execution)==active['execution_sha256'] and
                    not active['unsealed_streams'],'Completed FPGA progress differs from its execution')
        else:
            require(active['state'] in ('RUNNING_UNSEALED','RESUMING_FROM_PHYSOPT'), 'Unknown FPGA progress state')
            require(not execution.exists(),'Active FPGA attempt finished; refresh its progress record')
            files.difference_update(ROOT/name for name in active['unsealed_streams'])
    return {p.relative_to(ROOT).as_posix():sha(p) for p in sorted(files)}

def manifests():
    for folder in (ROOT / 'p4', ROOT / 'platform/cheshire_v0'):
        paths = sorted(p for p in folder.rglob('*') if p.is_file()
                       and '__pycache__' not in p.parts and p.name != 'SHA256SUMS.txt')
        (folder / 'SHA256SUMS.txt').write_text(''.join(
            f'{sha(p)}  {p.relative_to(folder).as_posix()}\n' for p in paths))

def metrics(result):
    rows = {}
    for name, executions in [('vectors', result['vectors'])] + [
        (m['model'], [c['execution'] for c in m['cases']]) for m in result['models']]:
        cycles = [x['cycles'] for x in executions]
        bandwidth = [x['aggregate_bus_MB_s'] for x in executions]
        rows[name] = dict(executions=len(executions), cycles_min=min(cycles),
                          cycles_median=statistics.median(cycles), cycles_max=max(cycles),
                          bus_MB_s_min=min(bandwidth), bus_MB_s_median=statistics.median(bandwidth),
                          bus_MB_s_max=max(bandwidth),
                          npu_bus_MB_s_median=statistics.median(
                              (x['npu_read_beats']+x['npu_write_beats'])*8*100/x['cycles'] for x in executions),
                          physically_written_byte_MB_s_median=statistics.median(
                              x['ddr_written_bytes']*100/x['cycles'] for x in executions),
                          retired_instructions=sum(x['retired_instructions'] for x in executions),
                          fence_instructions=sum(x['fence_instructions'] for x in executions),
                          wfi_instructions=sum(x['wfi_instructions'] for x in executions),
                          mret_instructions=sum(x['mret_instructions'] for x in executions))
    return rows

def run():
    from csr_width.publish import run as publish_latest
    return publish_latest()


def check():
    a = load('PROJECT_STATUS_AUDIT.json')
    require(a['status'] in ('PASS_SOC_CPU_RTL_GATES_TIMING_BLOCKED',
                           'PASS_SOC_CPU_RTL_GATES_WRAPPER_TIMING_PASS',
                           'PASS_SOC_CPU_RTL_GATES_WRAPPER_TIMING_FAIL',
                           'PASS_SOC_CPU_RTL_AND_VCU118_BITSTREAM_BUILD',
                           'SOC_CPU_RTL_PASS_VCU118_BUILD_INCOMPLETE'), 'Unexpected delivery status')
    if a['status'] in ('PASS_SOC_CPU_RTL_AND_VCU118_BITSTREAM_BUILD','SOC_CPU_RTL_PASS_VCU118_BUILD_INCOMPLETE'):
        fpga=a['fpga_vcu118']
        require(load(fpga['path'])['status']==fpga['status'],'Full FPGA build status differs from its record')
        require((a['status']=='PASS_SOC_CPU_RTL_AND_VCU118_BITSTREAM_BUILD') ==
                (fpga['status']=='PASS_BITSTREAM_BUILD'),'Full FPGA delivery scope differs from measured gate')
    require(a['skip_count'] == a['hash_mismatch_count'] == 0 and len(a['freshness_checks']) == 20, 'Incomplete audit')
    require(sha(ROOT/'PROJECT_STATUS_REPORT.md') == a['project_report_sha256'], 'Report changed')
    require(sha(Path(__file__)) == a['publisher_sha256'], 'Publisher changed')
    require(active_sources() == a['active_source_fingerprints'], 'Active source/spec inventory changed since freshness verification')
    require(execution_artifacts() == a['execution_artifact_fingerprints'], 'Execution artifact inventory changed since freshness verification')
    require(sha(Path(a['native_simulator']['path'])) == a['native_simulator']['sha256'], 'Native simulator changed')
    for p, h in a['compiled_assertion_samples']['files'].items():
        require(sha(Path(p)) == h, 'Generated assertion evidence changed')
    for r in a['records'].values(): require(sha(ROOT/r['path']) == r['sha256'], 'Record changed: ' + r['path'])
    for r in a['freshness_checks']: require(sha(ROOT/r['log']) == r['log_sha256'] and r['returncode'] == 0, 'Freshness evidence changed')
    for p, h in a['soc_evidence'].items(): require(sha(ROOT/p) == h, 'SoC evidence changed: ' + p)
    cpu = load(a['records']['CPU_RTL']['path'])
    for p, h in cpu['native_inputs'].items():
        require(sha(Path(p)) == h, 'Native Cheshire/CVA6 source changed')
    for folder, entry in {**a['active_manifests'], **a['additional_manifests']}.items():
        manifest = ROOT/folder/'SHA256SUMS.txt'
        require(sha(manifest) == entry['sha256'], 'Manifest changed: ' + folder)
        for line in manifest.read_text().splitlines():
            h, name = line.split('  ', 1); require(sha(ROOT/folder/name) == h, 'Package hash mismatch')
    require(a['active_manifest_count'] == 9, 'Nine package manifests required')
    wrapper = a.get('wrapper_implementation')
    timing = wrapper['status'] if wrapper else 'BLOCKED'
    print('SOC AUDIT PASS: 20 freshness checks, 9/9 original manifests, zero mismatches/skips; CPU RTL gates PASS, VCU118 wrapper OOC timing ' + timing + '; full build=' + a.get('fpga_vcu118',{}).get('status','NOT_RECORDED'))

if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',action='store_true');p.add_argument('--check',action='store_true');args=p.parse_args()
    if args.run: run()
    elif args.check: check()
    else: p.error('select --run or --check')
