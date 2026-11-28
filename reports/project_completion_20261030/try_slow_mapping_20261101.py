"""Isolated SS-oriented mapping experiment; never overwrite accepted evidence."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'asic'))
from physical import tool_env
from tools.bootstrap_corner_libraries import BLOBS,git_blob_sha

OUT=ROOT/'asic/build/slow_mapping_20261101'
RECORD=ROOT/'reports/project_completion_20261030/SLOW_MAPPING_20261101.json'
LIB=ROOT/'asic/toolchain/nangate45_corners/Nangate45_slow.lib'
def now():return datetime.now(timezone.utc).isoformat()
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    if OUT.exists() or RECORD.exists():raise SystemExit('Preserve existing experiment')
    OUT.mkdir()
    source=ROOT/'asic/build/synthesis.ys'
    original=ROOT/'asic/platform/nangate45/lib/NangateOpenCellLibrary_typical.lib'
    provenance=ROOT/'asic/toolchain/nangate45_corners/provenance.json'
    if sha(LIB)!=json.loads(provenance.read_text())['libraries'][LIB.name]['sha256']:
        raise ValueError('SS library differs from pinned provenance')
    if git_blob_sha(LIB.read_bytes())!=BLOBS[LIB.name]:
        raise ValueError('SS library differs from the pinned upstream Git blob')
    text=source.read_text()
    if str(original) not in text:raise ValueError('Synthesis library anchor changed')
    text=text.replace(str(original),str(LIB))
    for name in ('npu_asic_mapped.v','npu_asic_mapped.json','synthesis_stat.json'):
        old=str(ROOT/'asic/build'/name)
        if text.count(old)!=1:raise ValueError('Synthesis output anchor changed: '+name)
        text=text.replace(old,str(OUT/name))
    script=OUT/'synthesis.ys';script.write_text(text)
    paths=[Path(__file__),source,script,LIB,ROOT/'asic/toolchain/nangate45_corners/provenance.json',
           ROOT/'asic/physical.py',ROOT/'asic/common.py',
           ROOT/'asic/tools/bootstrap_corner_libraries.py',
           ROOT/'asic/build/npu_asic_mapped.v',
           ROOT/'asic/platform/nangate45/lef/NangateOpenCellLibrary.tech.lef',
           ROOT/'asic/platform/nangate45/lef/NangateOpenCellLibrary.macro.mod.lef',
           ROOT/'asic/constraints/npu_asic.sdc',ROOT/'asic/rtl/npu_asic_top.sv',
           *sorted((ROOT/'p4/rtl').glob('*.sv'))]
    row=dict(status='RUNNING_EXPERIMENT',started_utc=now(),physical_signoff=False,
             scope='SS mapping at 8 ns ABC target with unchanged RTL; ideal-clock, no-wire STA screening only',
             inputs={str(p.relative_to(ROOT)):sha(p) for p in paths},commands=[],artifacts={})
    tools=[Path(shutil.which('yosys')),Path(shutil.which('yosys-abc')),
           ROOT/'asic/toolchain/openroad/usr/bin/openroad']
    row['tools']={str(p):sha(p) for p in tools}
    def save():RECORD.write_text(json.dumps(row,indent=2)+'\n')
    def run(command,name,timeout):
        log=OUT/(name+'.log');item=dict(command=list(map(str,command)),started_utc=now(),log=str(log.relative_to(ROOT)))
        def limit():resource.setrlimit(resource.RLIMIT_AS,(2048*1024**2,2048*1024**2))
        row['active_command']=item;save()
        with log.open('w') as stream:
            process=subprocess.Popen(command,cwd=ROOT,env=tool_env(),stdout=stream,stderr=subprocess.STDOUT,
                                     preexec_fn=limit,start_new_session=True)
            try:code=process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                try:os.killpg(process.pid,signal.SIGTERM)
                except ProcessLookupError:pass
                try:process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid,signal.SIGKILL);process.wait()
                code=124
        item.update(returncode=code,finished_utc=now(),log_sha256=sha(log))
        row['commands'].append(item);row.pop('active_command',None);save()
        if code:raise ValueError('Native command failed: '+name)
    save()
    try:
        run(['yosys','-Q','-T','-s',str(script)],'synthesis',3600)
        mapped=json.loads((OUT/'npu_asic_mapped.json').read_text())
        cells=mapped['modules']['npu_asic_top']['cells']
        if not cells or any(c['type'].startswith('$') or c['type'] not in mapped['modules']
                            or 'RAMB' in c['type'] or 'DSP48' in c['type'] for c in cells.values()):
            raise ValueError('Empty, unmapped or FPGA cells remain after SS mapping')
        stat=json.loads((OUT/'synthesis_stat.json').read_text())
        row['mapping_metrics']=dict(cell_count=len(cells),cell_area_um2=stat['modules']['\\npu_asic_top']['area'])
        del mapped,cells,stat
        save()
        for name,netlist in [('baseline',ROOT/'asic/build/npu_asic_mapped.v'),('ss_mapped',OUT/'npu_asic_mapped.v')]:
            metrics=OUT/(name+'_ideal_metrics.json');sta=OUT/(name+'.tcl')
            sta.write_text('\n'.join([f'read_liberty {LIB}',
                f'read_lef {ROOT/"asic/platform/nangate45/lef/NangateOpenCellLibrary.tech.lef"}',
                f'read_lef {ROOT/"asic/platform/nangate45/lef/NangateOpenCellLibrary.macro.mod.lef"}',
                f'read_verilog {netlist}',
                'link_design npu_asic_top',f'read_sdc {ROOT/"asic/constraints/npu_asic.sdc"}',
                'report_checks -path_delay max -group_count 5 -format full_clock_expanded',
                f'set fp [open {metrics} w]',
                'puts $fp [format {\u007b"setup_wns_ns": %.9f, "hold_wns_ns": %.9f, "setup_tns_ns": %.9f\u007d} [sta::worst_slack -max] [sta::worst_slack -min] [sta::total_negative_slack -max]]',
                'close $fp','exit','']))
            run([str(ROOT/'asic/toolchain/openroad/usr/bin/openroad'),'-exit',str(sta)],name,600)
            row[name]=json.loads(metrics.read_text());save()
        if row['inputs']!={str(p.relative_to(ROOT)):sha(p) for p in paths}:raise ValueError('Experiment source changed')
        if row['tools']!={str(p):sha(p) for p in tools}:raise ValueError('Experiment tool changed')
        row['status']='COMPLETED_IDEAL_STA_SCREENING_NOT_ROUTED'
    except Exception as exc:
        row.update(status='FAILED_EXPERIMENT',error=str(exc));raise
    finally:
        row['finished_utc']=now()
        row['artifacts']={str(p.relative_to(ROOT)):sha(p) for p in OUT.rglob('*') if p.is_file()}
        save()
    print(json.dumps({k:row[k] for k in ('status','baseline','ss_mapped')},indent=2))

if __name__=='__main__':main()
