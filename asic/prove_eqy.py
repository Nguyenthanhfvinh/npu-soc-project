"""RTL/synthesis equivalence using pinned EQY/SBY/ABC-PDR and X propagation.

All required partition statuses must be PASS. A timeout, missing partition,
backend failure or altered evidence is never accepted as proof.
"""
import argparse
import json
import os
from pathlib import Path
import re
import resource
import shutil
import signal
import subprocess
import sys
import common
from common import ROOT, HERE, BUILD, REPORTS, LIB, now, require, save, sha, check
from summarize import fast_source_inputs
from eqy_boundaries import select_boundaries,match_rules,frontend_tail

PREFIX=HERE/'toolchain/eqy/install'


def strategy(amend=False,timeout=120):
    # Individual RAM words retain separate obligations; never group an entire
    # memory bank into one PDR task. Automatic partitions preserve complete
    # coverage without copying all
    # upstream logic into every consumer. Explicit full amendment is useful
    # for reencoded-state correlations, but can exceed local memory on a SoC.
    return ('[collect *]\njoin *\n'+
            ('[partition *]\namend *\n' if amend else '')+
            # Preserve the miter properties and constraints while simplifying
            # arithmetic logic before PDR. Native positive/negative controls
            # exercise this exact SBY recipe, including real failing traces.
            f'[strategy pdr]\nuse sby\nengine abc dc2; dch; pdr\noption vcd_sim on\ntimeout {timeout}\n')


def tool_inputs():
    paths=[PREFIX/'bin/eqy',PREFIX/'bin/sby',Path(shutil.which('yosys') or '/missing-yosys'),
           Path(shutil.which('yosys-abc') or '/missing-abc'),
           HERE/'toolchain/eqy/bootstrap_inputs.json',HERE/'toolchain/eqy/dependency_inputs.json',
           HERE/'toolchain/eqy/sby_bootstrap_inputs.json',HERE/'toolchain/eqy/yosys-config-local']
    paths.extend(p for p in (PREFIX/'share/yosys').rglob('*')
                 if p.is_file() and p.suffix in ('.py','.so') and '__pycache__' not in p.parts)
    require(all(p.is_file() for p in paths),'Pinned EQY/SBY/native backend is missing')
    return paths


def main(args):
    original=common.inputs
    try:
        common.inputs=fast_source_inputs
        check('synthesis')
    finally:
        common.inputs=original
    rtl=[*sorted((ROOT/'p4/rtl').glob('*.sv')),HERE/'rtl/npu_asic_top.sv']
    paths=[Path(__file__),HERE/'eqy_boundaries.py',HERE/'common.py',HERE/'summarize.py',LIB,BUILD/'npu_asic_mapped.v',
           REPORTS/'synthesis.json',*rtl,*tool_inputs()]
    key=lambda p:p.relative_to(ROOT).as_posix() if p.is_relative_to(ROOT) else str(p)
    inputs={key(p):sha(p) for p in paths}
    path=REPORTS/'eqy_equivalence.json'
    if args.check:
        row=json.loads(path.read_text())
        inputs[row['configuration']]=sha(ROOT/row['configuration'])
        require(row['status']=='PASS_EQY_PDR' and row['returncode']==0 and row['inputs']==inputs,
                'EQY proof missing, unproven or stale')
        require(row['partition_count']==row['passed_partition_count']>0,'Incomplete EQY coverage')
        require(len(row['frontend_commands'])==2 and all(c['returncode']==0 for c in row['frontend_commands']),
                'Incomplete native frontend execution')
        for name,digest in row['artifacts'].items():require(sha(ROOT/name)==digest,'EQY artifact changed: '+name)
        require(row['physical_signoff'] is False and row['initial_state_equivalence_proven'] is False,
                'Unsupported EQY qualification scope')
        print('EQY/SBY/ABC-PDR mapping proof integrity PASS; HDL undef model, initial/physical qualification OPEN')
        return 0
    require(re.fullmatch(r'eqy_[a-z0-9_]+',args.name),'Invalid EQY attempt name')
    require(256<=args.memory_limit_mb<=8192 and args.timeout>0 and args.partition_timeout>0,
            'Invalid proof resource limit')
    work=BUILD/'equivalence_eqy'/args.name
    require(not work.exists(),'EQY attempt exists; use a fresh name')
    work.parent.mkdir(exist_ok=True)
    config=work.parent/(args.name+'.eqy');log=REPORTS/(args.name+'.log')
    require(not config.exists() and not log.exists(),'EQY attempt inputs/log already exist')
    if path.exists():
        archived=REPORTS/'eqy_attempts'/(sha(path)+'.json');archived.parent.mkdir(exist_ok=True)
        if not archived.exists():shutil.copy2(path,archived)
    frontend=work.parent/(args.name+'_frontend');frontend.mkdir(exist_ok=False)
    row=dict(status='RUNNING',started_utc=now(),inputs=inputs,artifacts={},returncode=None,
        command=[str(PREFIX/'bin/eqy'),'--yosys',shutil.which('yosys'),'--abc',shutil.which('yosys-abc'),
                 '-j','1','-k','-d',str(work),str(config)],memory_limit_mb=args.memory_limit_mb,
        physical_signoff=False,initial_state_equivalence_proven=False,full_partition_amendment=args.amend,
        timeout_seconds=args.timeout,partition_timeout_seconds=args.partition_timeout,
        scope='RTL versus pinned synthesized Nangate45 netlist; EQY partitions and SBY ABC-PDR with X propagation; '
              'functional HDL undef-aware refinement after async2sync, no physical ECO/DFT or silicon initial/reset qualification',
        assumptions=['Uninitialized gold bits retain HDL unspecified-value semantics; no RTL-state initialization or reset waveform is imposed',
                     'One digital clock; async2sync on both designs; analog CDC/reset behavior excluded'],
        workdir=key(work),log=key(log),configuration=key(config),frontend_commands=[])
    save(path,row)
    def limit():
        size=args.memory_limit_mb*1024*1024;resource.setrlimit(resource.RLIMIT_AS,(size,size))
    env=dict(os.environ,PATH=str(PREFIX/'bin')+os.pathsep+os.environ['PATH'])
    try:
        recipes={
            'gold':['read_verilog -sv -DSYNTHESIS '+' '.join(map(str,rtl)),
                    'hierarchy -check -top npu_asic_top','synth -top npu_asic_top -flatten -noabc'],
            'gate':[f'read_liberty -ignore_miss_func -ignore_miss_dir {LIB}',
                    f'read_verilog {BUILD/"npu_asic_mapped.v"}',
                    'hierarchy -check -top npu_asic_top','proc','flatten','opt']}
        for side,recipe in recipes.items():
            script=frontend/(side+'.ys');output=frontend/(side+'.log')
            script.write_text('\n'.join(recipe+frontend_tail(frontend/(side+'.json'),frontend/(side+'.il')))+'\n')
            item=dict(command=[shutil.which('yosys'),'-Q','-T','-s',str(script)],started_utc=now())
            with output.open('w') as stream:
                result=subprocess.run(item['command'],cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT,
                                      preexec_fn=limit,timeout=args.timeout)
            item.update(returncode=result.returncode,finished_utc=now(),log=key(output))
            row['frontend_commands'].append(item);save(path,row)
            require(result.returncode==0,'Native frontend failed: '+side)
        boundaries=select_boundaries(json.loads((frontend/'gold.json').read_text()),
                                     json.loads((frontend/'gate.json').read_text()),'npu_asic_top')
        require(boundaries['state_wires'],'DUT has no common named sequential boundaries')
        save(frontend/'boundaries.json',boundaries)
        row['matching']=dict(state_wire_count=len(boundaries['state_wires']),
                             top_port_count=len(boundaries['ports']),
                             output_amendment_count=len(boundaries['output_amendments']),
                             output_alias_binding_count=len(boundaries['output_bindings']),
                             overlapping_state_aliases_omitted=boundaries['omitted_overlapping_state_aliases'],
                             scope=boundaries['scope'])
        config.write_text('\n'.join(['[gold]',f'read_rtlil {frontend/"gold.il"}',
             '[gate]',f'read_rtlil {frontend/"gate.il"}',match_rules(boundaries,'npu_asic_top'),
             strategy(args.amend,args.partition_timeout)]))
        inputs[key(config)]=sha(config);save(path,row)
        with log.open('w') as stream:
            process=subprocess.Popen(row['command'],cwd=ROOT,env=env,stdout=stream,
                stderr=subprocess.STDOUT,preexec_fn=limit,start_new_session=True)
            try:row['returncode']=process.wait(timeout=args.timeout)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid,signal.SIGTERM)
                try:process.wait(timeout=10)
                except subprocess.TimeoutExpired:os.killpg(process.pid,signal.SIGKILL);process.wait()
                row['returncode']=124;raise ValueError('EQY proof timeout')
        require(row['returncode']==0 and (work/'PASS').is_file(),'EQY did not prove every required partition')
        partitions=(work/'partition.list').read_text().splitlines()
        targets=(work/'summary_targets.list').read_text().splitlines()
        require(len(partitions)==len(targets)>0,'EQY partition/status inventory differs or is empty')
        passed=0
        for target in targets:
            target_path=work/target
            require(target_path.resolve().is_relative_to(work.resolve()),'Unexpected proof target path')
            require(target.endswith('/pdr/status') and target_path.read_text().strip()=='PASS',
                    'Unproved EQY target: '+target)
            passed+=1
        require(inputs=={key(p):sha(p) for p in paths}|{key(config):sha(config)},'EQY source/tool input changed')
        row.update(status='PASS_EQY_PDR',partition_count=len(partitions),passed_partition_count=passed)
    except Exception as exc:
        row.update(status='UNPROVEN',error=str(exc));raise
    finally:
        files=[config,log,*frontend.rglob('*'),*(work.rglob('*') if work.exists() else [])]
        row['artifacts']={key(p):sha(p) for p in files
                          if p.is_file() and '__pycache__' not in p.parts}
        row['finished_utc']=now();save(path,row)
    print('EQY PDR PASS:',row['partition_count'],'required partitions; physical/initial qualification OPEN')
    return 0


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true');parser.add_argument('--name',default='eqy_20261030')
    parser.add_argument('--memory-limit-mb',type=int,default=6144);parser.add_argument('--timeout',type=int,default=3600)
    parser.add_argument('--partition-timeout',type=int,default=300,help='SBY timeout per required partition, in seconds')
    parser.add_argument('--amend',action='store_true',help='Copy upstream logic into all consumer partitions; requires more RAM')
    raise SystemExit(main(parser.parse_args()))
