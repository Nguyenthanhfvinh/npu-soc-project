"""Publish one current report; bind actual execution evidence without report backups."""
from pathlib import Path
import hashlib
import json
import os
import re
import subprocess
import sys


REFERENCE_RECORDS = {
    'P205': 'p2/05_soc_integration_verification/reports/regression.json',
    'P301': 'p3/01_golden_model_vectors/reports/verification.json',
    'P302': 'p3/02_quantized_mlp_cnn/reports/verification.json',
    'P303': 'p3/03_systemc_tlm_vp/reports/verification.json',
}
REFERENCE_REPORT_PREFIXES = tuple(str(Path(path).parent.as_posix()) + '/'
                                  for path in REFERENCE_RECORDS.values())


def summary_json(output):
    """Read the final JSON object after the verifier's human-readable lines."""
    for match in reversed(list(re.finditer(r'(?m)^\{', output))):
        try:
            result = json.loads(output[match.start():])
        except json.JSONDecodeError:
            continue
        if isinstance(result, dict) and 'baseline_status' in result:
            return result
    raise ValueError('ASIC verifier did not emit a complete summary JSON')


def asic_reference(root, log_path=None):
    path = root/'asic/reports/STATUS.json'
    if not path.exists():
        return None
    digest = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    driver = root/'asic/summarize.py'
    before, driver_hash = digest(path), digest(driver)
    command = [sys.executable, '-B', *(['-O'] if sys.flags.optimize else []), str(driver)]
    execution = subprocess.run(command, cwd=root, capture_output=True, text=True, timeout=600)
    if execution.returncode:
        raise ValueError('ASIC baseline verification failed: ' + execution.stdout + execution.stderr)
    live = summary_json(execution.stdout)
    stored = json.loads(path.read_text(encoding='utf-8'))
    stable = lambda value: {k: v for k, v in value.items() if k != 'checked_utc'}
    if stable(live) != stable(stored):
        raise ValueError('ASIC summary differs from its currently verified stage records; publish ASIC first')
    if (live['baseline_status'] != 'PASS_EDUCATIONAL_BASELINE' or
            live['physical_signoff'] is not False or live['tapeout_ready'] is not False):
        raise ValueError('Unsupported or incomplete ASIC baseline scope')
    reference = dict(path=path.relative_to(root).as_posix(), sha256=before,
                     summary_driver_sha256=driver_hash, scope=live['scope'],
                     baseline_status=live['baseline_status'], physical_signoff=False,
                     tapeout_ready=False)
    for field, target in (('mapping_equivalence', 'equivalence'),
                          ('library_pvt_timing', 'library_pvt_timing')):
        supplemental = live.get(field)
        if supplemental is None:
            continue
        if supplemental.get('status') in ('STALE', 'CHANGED_DURING_CHECK'):
            raise ValueError('ASIC supplemental evidence is stale: ' + field)
        if supplemental.get('physical_signoff', False) is not False:
            raise ValueError('Unsupported ASIC supplemental physical scope: ' + field)
        reference[target] = supplemental
    proof_path = root/'asic/reports/equivalence.json'
    proof_output = ''
    if proof_path.exists() and 'equivalence' not in reference:
        proof_hash = digest(proof_path)
        proof = json.loads(proof_path.read_text(encoding='utf-8'))
        proven = proof.get('status') == 'PASS'
        if proven:
            proof_command = [sys.executable, '-B', *(['-O'] if sys.flags.optimize else []),
                             str(root/'asic/prove_equivalence.py'), '--check']
            result = subprocess.run(proof_command, cwd=root, capture_output=True, text=True, timeout=300)
            proof_output = result.stdout + result.stderr
            if result.returncode or proof.get('initial_state_equivalence_proven') is not False:
                raise ValueError('ASIC aligned-state proof is stale or has an unsupported scope: ' + proof_output)
        if digest(proof_path) != proof_hash:
            raise ValueError('ASIC proof record changed during verification')
        reference['equivalence'] = dict(path=proof_path.relative_to(root).as_posix(),
            sha256=proof_hash, status='PASS_ALIGNED_STATE' if proven else 'UNPROVEN',
            scope=proof.get('scope'), assumptions=proof.get('assumptions', []),
            initial_state_equivalence_proven=False)
    if digest(path) != before or digest(driver) != driver_hash:
        raise ValueError('ASIC summary/collector changed during verification')
    if log_path is not None:
        log_path.write_text(repr(command)+'\n'+execution.stdout+execution.stderr+'\n'+proof_output)
        reference.update(verification_log=log_path.relative_to(root).as_posix(),
                         verification_log_sha256=digest(log_path))
    return reference


def queue_cpu_reference(root, log_path=None):
    path = root/'fpga/vcu118/reports/queue_cut_soc/verification.json'
    if not path.exists():
        return None
    digest = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    before = digest(path)
    row = json.loads(path.read_text(encoding='utf-8'))
    stage = row.get('implementation_stage', '')
    if (row.get('status') != 'PASS_QUEUE_CUT_SOC_RTL' or row.get('skip_count') != 0 or
            row.get('physical_signoff') is not False or not re.fullmatch(r'closure_[a-z0-9_]+', stage)):
        raise ValueError('Incomplete or unsupported candidate CPU evidence')
    command = [sys.executable, '-B', *(['-O'] if sys.flags.optimize else []),
               str(root/'fpga/vcu118/verify_queue_soc.py'), '--check']
    result = subprocess.run(command, cwd=root, capture_output=True, text=True, timeout=300)
    if result.returncode:
        raise ValueError('Candidate CPU evidence stale: ' + result.stdout + result.stderr)
    checkpoint = root/f'fpga/vcu118/build/npu_vcu118_{stage}.dcp'
    execution = root/f'fpga/vcu118/reports/{stage}_execution.json'
    if (row['implementation_checkpoint_sha256'] != digest(checkpoint) or
            row['inputs'].get(execution.relative_to(root).as_posix()) != digest(execution) or
            digest(path) != before):
        raise ValueError('Candidate CPU result does not match its own FPGA checkpoint/execution')
    reference = dict(path=path.relative_to(root).as_posix(), sha256=before,
                     implementation_stage=stage, status=row['status'],
                     implementation_checkpoint_sha256=row['implementation_checkpoint_sha256'],
                     physical_signoff=False)
    if log_path is not None:
        log_path.write_text(repr(command)+'\n'+result.stdout+result.stderr)
        reference.update(verification_log=log_path.relative_to(root).as_posix(),
                         verification_log_sha256=digest(log_path))
    return reference


def reference_refresh_changes(previous, current):
    """Allow regenerated reference reports, while retaining all CPU/RTL evidence.

    The caller must run the complete freshness chain before publishing. This
    classification does not validate records or waive a failed verifier.
    """
    changed = sorted(k for k in previous.keys() | current.keys()
                     if previous.get(k) != current.get(k))
    unexpected = [k for k in changed
                  if not k.startswith(('fpga/', *REFERENCE_REPORT_PREFIXES))]
    if unexpected:
        raise ValueError('Protected execution artifacts changed: ' + str(unexpected))
    return [k for k in changed if not k.startswith('fpga/')]


def run():
    from csr_width import publish as p
    from csr_width.reporting import documentation
    root,out,cpu=p.ROOT,p.OUT,p.CPU
    p.need(os.name!='nt','Run publisher in native WSL')
    started=p.now()
    a=p.load(root/'PROJECT_STATUS_AUDIT.json')
    report_hash=p.sha(root/'PROJECT_STATUS_REPORT.md')
    audit_hash=p.sha(root/'PROJECT_STATUS_AUDIT.json')
    p.need(report_hash==a['project_report_sha256'],'Independent status edits must be merged before publication')
    observed=p.soc.active_sources()
    previous=a['active_source_fingerprints']
    changed=sorted(k for k in observed.keys()|previous.keys() if observed.get(k)!=previous.get(k))
    allowed={'tools/publish_soc_status.py','tools/publish_vcu118_status.py'}
    p.need(all(k in allowed or k.startswith(('tools/csr_width/','fpga/')) for k in changed),
           'Unrelated active source changed: '+str([k for k in changed if k not in allowed and not k.startswith(('tools/csr_width/','fpga/'))]))
    # Actual DUT, firmware, CPU logs and their execution timestamps remain unchanged.
    current_exec=p.soc.execution_artifacts();old_exec=a['execution_artifact_fingerprints']
    reference_changes = reference_refresh_changes(old_exec, current_exec)
    invariants=p.structure();p.save(out/'structural_invariants.json',invariants)
    p.equivalence();parity=p.latency_parity()
    impl=p.vcu.derive(out/'vivado')
    p.need(impl['status']=='PASS_OOC_TIMING','Wrapper timing not PASS')
    expected=p.load(root/'tools/csr_width/reference/expected.json')
    p.need(p.sha(out/'vivado/constraints.xdc')==expected['constraints_sha256'],'Clock/boundary constraints changed')
    checks=p.freshness()
    # New board-build evidence is a distinct gate, not a rerun of CPU simulation.
    import subprocess,sys
    fpga_checks=[]
    for opt in (0,1):
        command=[sys.executable,*(['-O'] if opt else []),str(root/'fpga/vcu118/verify_build.py'),'--check']
        start=p.now();result=subprocess.run(command,cwd=root,capture_output=True,text=True,timeout=300)
        log=out/'freshness'/f'fpga_vcu118_{opt}.txt';log.write_text(repr(command)+'\n'+result.stdout+result.stderr)
        p.need(result.returncode==0,'FPGA evidence not ready: '+result.stdout+result.stderr)
        fpga_checks.append(dict(command=command,optimization=opt,started_utc=start,finished_utc=p.now(),
                                returncode=0,log=log.relative_to(root).as_posix(),log_sha256=p.sha(log)))
    fpga_path='fpga/vcu118/reports/verification.json';fpga=p.load(root/fpga_path)
    asic = asic_reference(root, out/'freshness/asic_baseline.txt')
    queue_cpu = queue_cpu_reference(root, out/'freshness/queue_cpu.txt')
    records={}
    for key,path in {'RTL':'p4/reports/verification.json',
                     'HAL_RTL':'p4/platform_integration/reports/verification.json',
                     'CPU_RTL':'reports/soc_boot_20261018/verification.json'}.items():
        d=p.load(root/path)
        p.need(d['status'] in ('PASS','PASS_CPU_RTL_GATES'),'Regression not PASS: '+key)
        records[key]=dict(path=path,sha256=p.sha(root/path),started_utc=d['started_utc'],finished_utc=d['finished_utc'])
        p.need(records[key]==a['records'][key],'Actual regression record changed: '+key)
    # These records were actually rerun, then recursively verified by freshness().
    # Preserve their real run timestamps rather than rebinding old PASS records.
    for key, path in REFERENCE_RECORDS.items():
        d = p.load(root/path)
        p.need(d['status'] == 'PASS', 'Refreshed reference record not PASS: ' + key)
        p.need(d['started_utc'] <= d['finished_utc'], 'Invalid reference run timestamps: ' + key)
        records[key] = dict(path=path, sha256=p.sha(root/path),
                            started_utc=d['started_utc'], finished_utc=d['finished_utc'])
    docs=documentation(root)
    (out/'REVIEW_REPORT.md').write_text('''# CSR validation narrowing — current results

ABI, MMIO decode, START/snapshot and latency are kept. Normal/-O lockstep,
exhaustive arithmetic, component SAT, CPU cycle checks and routed timing
all PASS. These checks do not replace full-SoC or board sign-off.

See [timing](TIMING_REPORT.md), [gate](verification.json),
[proof](composed_verification.json) and [lockstep](lockstep_verification.json).
The fixed inputs for the equivalence tests are in
[tools/csr_width/reference](../../tools/csr_width/reference/README.md).
Only the current report is maintained; no copy of the report is made before each edit.
''',encoding='utf-8')
    gate=dict(status='PASS_CSR_WIDTH_ABI_LATENCY_TIMING',started_utc=started,finished_utc=p.now(),
        structure=invariants,implementation=impl,before_implementation=expected['timing_before'],
        composed_equivalence=dict(path='reports/csr_width_20261021/composed_verification.json',sha256=p.sha(out/'composed_verification.json')),
        validation_followup=dict(path='reports/csr_width_20261021/followup/verification.json',sha256=p.sha(out/'followup/verification.json')),
        latency_parity=parity,regression_records=records,skip_count=0,hash_mismatch_count=0,physical_signoff=False,
        documentation=docs,changed_active_sources=changed,
        verified_reference_refresh=reference_changes,
        artifacts={x.relative_to(root).as_posix():p.sha(x) for x in sorted(out.rglob('*'))
                   if x.is_file() and x!=out/'verification.json' and not any(t in x.relative_to(out).parts for t in ('__pycache__','.Xil'))},
        source_inputs={x.relative_to(root).as_posix():p.sha(x) for x in sorted(Path(__file__).parent.rglob('*'))
                       if x.is_file() and '__pycache__' not in x.parts})
    p.save(out/'verification.json',gate)
    for key in ('historical_snapshot','windows_blocked_snapshot','previous_delivery_audit','milestone_snapshot',
                'historical_diagnostics','previous_cpu_audit_timestamps','csr_width_snapshot','historical_wrapper_record',
                'retired_report_directories'):
        a.pop(key,None)
    reference=dict(path='reports/csr_width_20261021/verification.json',sha256=p.sha(out/'verification.json'),
                   started_utc=gate['started_utc'],finished_utc=gate['finished_utc'])
    a['records'].update(records);a['records']['VCU118_WRAPPER']=reference
    if asic is not None:
        a['asic_baseline'] = asic
    if queue_cpu is not None:
        a['queue_cut_cpu'] = queue_cpu
    stage=max(fpga['stages'].values(),key=lambda item:item['finished_utc'])
    fpga_reference=dict(path=fpga_path,sha256=p.sha(root/fpga_path),status=fpga['status'],
                        started_utc=stage['started_utc'],finished_utc=stage['finished_utc'])
    a['records']['VCU118_SOC_BUILD']=fpga_reference
    a['fpga_vcu118']=fpga_reference;a['fpga_build_checks']=fpga_checks
    manifest=root/'fpga/vcu118/SHA256SUMS.txt'
    a['additional_manifests']['fpga/vcu118']=dict(sha256=p.sha(manifest),entries=len(manifest.read_text().splitlines()))
    delivery_status=('PASS_SOC_CPU_RTL_AND_VCU118_BITSTREAM_BUILD' if fpga['status']=='PASS_BITSTREAM_BUILD' else
                     'SOC_CPU_RTL_PASS_VCU118_BUILD_INCOMPLETE')
    a.update(status=delivery_status,started_utc=started,finished_utc=p.now(),
        csr_width_optimization=reference,timing_recheck=reference,wrapper_implementation=impl,timing_status=impl['status'],
        documentation_fingerprints=docs,freshness_checks=checks,skip_count=0,hash_mismatch_count=0,physical_signoff=False,
        publisher_sha256=p.sha(root/'tools/publish_soc_status.py'),
        wrapper_publisher_sha256=p.sha(root/'tools/publish_vcu118_status.py'),csr_width_publisher_sha256=p.sha(out.parent.parent/'tools/csr_width/publish.py'),
        report_policy='One current report; actual execution logs and fixed equivalence inputs retained, no report backups')
    a['soc_evidence']={x.relative_to(root).as_posix():p.sha(x) for folder in (cpu,out) for x in sorted(folder.rglob('*'))
                       if x.is_file() and not any(t in x.relative_to(folder).parts for t in ('__pycache__','.Xil'))}
    a['soc_evidence'].update(docs)
    p.need(p.sha(root/'PROJECT_STATUS_REPORT.md')==report_hash and p.sha(root/'PROJECT_STATUS_AUDIT.json')==audit_hash,
           'Delivery changed during verification')
    p.render(a,gate)
    a.update(project_report_sha256=p.sha(root/'PROJECT_STATUS_REPORT.md'),report_published_utc=p.now(),
             active_source_fingerprints=p.soc.active_sources(),execution_artifact_fingerprints=p.soc.execution_artifacts())
    p.save(root/'PROJECT_STATUS_AUDIT.json',a)
    check()


def check():
    from csr_width import publish as p
    from csr_width.reporting import documentation,links
    p.soc.check()
    root,out=p.ROOT,p.OUT
    a=p.load(root/'PROJECT_STATUS_AUDIT.json')
    p.need(p.sha(root/'tools/csr_width/publish.py')==a['csr_width_publisher_sha256'],'CSR publisher changed')
    p.need(p.sha(root/'tools/publish_vcu118_status.py')==a['wrapper_publisher_sha256'],'Timing publisher changed')
    reference=a['csr_width_optimization']
    p.need(p.sha(root/reference['path'])==reference['sha256'],'CSR gate record changed')
    gate=p.load(root/reference['path'])
    p.need(gate['status']=='PASS_CSR_WIDTH_ABI_LATENCY_TIMING','CSR gate not PASS')
    p.need(documentation(root)==gate['documentation']==a['documentation_fingerprints'],'Documentation changed')
    report=(root/'PROJECT_STATUS_REPORT.md').read_text(encoding='utf-8')
    links(root/'PROJECT_STATUS_REPORT.md',report)
    p.need(re.findall(r'^## (\d+)\.',report,re.M)==[str(i) for i in range(1,11)],'Sections changed')
    p.need(p.structure()==gate['structure'],'CSR structure changed')
    p.need(p.latency_parity()==gate['latency_parity'],'CPU cycle parity changed')
    p.need(p.vcu.derive(out/'vivado')==gate['implementation'],'Routed timing evidence changed')
    p.equivalence()
    fpga=a['fpga_vcu118']
    p.need(p.sha(root/fpga['path'])==fpga['sha256'],'Full-board gate changed')
    import subprocess,sys
    result=subprocess.run([sys.executable,str(root/'fpga/vcu118/verify_build.py'),'--check'],cwd=root,capture_output=True,text=True,timeout=300)
    p.need(result.returncode==0,'Full-board evidence stale: '+result.stdout+result.stderr)
    p.need(len(a['fpga_build_checks'])==2,'Both FPGA audit modes required')
    for row in a['fpga_build_checks']:
        p.need(row['returncode']==0 and p.sha(root/row['log'])==row['log_sha256'],'FPGA audit log changed')
    for path,expected in {**gate['source_inputs'],**gate['artifacts']}.items():
        p.need(p.sha(root/path)==expected,'CSR evidence changed: '+path)
    p.need(gate['skip_count']==gate['hash_mismatch_count']==0 and not gate['physical_signoff'],'Invalid scope')
    if a.get('asic_baseline'):
        expected = dict(a['asic_baseline'])
        log = expected.pop('verification_log')
        log_sha = expected.pop('verification_log_sha256')
        p.need(p.sha(root/log) == log_sha, 'ASIC verification log changed')
        p.need(asic_reference(root) == expected, 'ASIC baseline/proof reference changed')
    if a.get('queue_cut_cpu'):
        expected = dict(a['queue_cut_cpu'])
        log = expected.pop('verification_log')
        log_sha = expected.pop('verification_log_sha256')
        p.need(p.sha(root/log) == log_sha, 'Candidate CPU verification log changed')
        p.need(queue_cpu_reference(root) == expected, 'Candidate CPU reference changed')
    print('CURRENT REPORT CHECK PASS: 20 legacy + 2 FPGA freshness checks, zero mismatches/skips; '
          'actual CPU/RTL evidence retained; FPGA build='+fpga['status']+'; board sign-off OPEN')
