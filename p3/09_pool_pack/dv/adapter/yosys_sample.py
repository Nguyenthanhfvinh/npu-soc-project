import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

from ready_controls import ram
from run_qualification import ROOT as r, runner

b = Path(sys.argv[1]).resolve()
if r / "obj_dir" not in b.parents:
    raise ValueError("build must be in obj_dir")
d = b / "yosys"
d.mkdir(parents=True, exist_ok=True)
(b / "temp").mkdir(exist_ok=True)

os.environ.update(TEMP=str(b/'temp'),TMP=str(b/'temp'),TMPDIR=str(b/'temp'),
                  WSLENV=os.environ.get('WSLENV','').strip(':')+':TMPDIR/p')
def run(cmd, cwd, log, timeout=160):
    p=subprocess.run(cmd,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=timeout)
    out=p.stdout.decode(errors='replace')
    log.write_text(out,encoding='utf-8')
    return p.returncode,out
def synth(script, name):
    ram()
    path=d/f'{name}.ys'
    path.write_text(script,encoding='utf-8')
    return run(['wsl','--cd',runner.wsl_path(r),'-e','yosys',
                '-Q','-T','-s',path.relative_to(r).as_posix()],r,d/f'{name}.log')
for p in ['npu_sram_macro.sv','npu_scratchpad.sv','npu_pool_pack.sv']:
    assert (r/'fpga/zedboard/rtl'/p).exists()
pre='read_verilog -sv -DSYNTHESIS fpga/zedboard/rtl/npu_sram_macro.sv fpga/zedboard/rtl/npu_scratchpad.sv fpga/zedboard/rtl/npu_pool_pack.sv\nhierarchy -top npu_pool_pack\nflatten\nproc\nopt\n'
path=d.relative_to(r).as_posix()
rc,_=synth(pre+f'mutate -list 6 -seed 17 -o {path}/sample.txt\nrename npu_pool_pack pk_clean\ncheck -assert\nwrite_verilog {path}/clean.v\n','generate')
assert rc==0
candidates=[s for s in (d/'sample.txt').read_text(encoding='utf-8').splitlines() if s.startswith('mutate ')]
assert len(set(candidates))==6
for idx,mutation in enumerate(['']+candidates):
    case=d/f's{idx:02d}'
    case.mkdir(exist_ok=True)
    rel=case.relative_to(r).as_posix()
    rc,_=synth(pre+mutation+f'\nrename npu_pool_pack pk_sample\ncheck -assert\nwrite_verilog {rel}/sample.v\n',f'apply-{idx:02d}')
    if rc:
        print(idx,'NETLIST_FAIL',flush=True)
        continue
    rc,log=run(['vlib','work'],case,case/'vlib.log')
    if rc:
        print(idx,'VLIB_FAIL',flush=True)
        continue
    rc,log=run(['vlog','-sv',str(d/'clean.v'),str(case/'sample.v'),str(Path(__file__).with_name("tb_yosys_sample.sv"))],case,case/'vlog.log')
    if rc or 'Errors: 0' not in log:
        print(idx,'COMPILE_FAIL',flush=True)
        continue
    ram()
    rc,log=run(['vsim','-c','-onfinish','stop','tb_yosys_sample',
                '-do','onerror {quit -code 1}; run -all; quit -code 0'],case,case/'run.log')
    markers=re.findall(r'YOSYS_SAMPLE_RESULT errors=(\d+) cycles=(\d+) words=(\d+)',log)
    verdict='UNRESOLVED'
    if rc==0 and len(markers)==1:
        if int(markers[0][0])==0:
            verdict='CLEAN' if idx==0 else 'SURVIVED_SAMPLE'
        elif 'YOSYS_SAMPLE_MISMATCH' in log and idx!=0:
            verdict='DETECTED_SAMPLE'
    print(idx,verdict,rc,markers,flush=True)
    if not idx:
        assert verdict=='CLEAN', 'netlist control failed'
