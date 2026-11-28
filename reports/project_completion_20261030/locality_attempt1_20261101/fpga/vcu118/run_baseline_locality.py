"""Compact CVA6 and localize UI spill from original CUT=0 RTL, without RTL edits.

The CUT=1 routed reference supplies only observed MIG RAM clock regions.
It does not supply functional validation for this unchanged baseline branch.
"""
import argparse
import json
from pathlib import Path
import re
from scripts.common import ROOT,HERE,REPORTS,need,sha,save,win,run_vivado
from run_closure import candidate,check,fingerprint_inputs
from run_bitstream import needs_soc_validation
from closure_reports import inspect_closure
from verify_reset_macros import check as check_reset


def source(reference_stage):
    need(re.fullmatch(r'closure_[a-z0-9_]+',reference_stage),'Invalid locality reference')
    stage='timing_route'
    _,baseline,_,_=candidate(stage)
    need(baseline['inputs_unchanged'] is True and not baseline.get('queue_cut_applied') and
         not needs_soc_validation(stage,baseline),'Locality baseline cannot consume a pending RTL variant')
    checkpoint=HERE/'build/vivado/npu_vcu118.runs/impl_1/npu_cheshire_vcu118_top_opt.dcp'
    need(checkpoint.is_file() and baseline['inputs'].get(checkpoint.relative_to(ROOT).as_posix())==sha(checkpoint),
         'Original optimized baseline checkpoint changed')
    _,reference,summary,reference_checkpoint=candidate(reference_stage)
    need(reference['inputs_unchanged'] is True and summary['routing_complete'],
         'Locality reference must be a sealed completed route')
    for path,digest in reference.get('outputs',{}).items():
        need(sha(ROOT/path)==digest,'Locality reference output changed: '+path)
    return baseline,checkpoint,reference,reference_checkpoint,fingerprint_inputs(baseline)


def run(args):
    name=args.name
    need(re.fullmatch(r'closure_[a-z0-9_]+',name),'Invalid locality stage name')
    need(not list(REPORTS.glob(name+'*')) and not list((HERE/'build').glob(name+'*')) and
         not (HERE/'build'/f'npu_vcu118_{name}.dcp').exists(),'Locality stage already exists')
    check_reset()
    baseline,checkpoint,reference,reference_checkpoint,changes=source(args.reference_stage)
    generated=HERE/'build'/name/'generated';generated.mkdir(parents=True)
    reset=(HERE/'reset_eco.tcl').read_text()
    reset=reset[reset.index('proc eco_one '):reset.index('write_checkpoint -force "$root/build/npu_vcu118_${name}_logical.dcp"')]
    replacements={
        'if {[llength $macros] != 64}':'if {[llength $macros] > 64}',
        '    if {$loc eq "" || $bel eq ""} {error "Missing original primitive placement"}\n':'',
        '    set_property LOC [dict get $plan loc] $cell\n':'',
        '    set_property BEL [dict get $plan bel] $cell\n':'',
    }
    for old,new in replacements.items():
        need(reset.count(old)==1,'Reset specialization anchor changed');reset=reset.replace(old,new,1)
    (generated/'reset_normalize.tcl').write_text(reset)
    cdc=(HERE/'qualify_dma_cdc.tcl').read_text()
    need(cdc.count('$root/reports/refine_bus_constraints.txt')==1,'CDC audit anchor changed')
    (generated/'qualify_dma_cdc.tcl').write_text(cdc.replace(
        '$root/reports/refine_bus_constraints.txt','$root/reports/${name}_bus_constraints.txt',1))
    marker='write_checkpoint -force "$root/build/npu_vcu118_${name}.dcp"\n'
    template=(HERE/'closure.tcl').read_text();need(template.count(marker)==1,'Report template changed')
    (generated/'implementation_reports.tcl').write_text(marker+template.split(marker,1)[1])
    inputs=dict(baseline['inputs'])
    for change in changes:inputs[change['path']]=change['current_sha256']
    elf=HERE/'build/vivado/npu_vcu118.gen/sources_1/ip/ddr4/sw/calibration_0/Debug/calibration_ddr.elf'
    files=[Path(__file__).resolve(),HERE/'baseline_locality.tcl',HERE/'reset_eco.tcl',
           HERE/'qualify_dma_cdc.tcl',HERE/'closure.tcl',HERE/'queue_diagnostics_r1.tcl',
           HERE/'closure_reports.py',HERE/'run_closure.py',HERE/'run_bitstream.py',
           HERE/'checkpoint_provenance.py',HERE/'bus_skew_report.py',HERE/'implementation_reports.py',
           HERE/'scripts/common.py',REPORTS/'reset_macro_equivalence/verification.json',checkpoint,elf,
           REPORTS/'timing_route_execution.json',REPORTS/'timing_route_acceptance.json',
           reference_checkpoint,REPORTS/f'{args.reference_stage}_execution.json',
           REPORTS/f'{args.reference_stage}_acceptance.json',*generated.iterdir()]
    inputs.update({p.relative_to(ROOT).as_posix():sha(p) for p in files})
    snapshot=REPORTS/f'{name}_planned_inputs.json'
    save(snapshot,dict(status='PRE_EXECUTION_INPUT_SNAPSHOT',inputs=inputs,queue_cut_applied=False,
                       cva6_clock_regions='X1Y6:X3Y8',ui_regions='All observed MIG write-buffer RAM regions',
                       locality_reference_stage=args.reference_stage))
    inputs[snapshot.relative_to(ROOT).as_posix()]=sha(snapshot)
    print('Original CUT=0 baseline; CVA6 X1Y6:X3Y8; UI spill follows all observed MIG RAM regions',flush=True)
    try:
        run_vivado(HERE/'baseline_locality.tcl',name,[win(HERE),win(checkpoint),name,win(reference_checkpoint)])
    finally:
        path=REPORTS/f'{name}_execution.json'
        if path.exists():
            row=json.loads(path.read_text())
            row.update(inputs=inputs,input_stage='timing_route',inherited_tooling_changes=changes,
                source_kind='Original CUT=0 RTL with reset-equivalent physical locality constraints',
                queue_cut_applied=False,requires_full_soc_validation=False,cycle_equivalent_to_baseline=True,
                locality_reference_stage=args.reference_stage,locality_reference_scope='Physical MIG RAM positions only',
                cva6_clock_regions='X1Y6:X3Y8',calibration_elf=elf.relative_to(ROOT).as_posix(),
                calibration_scope='Pinned original-project ELF for future explicit merge; no firmware initialization/board claim',
                inputs_unchanged=all(sha(ROOT/p)==digest for p,digest in inputs.items()))
            normalization=REPORTS/f'{name}_normalized_acceptance.json'
            if normalization.exists():row['reset_macros_reduced']=json.loads(normalization.read_text())['reset_macros_reduced']
            files=[*REPORTS.glob(name+'_*.txt'),normalization,REPORTS/f'{name}_acceptance.json',
                   HERE/'build'/f'npu_vcu118_{name}.dcp',
                   *(HERE/'build'/f'{name}_{part}.dcp' for part in ('normalized','placed','physopt'))]
            row['outputs']={p.relative_to(ROOT).as_posix():sha(p) for p in files if p.exists()}
            if (REPORTS/f'{name}_acceptance.json').exists():
                row['summary']=inspect_closure(name)
                measured=json.loads((REPORTS/f'{name}_acceptance.json').read_text())
                clean=(row['returncode']==0 and row['summary']['constrained_paths_pass'] and
                    row['summary']['bus_skew_pass'] is True and row['summary']['bus_skew_constraints']==14 and
                    measured['drc_errors']==measured['unresolved_blackboxes']==0)
                row['status']='PASS_CONSTRAINED_TIMING' if clean else 'TIMING_OR_COVERAGE_OPEN'
            else:row['status']='IMPLEMENTATION_FAILED'
            save(path,row);need(row['inputs_unchanged'],'Locality inputs changed')
    check(name)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--name',default='closure_baseline_locality_20261030')
    parser.add_argument('--reference-stage',default='closure_queue_resume_explore_20261030')
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--run',action='store_true');group.add_argument('--check',action='store_true')
    group.add_argument('--ready',action='store_true');args=parser.parse_args()
    if args.ready:
        check_reset()
        baseline,checkpoint,reference,ref,changes=source(args.reference_stage)
        print(json.dumps(dict(status='SOURCE_READY_NOT_PLACED',baseline_checkpoint_sha256=sha(checkpoint),
                              locality_reference_sha256=sha(ref),queue_cut_applied=False,
                              no_rtl_changes=True,inherited_tooling_changes=changes),indent=2))
    elif args.run:run(args)
    else:check(args.name)
