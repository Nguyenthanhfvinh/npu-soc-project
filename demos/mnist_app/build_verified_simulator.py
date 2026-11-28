"""Clean build from production RTL with passive PE/CPU execution monitors."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
BUILD=HERE/'rtl_build'
SOC=ROOT/'p4/soc_boot'


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def project_inputs():
    paths=[*sorted((ROOT/'p4/rtl').glob('*.sv')),*sorted(SOC.glob('*.sv')),
           SOC/'simulator.cpp',ROOT/'p4/assertions/npu_assertions.sv',
           ROOT/'p4/platform_integration/RAMB36E2_verilator.v',
           ROOT/'platform/cheshire_v0/cheshire_npu_cfg_pkg.sv',
           ROOT/'reports/soc_boot_20261018/cheshire.f',HERE/'build_verified_simulator.py']
    return {p.relative_to(ROOT).as_posix():sha(p) for p in paths}


def native_inputs(flist):
    paths=set()
    for line in flist.splitlines():
        if line.startswith('/'):
            paths.add(Path(line))
        elif line.startswith('+incdir+'):
            folder=Path(line[8:])
            paths.update(p for p in folder.rglob('*') if p.is_file() and p.suffix in ('.sv','.svh','.v','.vh','.h'))
    return {str(p):sha(p) for p in sorted(paths)}


def build():
    if os.name=='nt':
        raise ValueError('Run this clean Verilator build inside Ubuntu WSL.')
    if BUILD.exists():
        archive=HERE/'build_history'
        archive.mkdir(exist_ok=True)
        BUILD.rename(archive/('rtl_build_'+datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S_%f')))
    BUILD.mkdir(exist_ok=False)
    project=project_inputs()
    flist=ROOT/'reports/soc_boot_20261018/cheshire.f'
    native=native_inputs(flist.read_text())
    # Snapshot the exact upstream compilation inputs in content-addressed files.
    snapshots=BUILD/'source_snapshots'
    snapshots.mkdir()
    upstream={}
    for name,digest in native.items():
        copy=snapshots/(digest+Path(name).suffix)
        if not copy.exists():
            copy.write_bytes(Path(name).read_bytes())
        upstream[name]=copy.relative_to(HERE).as_posix()
    top=(SOC/'npu_cheshire_soc.sv').read_text()
    marker='output wire isolation_ack_o'
    if top.count(marker)!=1:
        raise ValueError('Monitor insertion point changed')
    top=top.replace(marker,'output logic [63:0] audit_mac_count_o, output logic [31:0] audit_job_starts_o, audit_compute_starts_o,\n '+marker)
    monitor='''
 // Passive audit monitors: observe actual PE operand-valid and clock enables.
 wire [63:0] audit_mac_mask;
 for(genvar ar=0;ar<8;ar++)begin:audit_rows
  for(genvar ac=0;ac<8;ac++)begin:audit_cols
   assign audit_mac_mask[ar*8+ac]=
    npu.core.compute.array.rows[ar].cols[ac].pe.rst_ni &&
    npu.core.compute.array.rows[ar].cols[ac].pe.ce_i &&
    !npu.core.compute.array.rows[ar].cols[ac].pe.flush_i &&
    npu.core.compute.array.rows[ar].cols[ac].pe.av_i &&
    npu.core.compute.array.rows[ar].cols[ac].pe.bv_i;
  end
 end
 always_ff @(posedge clk_i or negedge rst_ni)begin
  if(!rst_ni)begin audit_mac_count_o<=0;audit_job_starts_o<=0;audit_compute_starts_o<=0;end
  else begin
   audit_mac_count_o<=audit_mac_count_o+$countones(audit_mac_mask);
   if(npu.core.csr_start)audit_job_starts_o<=audit_job_starts_o+1;
   if(npu.core.comp_start && npu.core.comp_ready)audit_compute_starts_o<=audit_compute_starts_o+1;
  end
 end
'''
    top=top.replace(' import cheshire_pkg::*;',monitor+'\n import cheshire_pkg::*;',1)
    instrumented=BUILD/'npu_cheshire_soc_monitored.sv'
    instrumented.write_text(top)
    harness=(SOC/'simulator.cpp').read_text()
    harness=harness.replace('uint64_t cycles=0,','uint64_t rdcycles=0,rdinstrets=0;\n uint64_t cycles=0,',1)
    harness=harness.replace('if(insn==0x0ff0000f)++fences;',
                            'if((insn&0xfffff07f)==0xc0002073)++rdcycles;if((insn&0xfffff07f)==0xc0202073)++rdinstrets;\n    if(insn==0x0ff0000f)++fences;',1)
    point=' d->final();return 0;'
    if harness.count(point)!=1:
        raise ValueError('Harness insertion point changed')
    harness=harness.replace(point,''' image.close();
 {std::ifstream f(argv[3]);std::string s((std::istreambuf_iterator<char>(f)),{});s.pop_back();std::ofstream q(argv[3]);
  q<<s<<",\\\"audit_mac_events\\\":"<<d->audit_mac_count_o<<",\\\"audit_job_starts\\\":"<<d->audit_job_starts_o
   <<",\\\"audit_compute_starts\\\":"<<d->audit_compute_starts_o<<",\\\"retired_rdcycle\\\":"<<rdcycles<<",\\\"retired_rdinstret\\\":"<<rdinstrets<<"}";}
 d->final();return 0;''',1)
    cpp=BUILD/'simulator_monitored.cpp'
    cpp.write_text(harness)
    args=['verilator','--cc','--exe','--build','--timing','--assert','-Wno-fatal','-Wno-BLKANDNBLK',
          '--top-module','npu_cheshire_soc','-f',flist,
          ROOT/'platform/cheshire_v0/cheshire_npu_cfg_pkg.sv',*sorted((ROOT/'p4/rtl').glob('*.sv')),
          ROOT/'p4/assertions/npu_assertions.sv',ROOT/'p4/platform_integration/RAMB36E2_verilator.v',
          *[p for p in sorted(SOC.glob('*.sv')) if p.name!='npu_cheshire_soc.sv'],instrumented,cpp,
          '--Mdir',BUILD/'obj','-o',BUILD/'npu_cheshire','-CFLAGS','-std=c++17',
          '-MAKEFLAGS','OPT_FAST=-O3 OPT_SLOW=-O1','-j','4']
    record=dict(status='BUILDING',started_utc=datetime.now(timezone.utc).isoformat(),
                project_sources_sha256=project,native_sources_sha256=native,source_snapshots=upstream,
                command=list(map(str,args)),scope='Unmodified production NPU/CVA6 arithmetic; passive wrapper PE and retirement monitors only',
                tool_versions={tool:subprocess.check_output([tool,'--version'],text=True).splitlines()[0] for tool in ('verilator','g++')})
    try:
        with (BUILD/'build.log').open('w') as stream:
            stream.write(repr(record['command'])+'\n');stream.flush()
            result=subprocess.run(list(map(str,args)),cwd=Path.home()/'npu-tests/cheshire-boot',stdout=stream,stderr=subprocess.STDOUT,timeout=1800)
        if result.returncode:
            raise ValueError((BUILD/'build.log').read_text()[-4000:])
        if project_inputs()!=project or native_inputs(flist.read_text())!=native:
            raise ValueError('Compilation input changed during clean build')
        record.update(status='PASS_CLEAN_RTL_BUILD',binary_sha256=sha(BUILD/'npu_cheshire'),
                      build_log_sha256=sha(BUILD/'build.log'),
                      generated_sources_sha256={p.name:sha(p) for p in (instrumented,cpp)})
    except Exception:
        record['status']='FAIL'
        raise
    finally:
        record['finished_utc']=datetime.now(timezone.utc).isoformat()
        (BUILD/'manifest.json').write_text(json.dumps(record,indent=2)+'\n')
    print('PASS clean build:',len(project),'project sources,',len(native),'upstream inputs, binary',record['binary_sha256'],flush=True)


if __name__=='__main__':
    build()
