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
def integer(value):return f'{value:,}'.replace(',',' ')
def number(value):return integer(int(value)) if value==int(value) else f'{value:,.1f}'.replace(',',' ')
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
    fpga_timing=dict(fpga_timing_stage='Chưa có acceptance',fpga_setup='—',fpga_hold='—',
                     fpga_drc='—',fpga_acceptance_path='fpga/vcu118/README.md',fpga_progress='',
                     fpga_implementation_detail='Chưa có record implementation hoàn tất.',
                     fpga_coverage_detail='Coverage/reset/CDC còn OPEN.',
                     fpga_reset_detail='Chưa có record ECO reset hoàn tất.')
    fpga_reference=a.get('fpga_vcu118',{})
    if fpga_reference.get('path'):
        fpga=load(root/fpga_reference['path'])
        active=fpga.get('active_attempt')
        if active:
            fpga_timing['fpga_progress']=('Lượt `'+active['stage']+'` đang chạy tại mốc lưu '+active['captured_utc']+
                '; checkpoint đầu vào đã được lưu. Log đang ghi chưa được niêm phong hash hoặc coi là kết quả cuối. '
                'Xem [mốc tiến độ](fpga/vcu118/reports/implementation_progress.json).')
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
                        f"Lượt `{stage}` hoàn tất: WNS {summary['setup_wns_ns']:+.3f} ns, "
                        f"TNS {summary['setup_tns_ns']:+.3f} ns, "
                        f"{integer(summary['setup_failing_endpoints'])} endpoint setup lỗi; "
                        f"{integer(counts['# of fully routed nets'])}/{integer(counts['# of routable nets'])} net đã route. "
                        f"Bus-skew: {summary['bus_skew_constraints']} constraint, kết quả {summary['bus_skew_pass']}. "
                        'Xem các đường chậm và DRC/CDC trong bộ report của chính candidate này.')
                    if fpga['stages'][stage].get('requires_full_soc_validation'):
                        fpga_timing['fpga_implementation_detail']+=' Đây là candidate thay backpressure queue; gate chức năng toàn SoC còn OPEN, không được dùng thay kết quả CPU baseline.'
                    fpga_timing['fpga_coverage_detail']=(
                        f"Timing coverage của `{stage}`: `no_clock = {coverage['no_clock']}`, "
                        f"`unconstrained_internal_endpoints = {coverage['unconstrained_internal_endpoints']}`, "
                        f"`no_input_delay = {coverage['no_input_delay']}`, "
                        f"`no_output_delay = {coverage['no_output_delay']}`, "
                        f"`partial_input_delay = {coverage['partial_input_delay']}`. "
                        'Các crossing Critical/Unknown ở JTAG/MIG và release/reset vật lý vẫn cần review riêng.')
                break
        reset_candidates=[]
        for stage in stages:
            execution=load(root/fpga['stages'][stage]['path'])
            if execution.get('reset_macros_reduced'):
                reset_candidates.append(f"`{stage}`: {execution['reset_macros_reduced']} macro")
        if reset_candidates:
            fpga_timing['fpga_reset_detail']=(
                'Đã áp dụng ECO lên checkpoint riêng: '+', '.join(reset_candidates)+
                '. INIT/polarity, constant pin và kết nối được audit trực tiếp; xem execution record và '
                'report timing của candidate. Phép rút gọn này chưa đóng CDC/reset hoặc recovery DDR trên board.')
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
                     'PASS_BITSTREAM_BUILD':'Đã đóng phạm vi build; boot board và isolation vật lý là gate riêng',
                     'PASS_ROUTED_TIMING_DRC':'Timing và DRC đã đạt; còn review coverage/CDC/reset, xuất bitstream và boot board',
                 }.get(a.get('fpga_vcu118',{}).get('status'),
                     'Đóng các path setup/hold còn lỗi theo record; review coverage/CDC/reset và chỉ xuất bitstream khi các gate build đạt'))
    context.update(fpga_timing)
    asic = a.get('asic_baseline')
    context['asic_summary_detail'] = (
        '**ASIC NPU riêng:** '+asic['baseline_status']+
        '; route, extracted typical-corner STA, GDS và FreePDK45 full-chip DRC đã được verifier kiểm lại. '
        'Đây là baseline học thuật với standard-cell memory; foundry/PDK, LVS, DFT, multi-RC/multi-mode, '
        'IR/EM và power theo workload còn các gate riêng. '
        'Xem [ASIC status](asic/reports/STATUS.md) và '
        '[đợt xử lý 30/10](reports/project_completion_20261030/STATUS.md).'
        if asic else 'Nhánh ASIC chưa có record được audit trong lần xuất bản này.')
    if asic and asic.get('equivalence', {}).get('path'):
        proof = asic['equivalence']
        context['asic_summary_detail'] += (' Mapping equivalence: **'+proof['status']+
            '**; đọc giả định trong [proof record]('+proof['path']+
            '). Trạng thái này không xác nhận initial/reset synchronization hoặc physical ECO.')
    if asic and asic.get('library_pvt_timing', {}).get('path'):
        pvt = asic['library_pvt_timing']
        context['asic_summary_detail'] += (' Ba thư viện PVT TT/SS/FF: **'+pvt['status']+
            '**; xem [record]('+pvt['path']+'). Cả ba dùng cùng RC trích xuất của route; '
            'đây chưa phải multi-RC, multi-mode hoặc foundry sign-off.')
    queue_cpu = a.get('queue_cut_cpu')
    context['queue_cpu_detail'] = (
        'Bộ CPU CUT=1 riêng đã PASS cho **`'+queue_cpu['implementation_stage']+
        '`**: 223 boot, 200 mạng và 2 300 lần so tensor mỗi mode thường/`-O`, '
        'gắn đúng checkpoint của candidate. Đây là cùng corpus đã dùng ở baseline, '
        'không phải mẫu độc lập mới; kết quả không chuyển sang candidate khác hoặc đóng timing/board. '
        'Xem [record]('+queue_cpu['path']+').'
        if queue_cpu else '')
    text=Template(template.read_text(encoding='utf-8')).substitute(context)
    need(re.findall(r'^## (\d+)\.',text,re.M)==[str(i) for i in range(1,11)],'Sections 1..10 changed')
    links(root/'PROJECT_STATUS_REPORT.md',text);documentation(root)
    if write:(root/'PROJECT_STATUS_REPORT.md').write_text(text,encoding='utf-8')
    return text
