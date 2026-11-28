"""Prove every public CSR output against the unmodified canonical CSR RTL."""
from datetime import datetime,timezone
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'asic'))
from prove_eqy import PREFIX,strategy,tool_inputs
from eqy_boundaries import select_boundaries,match_rules,frontend_tail

OUT=ROOT/'asic/build/parallel_csr_eqy_20261101'
RECORD=ROOT/'reports/project_completion_20261030/PARALLEL_CSR_EQY_20261101.json'
def now():return datetime.now(timezone.utc).isoformat()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def key(p):return p.relative_to(ROOT).as_posix() if p.is_relative_to(ROOT) else str(p)

def main():
    if OUT.exists() or RECORD.exists():raise SystemExit('Preserve existing CSR proof attempt')
    OUT.mkdir()
    source=ROOT/'p4/rtl/npu_csr.sv';prototype=ROOT/'asic/build/parallel_csr_20261101/npu_csr.sv'
    paths=[Path(__file__),source,prototype,ROOT/'asic/prove_eqy.py',ROOT/'asic/eqy_boundaries.py',*tool_inputs()]
    row=dict(status='RUNNING',started_utc=now(),physical_signoff=False,initial_state_equivalence_proven=False,
             scope='Standalone full CSR module, all public outputs, undef-aware EQY/PDR after async2sync; no canonical RTL promotion or timing claim',
             assumptions=['No reset waveform or RTL state initialization imposed; digital single-clock HDL refinement'],
             inputs={key(p):sha(p) for p in paths},commands=[],artifacts={})
    def save():RECORD.write_text(json.dumps(row,indent=2)+'\n')
    env=dict(os.environ,PATH=str(PREFIX/'bin')+os.pathsep+os.environ['PATH'])
    def run(command,name,timeout):
        log=OUT/(name+'.log');item=dict(command=command,started_utc=now(),log=key(log))
        def limit():resource.setrlimit(resource.RLIMIT_AS,(1024*1024**2,1024*1024**2))
        with log.open('w') as stream:
            process=subprocess.Popen(command,cwd=ROOT,env=env,stdout=stream,stderr=subprocess.STDOUT,
                                     preexec_fn=limit,start_new_session=True)
            try:code=process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                try:os.killpg(process.pid,signal.SIGTERM)
                except ProcessLookupError:pass
                try:process.wait(timeout=10)
                except subprocess.TimeoutExpired:os.killpg(process.pid,signal.SIGKILL);process.wait()
                code=124
        item.update(returncode=code,finished_utc=now(),log_sha256=sha(log))
        row['commands'].append(item);save()
        if code:raise ValueError('CSR proof command did not pass: '+name)
    save()
    try:
        for side,path in [('gold',source),('gate',prototype)]:
            script=OUT/(side+'.ys')
            script.write_text('\n'.join([f'read_verilog -sv {path}',
                'synth -top npu_csr -flatten -noabc',*frontend_tail(OUT/(side+'.json'),OUT/(side+'.il'))])+'\n')
            run(['/usr/bin/yosys','-Q','-T','-s',str(script)],side,120)
        bounds=select_boundaries(json.loads((OUT/'gold.json').read_text()),
                                 json.loads((OUT/'gate.json').read_text()),'npu_csr')
        row['public_port_count']=len(bounds['ports']);row['state_cut_count']=len(bounds['state_wires']);save()
        config=OUT/'proof.eqy';work=OUT/'proof'
        config.write_text('\n'.join(['[gold]',f'read_rtlil {OUT/"gold.il"}',
            '[gate]',f'read_rtlil {OUT/"gate.il"}',match_rules(bounds,'npu_csr'),strategy(False,120)]))
        run([str(PREFIX/'bin/eqy'),'--yosys','/usr/bin/yosys','--abc','/usr/bin/yosys-abc',
             '-j','1','-k','-d',str(work),str(config)],'eqy',600)
        targets=(work/'summary_targets.list').read_text().splitlines()
        partitions=(work/'partition.list').read_text().splitlines()
        if not (work/'PASS').exists() or not targets or len(targets)!=len(partitions):
            raise ValueError('CSR proof coverage incomplete')
        for target in targets:
            p=work/target
            if not p.resolve().is_relative_to(work.resolve()) or not target.endswith('/pdr/status') or p.read_text().strip()!='PASS':
                raise ValueError('CSR partition unproven: '+target)
        if row['inputs']!={key(p):sha(p) for p in paths}:raise ValueError('CSR proof source changed')
        row.update(status='PASS_FULL_CSR_EQY_PDR_UNDEF_AWARE',partition_count=len(partitions),passed_partition_count=len(targets))
    except Exception as exc:
        row.update(status='UNPROVEN',error=str(exc));raise
    finally:
        row['finished_utc']=now();row['artifacts']={key(p):sha(p) for p in OUT.rglob('*') if p.is_file()};save()
    print(row['status'],row['partition_count'],'required partitions')

if __name__=='__main__':main()
