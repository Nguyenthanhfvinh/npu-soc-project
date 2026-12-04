"""Render the short status report without changing technical execution records."""
from pathlib import Path
from string import Template
import hashlib
import json
import re
from urllib.parse import unquote

DIAGRAMS=tuple('reports/architecture/diagrams/'+name for name in (
    '01_soc_architecture.mmd','02_npu_datapath.mmd','03_job_sequence.mmd','04_fault_recovery.mmd'))
FLOW_REPORT='reports/architecture/ARCHITECTURE_AND_FLOW.md'
DOCUMENTS=('reports/README.md','reports/PROJECT_ENGINEERING_REPORT.md',FLOW_REPORT,*DIAGRAMS,
           'fpga/vcu118/README.md','fpga/vcu118/bsp/README.md','fpga/vcu118/reports/EXECUTION_SUMMARY.md')

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def load(path):return json.loads(path.read_text(encoding='utf-8-sig'))
def integer(value):return f'{value:,}'
def number(value):return integer(int(value)) if value==int(value) else f'{value:,.1f}'
def need(ok,why):
    if not ok:raise ValueError(why)

def links(path,text):
    for target in re.findall(r'(?<!!)\[[^\]\n]+\]\(([^)\n]+)\)',text):
        if target.startswith(('https://','http://','#','mailto:')):continue
        target=unquote(target.split('#',1)[0].strip('<>'))
        need((path.parent/target).exists(),'Broken documentation link: '+str(path)+' -> '+target)
    need(sum(line.startswith('```') for line in text.splitlines())%2==0,'Unclosed code fence: '+str(path))

def documentation(root):
    for name in DOCUMENTS:
        path=root/name;links(path,path.read_text(encoding='utf-8'))
    blocks=re.findall(r'```mermaid\n(.*?)\n```',(root/FLOW_REPORT).read_text(encoding='utf-8'),re.S)
    need(len(blocks)==len(DIAGRAMS),'Architecture diagrams incomplete')
    for text,name in zip(blocks,DIAGRAMS):
        need(text.strip()==(root/name).read_text(encoding='utf-8').strip(),'Inline/source diagram differs: '+name)
    return {name:sha(root/name) for name in DOCUMENTS}


def render_status(a,gate,root,write=True):
    template=Path(__file__).with_name('status_template.md')
    impl=gate['implementation'];old=gate['before_implementation']
    local=load(root/'reports/csr_width_20261021/lockstep_normal.json')
    followup=load(root/'reports/csr_width_20261021/followup/normal.json')
    records='\n'.join(f"| {name} | {r['started_utc']} | {r['finished_utc']} | [record]({r['path']}) |"
                      for name,r in a['records'].items())
    timing=[('Setup WNS',f"{old['setup_slack_ns']:+.3f} ns",f"{impl['setup_slack_ns']:+.3f} ns"),
            ('Setup TNS',f"{old['setup_total_negative_slack_ns']:.3f} ns",f"{impl['setup_total_negative_slack_ns']:.3f} ns"),
            ('Setup failing endpoints',old['setup_failing_endpoints'],impl['setup_failing_endpoints']),
            ('Hold WHS',f"{old['hold_slack_ns']:+.3f} ns",f"{impl['hold_slack_ns']:+.3f} ns")]
    for label,key in [('LUT','lut'),('FF','ff'),('DSP48E2','dsp'),('RAMB36E2','ramb36')]:
        timing.append((label,integer(old['resources'][key]),integer(impl['resources'][key])))
    timing_rows='\n'.join(f'| {label} | {before} | **{after}** |' for label,before,after in timing)
    metrics='\n'.join(f"| {name} | {integer(r['cycles_min'])} | {number(r['cycles_median'])} | {integer(r['cycles_max'])} | {r['bus_MB_s_median']:.3f} |"
                      for name,r in a['cpu_rtl']['normal']['metrics'].items())
    synth=a['target_synthesis']
    fpga_timing=dict(fpga_timing_stage='No acceptance yet',fpga_setup='—',fpga_hold='—',
                     fpga_drc='—',fpga_acceptance_path='fpga/vcu118/README.md',fpga_progress='',
                     fpga_implementation_detail='No completed implementation record yet.',
                     fpga_coverage_detail='Coverage/reset/CDC remain OPEN.',
                     fpga_reset_detail='No completed reset ECO record yet.')
    fpga_reference=a.get('fpga_vcu118',{})
    if fpga_reference.get('path'):
        fpga=load(root/fpga_reference['path'])
        active=fpga.get('active_attempt')
        if active:
            fpga_timing['fpga_progress']=('Run `'+active['stage']+'` was in progress at the saved checkpoint '+active['captured_utc']+
                '; the input checkpoint has been saved. The log being written has not been hash-sealed or treated as a final result. '
                'See the [progress checkpoint](fpga/vcu118/reports/implementation_progress.json).')
        stages=sorted(fpga['stages'],key=lambda name:fpga['stages'][name]['finished_utc'],reverse=True)
        for stage in stages:
            path=root/f'fpga/vcu118/reports/{stage}_acceptance.json'
            if stage in fpga['stages'] and path.exists():
                measured=load(path)
                fpga_timing.update(fpga_timing_stage=stage,
                    fpga_setup=f"{measured['setup_wns_ns']:+.3f} ns",
                    fpga_hold=f"{measured['hold_whs_ns']:+.3f} ns",fpga_drc=integer(measured['drc_errors']),
                    fpga_acceptance_path=path.relative_to(root).as_posix())
                summary=fpga.get('implementation_reports',{}).get(stage)
                if summary:
                    counts=summary['route_counts'];coverage=summary['timing_coverage']
                    fpga_timing['fpga_implementation_detail']=(
                        f"Run `{stage}` completed: WNS {summary['setup_wns_ns']:+.3f} ns, "
                        f"TNS {summary['setup_tns_ns']:+.3f} ns, "
                        f"{integer(summary['setup_failing_endpoints'])} failing setup endpoints; "
                        f"{integer(counts['# of fully routed nets'])}/{integer(counts['# of routable nets'])} nets routed. "
                        f"Bus-skew: {summary['bus_skew_constraints']} constraints, result {summary['bus_skew_pass']}. "
                        'See the slow paths and DRC/CDC in this candidate\'s own report set.')
                    if fpga['stages'][stage].get('requires_full_soc_validation'):
                        fpga_timing['fpga_implementation_detail']+=' This is the backpressure-queue replacement candidate; the full-SoC functional gate remains OPEN and it must not be used in place of the CPU baseline results.'
                    fpga_timing['fpga_coverage_detail']=(
                        f"Timing coverage of `{stage}`: `no_clock = {coverage['no_clock']}`, "
                        f"`unconstrained_internal_endpoints = {coverage['unconstrained_internal_endpoints']}`, "
                        f"`no_input_delay = {coverage['no_input_delay']}`, "
                        f"`no_output_delay = {coverage['no_output_delay']}`, "
                        f"`partial_input_delay = {coverage['partial_input_delay']}`. "
                        'The Critical/Unknown crossings at JTAG/MIG and the physical release/reset still need a separate review.')
                break
        reset_candidates=[]
        for stage in stages:
            execution=load(root/fpga['stages'][stage]['path'])
            if execution.get('reset_macros_reduced'):
                reset_candidates.append(f"`{stage}`: {execution['reset_macros_reduced']} macro")
        if reset_candidates:
            fpga_timing['fpga_reset_detail']=(
                'ECO applied to a separate checkpoint: '+', '.join(reset_candidates)+
                '. INIT/polarity, constant pins and connections were audited directly; see the execution record and '
                'the candidate\'s timing report. This reduction does not close CDC/reset or DDR recovery on the board.')
    context=dict(audit_utc=a['finished_utc'],audit_status=a['status'],record_rows=records,
                 freshness_count=len(a['freshness_checks']),manifest_count=a['active_manifest_count'],
                 timing_rows=timing_rows,cpu_metrics_rows=metrics,
                 yosys_lut=integer(synth['lut']),yosys_ff=integer(synth['ff']),
                 yosys_dsp=synth['dsp'],yosys_ramb36=synth['ramb36'],
                 lockstep_jobs=integer(local['directed_jobs']),lockstep_clocks=integer(local['cycle_checks']),
                 followup_directed=integer(followup['directed_jobs']),followup_random=integer(followup['random_jobs']),
                 followup_clocks=integer(followup['cycle_checks']),
                 clock_ns=f"{impl['clock_ns']:.3f}",part=impl['part'],
                 fpga_build_status=a.get('fpga_vcu118',{}).get('status','OPEN'),
                 fpga_next_action={
                     'PASS_BITSTREAM_BUILD':'Build scope closed; board boot and physical isolation are separate gates',
                     'PASS_ROUTED_TIMING_DRC':'Timing and DRC met; coverage/CDC/reset review, bitstream export and board boot remain',
                 }.get(a.get('fpga_vcu118',{}).get('status'),
                     'Close the remaining failing setup/hold paths according to the record; review coverage/CDC/reset and only export the bitstream once the build gates pass'))
    context.update(fpga_timing)
    asic = a.get('asic_baseline')
    context['asic_summary_detail'] = (
        '**Standalone ASIC NPU:** '+asic['baseline_status']+
        '; route, extracted typical-corner STA, GDS and FreePDK45 full-chip DRC were rechecked by the verifier. '
        'This is an educational baseline with standard-cell memory; foundry/PDK, LVS, DFT, multi-RC/multi-mode, '
        'IR/EM and workload power remain separate gates. '
        'See [ASIC status](asic/reports/STATUS.md) and '
        '[the 30 October work round](reports/project_completion_20261030/STATUS.md).'
        if asic else 'The ASIC branch has no audited record in this publication.')
    if asic and asic.get('equivalence', {}).get('path'):
        proof = asic['equivalence']
        context['asic_summary_detail'] += (' Mapping equivalence: **'+proof['status']+
            '**; read the assumptions in the [proof record]('+proof['path']+
            '). This status does not confirm initial/reset synchronization or physical ECO.')
    if asic and asic.get('library_pvt_timing', {}).get('path'):
        pvt = asic['library_pvt_timing']
        context['asic_summary_detail'] += (' Three PVT libraries TT/SS/FF: **'+pvt['status']+
            '**; see the [record]('+pvt['path']+'). All three use the same extracted RC of the route; '
            'this is not yet multi-RC, multi-mode or foundry sign-off.')
    queue_cpu = a.get('queue_cut_cpu')
    context['queue_cpu_detail'] = (
        'The separate CUT=1 CPU suite PASSED for **`'+queue_cpu['implementation_stage']+
        '`**: 223 boots, 200 networks and 2,300 tensor comparisons per normal/`-O` mode, '
        'bound to the exact checkpoint of the candidate. This is the same corpus used in the baseline, '
        'not a new independent sample; the result does not carry over to other candidates or close timing/board. '
        'See the [record]('+queue_cpu['path']+').'
        if queue_cpu else '')
    text=Template(template.read_text(encoding='utf-8')).substitute(context)
    need(re.findall(r'^## (\d+)\.',text,re.M)==[str(i) for i in range(1,11)],'Sections 1..10 changed')
    links(root/'PROJECT_STATUS_REPORT.md',text);documentation(root)
    if write:(root/'PROJECT_STATUS_REPORT.md').write_text(text,encoding='utf-8')
    return text
