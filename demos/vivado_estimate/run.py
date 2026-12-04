"""Fresh Vivado NPU implementation and reproducible resource/timing estimate."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
VIVADO=Path('C:/Xilinx/2025.1/Vivado/bin/vivado.bat')
# Seal producer outputs explicitly. Vivado GUI may rewrite dfx_runtime.txt;
# that session metadata is not a physical implementation artifact.
EVIDENCE=('console.log','vivado.log','vivado.jou','progress.txt','implementation.json',
          'npu_synth.dcp','npu_placed.dcp','npu_routed.dcp','synth_utilization.txt','synth_hierarchy.txt',
          'routed_utilization.txt','routed_hierarchy.txt','timing.txt','setup_paths.txt','hold_paths.txt',
          'route_status.txt','drc.txt','methodology.txt','clocks.txt','power_vectorless.txt','implemented_constraints.xdc')

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def require(ok, message):
    if not ok:
        raise ValueError(message)

def sources():
    paths=[*sorted((ROOT/'p4/rtl').glob('*.sv')), HERE/'build.tcl', HERE/'constraints.xdc', HERE/'run.py']
    return {p.relative_to(ROOT).as_posix():sha(p) for p in paths}

def utilization(path):
    text=path.read_text()
    values={}
    for label,key in [('CLB LUTs','lut'),('CLB Registers','ff'),('DSPs','dsp'),('RAMB36/FIFO','ramb36'),('Block RAM Tile','bram_tiles')]:
        match=re.search(r'^\|\s*'+re.escape(label)+r'\*?\s*\|([^\n]+)',text,re.M)
        require(match is not None, 'Missing resource row: '+label)
        fields=[v.strip().replace(',','') for v in match[1].split('|')]
        # Vivado summary columns: Used, Fixed, Prohibited, Available, Util%.
        values[key]=dict(used=float(fields[0]),available=float(fields[3]),percent=float(fields[4]))
    return values

def check(out):
    d=json.loads((out/'execution.json').read_text())
    require(d['status']=='PASS_NPU_OOC_ESTIMATE', 'Implementation not accepted')
    require(d['sources_sha256']==sources(), 'Source changed after build')
    require(set(d['artifacts_sha256'])==set(EVIDENCE),'Physical evidence inventory mismatch')
    for name,digest in d['artifacts_sha256'].items():
        require(sha(out/name)==digest, 'Artifact changed: '+name)
    impl=json.loads((out/'implementation.json').read_text())
    require(impl['setup_slack_ns']>=0 and impl['hold_slack_ns']>=0 and impl['drc_errors']==0 and impl['blackboxes']==0, 'Physical gate failed')
    require(utilization(out/'routed_utilization.txt')==d['resources'], 'Resource summary mismatch')
    print('PASS: fresh NPU route, 100 MHz setup/hold, DRC, complete routing and source/artifact integrity.')
    return d

def summary(out, d):
    impl=d['implementation']
    rows=['# NPU estimate in Vivado', '',
          f'Fresh run: {d["started_utc"]}; Vivado {impl["vivado_version"]}.',
          'Part VCU118: `xcvu9p-flga2104-2L-e`. Top `npu_platform_wrapper`, standalone NPU in out-of-context mode.', '',
          '| Resource | Used | Available on FPGA | Utilization |', '|---|---:|---:|---:|']
    for key,label in [('lut','CLB LUT'),('ff','FF'),('dsp','DSP'),('ramb36','RAMB36'),('bram_tiles','BRAM tile')]:
        r=d['resources'][key]
        rows.append(f'| {label} | {r["used"]:g} | {r["available"]:g} | {r["percent"]:.2f}% |')
    rows += ['', f'- Target clock: **100 MHz (10 ns)**.',
             f'- Setup WNS: **{impl["setup_slack_ns"]:+.3f} ns**; hold WHS: **{impl["hold_slack_ns"]:+.3f} ns**.',
             f'- DRC error: **{impl["drc_errors"]}**; blackbox: **{impl["blackboxes"]}**; routing complete.',
             '- LUT counts come from `CLB LUTs` in report_utilization and account for Vivado\'s LUT packing; LUT cells are not counted by name.', '',
             'The 8×8 array has a theoretical ceiling of 6.4 GMAC/s at 100 MHz (12.8 GOP/s if one MAC counts as two operations).',
             'This is not end-to-end throughput. The existing firmware benchmark measures GEMM 32×32×128: CPU 15.339 ms, CPU+NPU 2.446 ms at the 100 MHz model clock, 6.27× faster.',
             'The benchmark clock is not changed based on the slack of the standalone NPU design to infer a full-SoC speedup.', '',
             '## Estimate scope', '',
             'Includes the NPU, CSR, DMA, isolation wrapper and three FPGA scratchpads; excludes the CVA6 CPU, SoC interconnect, DDR MIG, clock wizard and board pins.',
             'The interface budget assumes 1 ns input/output; the asynchronous reset is false-pathed at the boundary and its release is synchronized inside the wrapper.',
             'Meeting 100 MHz on the standalone NPU does not replace full-SoC timing or a board measurement. No bitstream is generated or loaded.',
             'The power_vectorless.txt report uses only Vivado\'s default estimated activity and includes the static power of the whole FPGA; it is neither a measured NPU power nor the incremental power of adding the NPU.', '',
             '## Reopen', '', 'From the workspace folder:', '', '```powershell',
             r'.\NPU_SoC_P0_Starter_Kit\demos\vivado_estimate\run.cmd gui', '```', '',
             f'Checkpoint routed: `{out / "npu_routed.dcp"}`.',
             'Detailed reports: routed_utilization.txt, routed_hierarchy.txt, timing.txt, setup_paths.txt, drc.txt, methodology.txt, power_vectorless.txt.', '']
    (out/'ESTIMATE.md').write_text('\n'.join(rows),encoding='utf-8')

def build():
    require(VIVADO.is_file(), 'Vivado not found: '+str(VIVADO))
    stamp=datetime.now().strftime('%Y%m%d_%H%M%S')
    out=HERE/('build_'+stamp)
    out.mkdir(exist_ok=False)
    before=sources()
    args=['cmd.exe','/d','/c',str(VIVADO),'-mode','batch','-source',str(HERE/'build.tcl'),
          '-log',str(out/'vivado.log'),'-journal',str(out/'vivado.jou'),'-tclargs',str(out)]
    d=dict(status='RUNNING',started_utc=datetime.now(timezone.utc).isoformat(),command=args,sources_sha256=before)
    record=out/'execution.json'
    record.write_text(json.dumps(d,indent=2)+'\n')
    print('Vivado output: '+str(out),flush=True)
    try:
        with (out/'console.log').open('w') as f:
            p=subprocess.run(args,cwd=out,stdout=f,stderr=subprocess.STDOUT,timeout=7200)
        d['returncode']=p.returncode
        require(p.returncode==0, 'Vivado failed; inspect '+str(out/'console.log'))
        require(before==sources(), 'RTL or build source changed during execution')
        impl=json.loads((out/'implementation.json').read_text())
        route=(out/'route_status.txt').read_text()
        def count(label):
            m=re.search(re.escape(label)+r'\.+\s*:\s*(\d+)',route)
            require(m is not None, 'Missing routing metric '+label)
            return int(m[1])
        require(count('# of routable nets')==count('# of fully routed nets') and count('# of nets with routing errors')==0, 'Routing incomplete')
        require(impl['setup_slack_ns']>=0 and impl['hold_slack_ns']>=0 and impl['drc_errors']==0 and impl['blackboxes']==0, 'Timing/DRC failed; preserve actual reports')
        d.update(status='PASS_NPU_OOC_ESTIMATE',implementation=impl,resources=utilization(out/'routed_utilization.txt'))
        d['artifacts_sha256']={name:sha(out/name) for name in EVIDENCE}
        summary(out,d)
    except Exception:
        d['status']='FAIL'
        raise
    finally:
        d['finished_utc']=datetime.now(timezone.utc).isoformat()
        record.write_text(json.dumps(d,indent=2)+'\n')
    check(out)
    (HERE/'LATEST.txt').write_text(out.as_posix()+'\n')
    print((out/'ESTIMATE.md').read_text(encoding='utf-8'),flush=True)

if __name__=='__main__':
    if sys.stdout is not None:
        sys.stdout.reconfigure(encoding='utf-8')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    parser.add_argument('--gui',action='store_true')
    args=parser.parse_args()
    if args.check or args.gui:
        out=Path((HERE/'LATEST.txt').read_text().strip())
        check(out)
        if args.gui:
            viewer=HERE/'viewer'
            viewer.mkdir(exist_ok=True)
            subprocess.Popen(['cmd.exe','/d','/c',str(VIVADO),'-mode','gui','-source',str(HERE/'open_result.tcl'),
                              '-log',str(viewer/'gui.log'),'-journal',str(viewer/'gui.jou')],cwd=viewer)
    else:
        build()
