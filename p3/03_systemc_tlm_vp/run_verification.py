"""Build and verify the actual SystemC/TLM VP; --check never executes native tests."""
import argparse
import ast
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import tempfile
import time
import unittest

HERE = Path(__file__).resolve().parent
ROOT, REPORTS = HERE.parents[1], HERE/'reports'
SNAPSHOT = ROOT/'reports/verification_snapshots/wsl_p302_20261018T091127Z'
TEST_COUNT = 24


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


def baseline():
    import importlib.util
    folder=ROOT/'p3/02_quantized_mlp_cnn'
    sys.path.insert(0,str(folder))
    spec=importlib.util.spec_from_file_location('p303_active_baseline',folder/'run_verification.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    module.check()
    record=json.loads((folder/'reports/verification.json').read_text())
    return {'status':'PASS_ACTIVE_NATIVE_WSL_BASELINE','rerun_prior_regression':False,
            'record':str((folder/'reports/verification.json').relative_to(ROOT)),
            'record_sha256':sha(folder/'reports/verification.json'),
            'manifest_sha256':sha(folder/'SHA256SUMS.txt'),
            'note':'Current mutable native WSL chain, checked recursively. Historical Windows blocked bytes remain in the cleanup snapshot.'}


def inputs():
    paths={p for p in HERE.rglob('*') if p.is_file() and not p.is_relative_to(REPORTS)
           and '__pycache__' not in p.parts and 'build' not in p.relative_to(HERE).parts
           and '.build' not in p.relative_to(HERE).parts and p!=HERE/'SHA256SUMS.txt'}
    paths.update({ROOT/'README.md',ROOT/'p3/README.md',ROOT/'p3/02_quantized_mlp_cnn/SHA256SUMS.txt'})
    old=json.loads((ROOT/'p3/02_quantized_mlp_cnn/reports/verification.json').read_text())['inputs']
    paths.update(ROOT/name for name in old)
    return {p.relative_to(ROOT).as_posix():sha(p) for p in sorted(paths)}


def documents():
    for doc in [ROOT/'README.md',ROOT/'p3/README.md',*HERE.rglob('*.md')]:
        for target in re.findall(r'\[[^\]]*\]\(([^)]+)\)',doc.read_text(encoding='utf-8')):
            if target.startswith('#') or '://' in target: continue
            path=(doc.parent/target.split('#')[0]).resolve()
            require(path.is_relative_to(ROOT) and path.exists(),f'Broken link: {doc.name} -> {target}')
    contract=(HERE/'P3_03_SYSTEMC_TLM_CONTRACT.md').read_text(encoding='utf-8')
    diagram=re.search(r'```mermaid\n(.*?)\n```',contract,re.S)
    require(diagram is not None and diagram.group(1).strip()==(HERE/'diagrams/P3_03_VP.mmd').read_text().strip(),
            'Editable diagram differs from contract')


def test_ids():
    ids=set()
    for path in (HERE/'tests').glob('test_*.py'):
        for cls in ast.parse(path.read_text(encoding='utf-8')).body:
            if isinstance(cls,ast.ClassDef):
                ids.update(path.stem+'.'+cls.name+'.'+node.name for node in cls.body
                           if isinstance(node,ast.FunctionDef) and node.name.startswith('test_'))
    require(len(ids)==TEST_COUNT,'Reviewed test count changed')
    return ids


def coverage(runs):
    actions=[a for r in runs for a in r['actions']]
    bursts=[b for r in runs for b in r['bursts']]
    points=[p for r in runs for p in r['checkpoints']]
    return {'stage_kinds':sorted({a['kind'] for a in actions}),
            'statuses':sorted({p['status'] for p in points}),
            'memory_responses':sorted({b['response'] for b in bursts}),
            'read_and_write':sorted({b['write'] for b in bursts}),
            'page_edge_one_beat':any(b['beats']==1 for b in bursts),
            'above_4g':any(int(b['addr'],16)>0xffffffff for b in bursts),
            'final_uint64_span':any(int(b['addr'],16)+b['beats']*8==1<<64 for b in bursts),
            'ce_holds':any(r['compute_stalls']>0 for r in runs),
            'unsafe_owner_retained':any(p['owned'] and p['status']==9 and p['error'] for p in points),
            'offered_reset_retained':any(p['offered'] and p['status']==9 for p in points),
            'masked_pending_irq':any(p['irq_status']==1 and not p['irq'] for p in points),
            'unmasked_irq':any(p['irq'] for p in points),
            'runtime_identities':sorted({r['systemc'] for r in runs}),
            'script_executions':len(runs)}


def check_unit(data, mode):
    require(data['status']=='PASS' and data['optimization']==mode and data['tests_run']==TEST_COUNT,'Incomplete/wrong-mode unit suite')
    require(set(data['test_ids'])==test_ids() and len(data['test_ids'])==TEST_COUNT,'Test IDs mismatch')
    require(all(data[k]==0 for k in ('errors','failures','skipped','expected_failures','unexpected_successes')),'Non-pass unit outcome')
    bins=coverage(data['runs'])
    require(bins==data['coverage'],'Coverage not derived from actual traces')
    require(bins['stage_kinds']==[0,1,2,3,4] and bins['statuses']==[1,2,4,9,16] and
            bins['memory_responses']==[-2,-1,1] and bins['read_and_write']==[False,True], 'Missing mandatory LT bins')
    for key in ('page_edge_one_beat','above_4g','final_uint64_span','ce_holds','unsafe_owner_retained',
                'offered_reset_retained','masked_pending_irq','unmasked_irq'):
        require(bins[key], 'Missing LT coverage: '+key)
    require(all(name.startswith('SystemC ') for name in bins['runtime_identities']), 'SystemC identity absent')


def check_network(data, mode):
    require(data['status']=='PASS' and data['optimization']==mode,'Network mode/outcome mismatch')
    wanted={('mlp_b1',False),('mlp_b13',False),('cnn_b1',False),('mlp_b1',True),('cnn_b1',True)}
    require(len(data['runs'])==5 and {(r['id'],r['stalled']) for r in data['runs']}==wanted,'Network coverage incomplete')
    sys.path.insert(0,str(ROOT/'p3/02_quantized_mlp_cnn'))
    from artifact_io import load_case
    from tensor_io import binary,digest
    for row in data['runs']:
        _,_,_,expected=load_case(ROOT/'p3/02_quantized_mlp_cnn/artifacts',row['id'])
        require(row['status']=='PASS' and row['cpu_input_from_actual_previous_layer'],'Actual feed-forward binding missing')
        require(row['intermediate_count']==len(expected) and row['tensor_sha256']==
                {key:digest(binary(value)) for key,value in expected.items()},'Tensor scoreboard mismatch')
        require(row['argmax']==expected['argmax']['data'] and len(row['gemm_ledger'])==2,'Incomplete final result')
        require(all(x['systemc'].startswith('SystemC ') and not x['physical_timing_verified'] for x in row['gemm_ledger']), 'Invalid SystemC evidence scope')
    require(sum(r['intermediate_count'] for r in data['runs'])==56,'Wrong intermediate count')
    require(data['compiler']['source_sha256']==sha(ROOT/'p3/02_quantized_mlp_cnn/cpu_ops.c'),'CPU C source mismatch')
    require(not data['physical_signoff'] and not data['trained_accuracy_claim'],'Invalid network claim')


def worker(output):
    import vp_client
    started=datetime.now(timezone.utc).isoformat()
    class Result(unittest.TextTestResult):
        def __init__(self,*args,**kwargs):
            super().__init__(*args,**kwargs);self.ids=[]
        def startTest(self,test):
            self.ids.append(test.id());self.first_run=len(vp_client.RUNS);super().startTest(test)
        def stopTest(self,test):
            for row in vp_client.RUNS[self.first_run:]:row['test_id']=test.id()
            super().stopTest(test)
    result=unittest.TextTestRunner(stream=sys.stdout,verbosity=2,resultclass=Result).run(
        unittest.TestLoader().discover(str(HERE/'tests')))
    data={'status':'PASS' if result.wasSuccessful() else 'FAIL','python':sys.version,
          'optimization':sys.flags.optimize,'started_utc':started,'finished_utc':datetime.now(timezone.utc).isoformat(),
          'skip_count':len(result.skipped),'test_ids':result.ids,'tests_run':result.testsRun,
          'errors':len(result.errors),'failures':len(result.failures),'skipped':len(result.skipped),
          'expected_failures':len(result.expectedFailures),'unexpected_successes':len(result.unexpectedSuccesses),
          'runs':vp_client.RUNS,'coverage':coverage(vp_client.RUNS)}
    write_json(output,data)
    return 0 if result.wasSuccessful() else 1


def execute(command,name,*,env=None,result=None):
    start=datetime.now(timezone.utc).isoformat();tick=time.monotonic()
    process=subprocess.run([str(x) for x in command],cwd=ROOT,env=env,capture_output=True,
                           encoding='utf-8',errors='replace',timeout=180)
    log=REPORTS/(name+'.txt')
    log.write_text('Command: '+repr([str(x) for x in command])+f'\nReturn code: {process.returncode}\nStarted UTC: {start}\n'+
                   process.stdout+'\nSTDERR:\n'+process.stderr,encoding='utf-8')
    row={'command':[str(x) for x in command],'returncode':process.returncode,'started_utc':start,
         'finished_utc':datetime.now(timezone.utc).isoformat(),'elapsed_ms':round((time.monotonic()-tick)*1000),
         'log':log.relative_to(ROOT).as_posix(),'log_sha256':sha(log)}
    if result and result.is_file(): row.update(result=result.relative_to(ROOT).as_posix(),result_sha256=sha(result))
    return row


def manifest():
    paths=sorted(p for p in HERE.rglob('*') if p.is_file() and '__pycache__' not in p.parts
                 and not any(part in ('build','.build') for part in p.relative_to(HERE).parts) and p!=HERE/'SHA256SUMS.txt')
    (HERE/'SHA256SUMS.txt').write_text(''.join(f'{sha(p)}  {p.relative_to(HERE).as_posix()}\n' for p in paths),encoding='utf-8')


def run():
    REPORTS.mkdir(exist_ok=True)
    record={'status':'RUNNING','started_utc':datetime.now(timezone.utc).isoformat(),'python':sys.version,
            'platform':platform.platform(),'commands':[],'builds':[], 'scope':'SystemC/TLM LT host functional R0; not AXI beat-level, CVA6, RTL, physical reset or trained accuracy',
            'physical_signoff':False}
    write_json(REPORTS/'verification.json',record)
    try:
        require(os.name!='nt','Build/run on WSL/Linux; Windows native gate remains separate')
        record['baseline']=baseline();documents();test_ids();record['inputs']=inputs()
        env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',UBSAN_OPTIONS='halt_on_error=1:print_stacktrace=1')
        env.pop('PYTHONOPTIMIZE',None)
        with tempfile.TemporaryDirectory(prefix='npu_p303_build_') as temp:
            for variant in ('release','debug_ubsan'):
                print('Building actual SystemC VP: '+variant,flush=True)
                build=Path(temp)/variant
                flags=['-DCMAKE_BUILD_TYPE='+('Release' if variant=='release' else 'Debug'),
                       '-DNPU_VP_UBSAN='+('OFF' if variant=='release' else 'ON'),'-DCMAKE_EXPORT_COMPILE_COMMANDS=ON']
                for command,name in [(['cmake','-S',HERE,'-B',build,*flags],variant+'_configure'),
                                      (['cmake','--build',build,'--parallel','2'],variant+'_build')]:
                    row=execute(command,name,env=env);record['commands'].append(row)
                    require(row['returncode']==0,name+' failed')
                executable=build/'npu_vp'
                compile_file=REPORTS/(variant+'_compile_commands.json')
                compile_file.write_bytes((build/'compile_commands.json').read_bytes())
                link_file=REPORTS/(variant+'_link.txt')
                link_file.write_bytes((build/'CMakeFiles/npu_vp.dir/link.txt').read_bytes())
                dependency=execute(['ldd',executable],variant+'_libraries',env=env)
                record['commands'].append(dependency);require(dependency['returncode']==0,'Unable to identify actual libraries')
                library=re.search(r'=>\s+(/\S*systemc\S*)', (ROOT/dependency['log']).read_text())
                require(library is not None,'Executable is not linked to the actual SystemC library')
                systemc=Path(library.group(1)).resolve()
                record['builds'].append({'variant':variant,'binary_sha256':sha(executable),
                    'systemc_library':str(systemc),'systemc_library_sha256':sha(systemc),
                    'compile_commands':compile_file.relative_to(ROOT).as_posix(),'compile_sha256':sha(compile_file),
                    'link':link_file.relative_to(ROOT).as_posix(),'link_sha256':sha(link_file)})
                unit_env=dict(env,NPU_VP_BINARY=str(executable))
                for optimized in [0,1]:
                    mode='optimized' if optimized else 'normal';print(variant+': unit '+mode,flush=True)
                    result=REPORTS/f'{variant}_unit_{mode}.json'
                    command=[sys.executable,*(['-O'] if optimized else []),HERE/'run_verification.py','--worker',result]
                    row=execute(command,f'{variant}_unit_{mode}',env=unit_env,result=result)
                    record['commands'].append(row);require(row['returncode']==0,'Unit regression failed')
                    check_unit(json.loads(result.read_text()),optimized)
                    if variant=='release':
                        print(variant+': whole networks '+mode,flush=True)
                        result=REPORTS/f'networks_{mode}.json'
                        command=[sys.executable,*(['-O'] if optimized else []),HERE/'network_driver.py','--out',result]
                        row=execute(command,f'networks_{mode}',env=unit_env,result=result)
                        record['commands'].append(row);require(row['returncode']==0,'Network regression failed')
                        check_network(json.loads(result.read_text()),optimized)
        record['status']='PASS'
    except Exception as exc:
        record['status']='FAIL';record['error']=str(exc)
        raise
    finally:
        record['finished_utc']=datetime.now(timezone.utc).isoformat()
        write_json(REPORTS/'verification.json',record);manifest()
    check()


def check():
    data=json.loads((REPORTS/'verification.json').read_text())
    require(data['status']=='PASS','VP evidence is not PASS')
    require(data['inputs']==inputs(),'VP evidence stale: source/spec/vector/navigation changed')
    require(data['baseline']==baseline(),'Frozen baseline/input binding changed')
    documents();test_ids()
    require(len(data['commands'])==12 and len(data['builds'])==2,'Incomplete executable run matrix')
    for row in data['commands']:
        require(row['returncode']==0 and sha(ROOT/row['log'])==row['log_sha256'],'Execution log mismatch')
        if 'result' in row:require(sha(ROOT/row['result'])==row['result_sha256'],'Result hash mismatch')
    for build in data['builds']:
        require(sha(ROOT/build['compile_commands'])==build['compile_sha256'] and sha(ROOT/build['link'])==build['link_sha256'],'Build evidence mismatch')
    for variant, mode in [('release','normal'),('release','optimized'),('debug_ubsan','normal'),('debug_ubsan','optimized')]:
        check_unit(json.loads((REPORTS/f'{variant}_unit_{mode}.json').read_text()),int(mode=='optimized'))
    for mode in ('normal','optimized'):
        check_network(json.loads((REPORTS/f'networks_{mode}.json').read_text()),int(mode=='optimized'))
    expected_files={p.relative_to(HERE).as_posix() for p in HERE.rglob('*') if p.is_file()
                    and '__pycache__' not in p.parts and not any(x in ('build','.build') for x in p.relative_to(HERE).parts)
                    and p!=HERE/'SHA256SUMS.txt'}
    entries={name:digest for digest,name in (line.split('  ',1) for line in (HERE/'SHA256SUMS.txt').read_text().splitlines())}
    require(set(entries)==expected_files and all(sha(HERE/name)==value for name,value in entries.items()),'Package manifest/file inventory mismatch')
    print('P3-03 PASS: actual SystemC/TLM LT; 24 directed tests normal/-O + Debug UBSan; 20 GEMM vectors/21 request checkpoints; 5 networks/10 GEMM/56 tensors per mode. AXI beat/RTL/CVA6/physical sign-off OPEN.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--run',action='store_true');group.add_argument('--check',action='store_true')
    group.add_argument('--worker',type=Path,help=argparse.SUPPRESS)
    args=parser.parse_args()
    if args.worker:sys.exit(worker(args.worker))
    elif args.run:run()
    else:check()
