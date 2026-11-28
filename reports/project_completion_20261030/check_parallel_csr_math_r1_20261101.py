"""Prove the private CSR address identities and reject an adjacency mutation."""
from datetime import datetime,timezone
import hashlib
import json
import os
from pathlib import Path
import resource
import re
import shutil
import signal
import subprocess

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'asic/build/parallel_csr_20261101'
RECORD=ROOT/'reports/project_completion_20261030/PARALLEL_CSR_MATH_R1_20261101.json'
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def now():return datetime.now(timezone.utc).isoformat()

def main():
    if RECORD.exists():raise SystemExit('Preserve existing proof experiment')
    preparation=OUT/'PREPARATION.json';prepared=json.loads(preparation.read_text())
    for name,digest in prepared['files'].items():
        if sha(ROOT/name)!=digest:raise ValueError('Prototype preparation changed: '+name)
    original=(OUT/'lemmas.sv').read_text()
    old='(a<=last && asum[63:0]<=last)'
    if original.count(old)!=1:raise ValueError('Range lemma anchor changed')
    strict=OUT/'strict_lemmas.sv';strict.write_text(original.replace(old,'(asum[63:0]<=last)'))
    yosys=Path(shutil.which('yosys'))
    paths=[Path(__file__),preparation,strict,yosys,*[ROOT/n for n in prepared['files']]]
    key=lambda p:p.relative_to(ROOT).as_posix() if p.is_relative_to(ROOT) else str(p)
    row=dict(status='RUNNING',started_utc=now(),physical_signoff=False,
             scope='64-bit address arithmetic identities only; not full CSR equivalence or timing acceptance',
             inputs={key(p):sha(p) for p in paths},commands=[],artifacts={})
    def save():RECORD.write_text(json.dumps(row,indent=2)+'\n')
    save()
    try:
        for name in ('overflow_eq','fit_eq','overlap_eq','bad_overlap_eq'):
            script=OUT/(name+'_r1.ys');log=OUT/(name+'_r1.log');trace=OUT/(name+'_r1.vcd')
            verify='' if name=='bad_overlap_eq' else '-verify '
            script.write_text(f'read_verilog -sv {strict}\nprep -top lemma\nflatten\nopt\n'
                f'sat {verify}-prove {name} 1 -show-inputs -show-outputs -dump_vcd {trace}\n')
            command=[str(yosys),'-Q','-T','-s',str(script)]
            item=dict(command=command,started_utc=now(),log=key(log))
            def limit():resource.setrlimit(resource.RLIMIT_AS,(768*1024**2,768*1024**2))
            with log.open('w') as stream:
                process=subprocess.Popen(command,cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT,
                                         preexec_fn=limit,start_new_session=True)
                try:code=process.wait(timeout=120)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid,signal.SIGKILL);process.wait();code=124
            item.update(returncode=code,finished_utc=now(),log_sha256=sha(log))
            row['commands'].append(item);save()
            text=log.read_text()
            if name=='bad_overlap_eq':
                if code!=0 or 'model found: FAIL' not in text or not trace.exists():
                    raise ValueError('Adjacency mutation was not rejected with a native counterexample')
                wave=trace.read_text();header,body=wave.split('$enddefinitions $end',1)
                names={m[1]:m[2].lstrip(chr(92)) for m in re.findall(r'\$var\s+\w+\s+(\d+)\s+(\S+)\s+(\S+)',header)}
                values={}
                for line in body.splitlines():
                    if line.startswith('b'):
                        value,identifier=line[1:].split();values[identifier]=int(value,2)
                    elif line and line[0] in '01':values[line[1:]]=int(line[0])
                witness={names[k]:v for k,v in values.items() if k in names}
                a,b,alen,blen=(witness[k] for k in ('a','b','alen','blen'))
                clean=alen>0 and blen>0 and a+alen<=2**64 and b+blen<=2**64
                actual=(a<=b+blen-1 and b<=a+alen-1)
                mutant=(b-a<=alen if a<=b else a-b<=blen)
                if not clean or actual==mutant or witness['bad_overlap_eq']!=0:
                    raise ValueError('Native witness does not reproduce the adjacency bug')
                row['negative_counterexample']=dict(**witness,original_overlap=actual,mutated_overlap=mutant)

            elif code!=0 or 'no model found: SUCCESS' not in text:
                raise ValueError('Arithmetic identity unproven: '+name)
            print(name,code,'expected negative' if name.startswith('bad_') else 'proved',flush=True)
        if row['inputs']!={key(p):sha(p) for p in paths}:raise ValueError('Proof experiment source changed')
        row['status']='PASS_ARITHMETIC_IDENTITIES_AND_NEGATIVE_CONTROL'
    except Exception as exc:
        row.update(status='UNPROVEN',error=str(exc));raise
    finally:
        row['finished_utc']=now()
        row['artifacts']={key(p):sha(p) for p in OUT.glob('*') if p.is_file()}
        save()

if __name__=='__main__':main()
