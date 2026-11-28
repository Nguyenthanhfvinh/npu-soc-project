"""Measure three educational Nangate45 library PVTs with one routed SPEF.

This is not multi-RC, multi-mode or foundry timing sign-off. Each corner uses
its real upstream characterization; no artificial timing scale factors.
"""
import argparse
import json
from pathlib import Path
import re
import shutil
import common
from common import ROOT, HERE, BUILD, REPORTS, LIB, now, require, save, sha, check, command, artifact
from summarize import fast_source_inputs
from physical import tool_env
from corner_models import validate_corners
from tools.bootstrap_corner_libraries import DEST, BLOBS, git_blob_sha


def routed_cell_types(path):
    result=set(); active=False
    with path.open() as stream:
        for line in stream:
            if line.startswith('COMPONENTS '): active=True; continue
            if line.startswith('END COMPONENTS'): break
            if active and (match:=re.match(r'\s*-\s+\S+\s+(\S+)',line)):
                result.add(match[1])
    require(result,'No routed component inventory')
    return result


def models():
    provenance=json.loads((DEST/'provenance.json').read_text())
    texts={}
    for name,expected in BLOBS.items():
        path=DEST/name; data=path.read_bytes()
        require(git_blob_sha(data)==expected and sha(path)==provenance['libraries'][name]['sha256'],
                'Corner library bytes/provenance changed: '+name)
        texts[name.removeprefix('Nangate45_').removesuffix('.lib')]=data.decode()
    used=routed_cell_types(BUILD/'routed.def')
    result=validate_corners(LIB.read_text(),texts,used)
    return dict(status='PASS_MODEL_DECLARATION_COMPATIBILITY_NOT_TIMING',
                checked_utc=now(),routed_cell_types=sorted(used),corners=result)


def main(check_only=False,models_only=False):
    if models_only:
        value=models(); print(json.dumps(value,indent=2)); return 0
    original_inputs=common.inputs
    try:
        common.inputs=fast_source_inputs
        physical=check('physical')
        require(physical.get('router_violation_count')==0,'No clean routed physical record')
        import postroute_timing
        extracted=postroute_timing.main(check_only=True)
    finally:
        common.inputs=original_inputs
    require(extracted['timing_met'] is True,'Canonical TT extracted timing is open')
    binary=HERE/'toolchain/openroad/usr/bin/openroad'
    paths=[Path(__file__), HERE/'corner_models.py', HERE/'tools/bootstrap_corner_libraries.py',
           HERE/'common.py', HERE/'summarize.py', HERE/'physical.py', HERE/'postroute_timing.py',
           REPORTS/'physical.json',REPORTS/'postroute_timing.json',BUILD/'routed.odb',BUILD/'routed.def',
           BUILD/'npu_asic_physical.sdc',BUILD/'npu_asic_extracted.spef',LIB,binary,
           DEST/'provenance.json',*(DEST/name for name in BLOBS)]
    inputs={p.relative_to(ROOT).as_posix():sha(p) for p in paths}
    path=REPORTS/'pvt.json'
    if check_only:
        row=json.loads(path.read_text())
        require(row['status'] in ('PASS_THREE_PVT_SAME_RC','TIMING_OPEN_THREE_PVT_SAME_RC') and
                row['inputs']==inputs and row['physical_signoff'] is False,'PVT record missing/stale')
        require(len(row['commands'])==len(row['corners'])==3,'Incomplete PVT execution')
        for item in row['commands']:
            require(item['returncode']==0 and sha(ROOT/item['log'])==item['sha256'],'PVT command/log changed')
        for name,digest in row['artifacts'].items(): require(sha(ROOT/name)==digest,'PVT artifact changed: '+name)
        print('Three-library PVT evidence integrity PASS; timing status='+row['status']+'; same RC, sign-off OPEN')
        return 0
    if path.exists():
        old=json.loads(path.read_text()); archive=REPORTS/'pvt_attempts'/sha(path)
        archive.mkdir(parents=True,exist_ok=False); shutil.copy2(path,archive/'record.json')
        for name,digest in old.get('artifacts',{}).items():
            require(sha(ROOT/name)==digest,'Prior PVT artifact changed')
            target=archive/name; target.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(ROOT/name,target)
    folder=BUILD/'pvt'; folder.mkdir(exist_ok=True)
    row=dict(status='RUNNING',started_utc=now(),inputs=inputs,commands=[],artifacts={},corners={},
             physical_signoff=False,initial_reset_qualified=False,multi_rc=False,multi_mode=False,
             scope='Educational Nangate45 fast/typical/slow characterization with the same routed TT OpenRCX SPEF; '
                   '10 ns functional steady-state, not foundry multi-RC/multi-mode timing sign-off')
    save(path,row)
    try:
        row['model_compatibility']=models()
        for corner,library in (('typ',LIB),('slow',DEST/'Nangate45_slow.lib'),('fast',DEST/'Nangate45_fast.lib')):
            script=folder/f'{corner}.tcl'; metrics=REPORTS/f'pvt_{corner}_metrics.json'
            script.write_text('\n'.join([
                'set_thread_count 2',f'read_liberty {library}',f'read_db {BUILD/"routed.odb"}',
                f'read_sdc {BUILD/"npu_asic_physical.sdc"}','set_propagated_clock [all_clocks]',
                f'read_spef {BUILD/"npu_asic_extracted.spef"}',
                'report_checks -path_delay max -group_count 10 -format full_clock_expanded',
                'report_checks -path_delay min -group_count 10 -format full_clock_expanded',
                'check_setup -verbose',f'set fp [open {metrics} w]',
                'puts $fp [format {\u007b"setup_wns_ns": %.9f, "hold_wns_ns": %.9f, "setup_tns_ns": %.9f\u007d} [sta::worst_slack -max] [sta::worst_slack -min] [sta::total_negative_slack -max]]',
                'close $fp','exit','']))
            command(row,[binary,'-exit',script],'pvt_'+corner,env=tool_env(),timeout=600)
            measured=json.loads(metrics.read_text())
            row['corners'][corner]=dict(**row['model_compatibility']['corners'][corner],metrics=measured,
                timing_met=measured['setup_wns_ns']>=0 and measured['hold_wns_ns']>=0)
            artifact(row,script); artifact(row,metrics)
        require(inputs=={p.relative_to(ROOT).as_posix():sha(p) for p in paths},'PVT input changed')
        row['status']=('PASS_THREE_PVT_SAME_RC' if all(c['timing_met'] for c in row['corners'].values())
                       else 'TIMING_OPEN_THREE_PVT_SAME_RC')
    except Exception as exc:
        row.update(status='FAIL',error=str(exc)); raise
    finally:
        row['finished_utc']=now(); save(path,row)
    print(json.dumps(dict(status=row['status'],corners=row['corners']),indent=2))
    return 0 if row['status']=='PASS_THREE_PVT_SAME_RC' else 1


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group(); group.add_argument('--check',action='store_true')
    group.add_argument('--models-only',action='store_true'); args=parser.parse_args()
    raise SystemExit(main(args.check,args.models_only))
