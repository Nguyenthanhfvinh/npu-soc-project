"""Build the Vietnamese NPU HAS with Python stdlib and Windows System.Drawing.

Source: NPU_IP_HAS_v1.0.md. The OOXML package, including styles.xml, is generated
here; no external Word template is used.
No project evidence is modified or verification/build suite invoked.
"""
from __future__ import annotations
import argparse
import copy
import hashlib
import html
import json
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
STEM = 'NPU_IP_HAS_v1.0'
ASSETS = HERE / 'has_assets'
STATUS_DATE = '2026-11-22'
DISPLAY_DATE = '22/11/2026'
SOURCES = {
 'S01': ('Baseline và yêu cầu V0', ['p0/requirements/NPU_SoC_P0_V0_BASELINE.md', 'p0/requirements/P0_NPU_SOC_REQUIREMENTS.md']),
 'S02': ('ABI và thanh ghi', ['p2/01_register_abi_interfaces/spec/npu_csr_abi.json', 'p2/01_register_abi_interfaces/include/npu_csr.h', 'p2/01_register_abi_interfaces/P2_01_REGISTER_ABI_INTERFACES_V0.md']),
 'S03': ('Kiến trúc, packing và performance model', ['reports/architecture/ARCHITECTURE_AND_FLOW.md', 'p1/02_pe_array_dataflow/P1_02_COMPUTE_ENGINE_V0.md', 'p1/03_scratchpad_dma/P1_03_SCRATCHPAD_DMA_HAS_V0.md', 'p1/05_performance_has_review/P1_05_PERFORMANCE_HAS_REVIEW_V0.md']),
 'S04': ('RTL core và control/datapath', ['p4/rtl/npu_top.sv', 'p4/rtl/npu_csr.sv', 'p4/rtl/npu_controller.sv', 'p4/rtl/npu_compute.sv', 'p4/rtl/npu_pe.sv', 'p4/rtl/npu_array.sv', 'p4/rtl/npu_skew.sv', 'p4/rtl/npu_collector.sv', 'p4/rtl/npu_axi_dma.sv']),
 'S05': ('Wrapper, SRAM và boundary', ['p4/rtl/npu_platform_wrapper.sv', 'p4/rtl/npu_sram_macro.sv', 'p4/rtl/npu_scratchpad.sv', 'p4/rtl/npu_axi_isolation.sv', 'p4/rtl/npu_ddr_commit_fence.sv']),
 'S06': ('Isolation/recovery', ['platform/cheshire_v0/ISOLATION_PROTOCOL.md', 'p4/rtl/npu_isolation_guard.sv', 'p4/soc_boot/npu_ddr_queued_target.sv', 'p4/soc_boot/npu_target_reset_supervisor.sv']),
 'S07': ('Platform pin và HAL', ['platform/cheshire_v0/profile.json', 'platform/cheshire_v0/README.md', 'platform/cheshire_v0/npu_hal.h', 'platform/cheshire_v0/npu_hal.c', 'p2/05_soc_integration_verification/INTEGRATION_DECISIONS.md']),
 'S08': ('Golden và vector', ['p3/01_golden_model_vectors/README.md', 'p3/01_golden_model_vectors/reports/verification.json']),
 'S09': ('Quantization và trained MNIST', ['p3/02_quantized_mlp_cnn/APPROVED_CONTRACT.md', 'p3/04_trained_workloads/README.md', 'p3/04_trained_workloads/artifacts/training.json', 'p3/04_trained_workloads/reports/EXECUTION_SUMMARY.md', 'p3/04_trained_workloads/reports/verification.json']),
 'S10': ('SystemC/TLM', ['p3/03_systemc_tlm_vp/README.md', 'p3/03_systemc_tlm_vp/reports/verification.json']),
 'S11': ('Generic RTL verification', ['p4/README.md', 'p4/ASSERTION_MAPPING.md', 'p4/reports/verification.json']),
 'S12': ('HAL-driven RTL verification', ['p4/platform_integration/README.md', 'p4/platform_integration/reports/verification.json']),
 'S13': ('CPU boot, firmware metrics', ['p4/soc_boot/README.md', 'reports/soc_boot_20261018/verification.json', 'reports/soc_boot_20261018/metrics.json']),
 'S14': ('Vivado NPU wrapper OOC', ['reports/csr_width_20261021/TIMING_REPORT.md', 'reports/csr_width_20261021/verification.json', 'reports/csr_width_20261021/vivado/constraints.xdc']),
 'S15': ('CSR validation equivalence', ['reports/csr_width_20261021/followup/VALIDATION_EQUIVALENCE_REPORT.md', 'reports/csr_width_20261021/composed_verification.json']),
 'S16': ('Full SoC FPGA VCU118: candidate và gate (record gốc fpga/vcu118 không còn trong workspace, chưa xác minh lại)', []),
 'S17': ('Toàn dự án và engineering history', ['PROJECT_STATUS_REPORT.md', 'reports/PROJECT_ENGINEERING_REPORT.md', 'p2/05_soc_integration_verification/P2_05_NPU_SOC_MAS_V0.md', 'reports/do_an_npu/NGUON_VA_TRUY_VET.md']),
 'S18': ('ASIC Nangate45 và sửa antenna', ['asic/README.md', 'asic/reports/STATUS.md', 'asic/reports/physical.json', 'asic/reports/postroute_timing.json', 'asic/reports/drc.json', 'asic/reports/pvt.json']),
 'S19': ('Đợt xử lý sau rà soát 30/10/2026', ['reports/project_completion_20261030/STATUS.md', 'reports/project_completion_20261030/EXTERNAL_QUALIFICATION.md', 'reports/project_completion_20261030/CONSTRAINTS_REVIEW.md']),
 'S20': ('Mapping proof và provenance PVT học thuật', ['asic/reports/eqy_equivalence.json', 'asic/toolchain/nangate45_corners/provenance.json']),
 'S21': ('Inspection CDC và reset cone thực (record gốc fpga/vcu118 không còn trong workspace; tóm tắt trong constraints review)', ['reports/project_completion_20261030/CONSTRAINTS_REVIEW.md']),
 'S22': ('Lint tĩnh hai cấu hình memory', ['reports/project_completion_20261030/RTL_LINT_REVIEW.md', 'reports/project_completion_20261030/RTL_LINT_EXECUTION.json', 'reports/project_completion_20261030/RTL_MAPPED_LINT_EXECUTION.json']),
 'S24': ('Kết quả R2 hiện tại: benchmark, FPGA và ASIC', ['PROJECT_STATUS_REPORT.md', 'reports/DOCUMENTATION_SOURCES.json', 'reports/benchmark_20261111/README.md', 'reports/benchmark_20261111/benchmark_results.json', 'reports/pingpong_20261115/vivado_r4/implementation.json', 'asic/reports/eqy_equivalence.json']),
 'S23': ('Freshness hồ sơ CDC/reset và lint', ['reports/project_completion_20261030/check_auxiliary.py', 'reports/project_completion_20261030/auxiliary_check_0.log', 'reports/project_completion_20261030/auxiliary_check_1.log']),
 'S25': ('Triển khai và tối ưu 100 MHz trên ZedBoard Zynq-7020 PS+PL', ['fpga/zedboard/README.md', 'fpga/zedboard/reports/ooc_100mhz/implementation.json', 'fpga/zedboard/reports/soc_100mhz/implementation.json', 'fpga/zedboard/reports/soc_100mhz_v1_baseline/implementation.json', 'fpga/zedboard/reports/verification.json', 'reports/zedboard_feasibility/implementation.json']),
 'S26': ('Chạy trên ZedBoard thật 20/11/2026: MNIST 10 000 ảnh và selftest', ['fpga/zedboard/reports/board_run/BOARD_EVALUATION_20261120.md', 'fpga/zedboard/reports/board_run/README.md', 'fpga/zedboard/reports/board_run/demo_20261120_144217_board/summary.json', 'fpga/zedboard/reports/board_run/demo_20261120_144217_board/results.csv', 'fpga/zedboard/reports/board_run/selftest_20261120_162450/uart.log', 'fpga/zedboard/rtl/zedboard_npu_subsys.sv', 'fpga/zedboard/rtl/npu_axi_dma.sv']),
 'S27': ('Sửa lỗi sau đánh giá 22/11/2026: IP v2, timeout driver, regression chạy lại', ['ip_package/npu_zynq_v1.1/validation/validation.json', 'ip_package/npu_zynq_v1.1/README.md', 'ip_package/npu_zynq_v1.1/scripts/validate_ip.tcl', 'ip_package/npu_zynq_v1.1/package_ip.py', 'fpga/zedboard/sw/zedboard_npu_driver.c', 'fpga/zedboard/sw/zedboard_selftest_app.c', 'fpga/zedboard/reports/verification.json', 'p2/05_soc_integration_verification/reports/regression.json', 'p3/04_trained_workloads/reports/verification.json']),
}
DESCRIPTIONS = {
 'ID': 'Định danh ASCII NPU0', 'CONTROL': 'START / SOFT_RESET',
 'STATUS': 'Phase phần mềm nhìn thấy', 'IRQ_ENABLE': 'Mask DONE/ERROR',
 'IRQ_STATUS': 'Pending DONE/ERROR', 'ERROR_CODE': 'Mã lỗi terminal',
 'REJECT_STATUS': 'Sticky BUSY_START', 'ABI_VERSION': 'ABI major 1, minor 0',
 'A_LO':'A base [31:0]', 'A_HI':'A base [63:32]',
 'B_LO':'B base [31:0]', 'B_HI':'B base [63:32]',
 'C_LO':'C base [31:0]', 'C_HI':'C base [63:32]',
 'M':'Số hàng A/C', 'N':'Số cột B/C', 'K':'Chiều tích vô hướng',
 'ACTION_INDEX':'Tiến độ stage', 'ACTION_COUNT':'Tổng action snapshot',
 'JOB_COUNT':'Số START được nhận', 'CAPABILITIES':'Raw/packed/IRQ/full-word',
 'MAX_M':'Giới hạn M = 1024', 'MAX_N':'Giới hạn N = 256',
 'MAX_K':'Giới hạn K = 4096', 'MAX_ACTIONS':'Giới hạn action = 65536',
}

def prepare_manuscript():
    abi = json.loads((ROOT / SOURCES['S02'][1][0]).read_text('utf-8'))
    rows = ['| Offset | Tên | Access | Reset (hex) | Ý nghĩa |', '| --- | --- | --- | --- | --- |']
    for r in abi['registers']:
        rows.append(f"| 0x{r['offset']:03X} | {r['name']} | {r['access']} | 0x{r['reset']:08X} | {DESCRIPTIONS[r['name']]} |")
    sources = []
    for code, (title, paths) in SOURCES.items():
        sources.append(f'### {code}. {title}')
        for p in paths:
            if not (ROOT / p).is_file():
                raise FileNotFoundError(p)
            sources.append(f'- [{p}](../../{p})')
        sources.append('')
    path = HERE / f'{STEM}.md'
    raw = path.read_text('utf-8')
    # Mark generated blocks so later source edits can be rebuilt without duplication.
    for key, value in [('ABI_TABLE', '\n'.join(rows)), ('SOURCES_TABLE', '\n\n'.join(sources))]:
        begin, end = f'<!-- {key} -->', f'<!-- END_{key} -->'
        if end in raw:
            raw = re.sub(re.escape(begin) + r'.*?' + re.escape(end), lambda m: begin+'\n\n'+value+'\n\n'+end, raw, flags=re.S)
        else:
            raw = raw.replace(begin, begin+'\n\n'+value+'\n\n'+end)
    path.write_text(raw, encoding='utf-8')
    return raw, abi

def diagrams():
    def box(x,y,w,h,title,sub='',color='blue'):
        return dict(x=x,y=y,w=w,h=h,title=title,sub=sub,color=color)
    def arrow(x1,y1,x2,y2,label='',dash=False):
        return dict(x1=x1,y1=y1,x2=x2,y2=y2,label=label,dash=dash)
    specs = {
      'soc': dict(title='KIẾN TRÚC HỆ THỐNG • CHESHIRE / CVA6 + NPU', width=1600,height=850,
       boxes=[box(70,125,430,160,'CPU RISC-V CVA6','HAL • packing • CPU operators'),
              box(620,125,420,160,'Cheshire interconnect','MMIO / Regbus • AXI fabric'),
              box(1170,125,350,160,'DDR / DMA region','Uncached • 4 MiB'),
              box(620,430,420,190,'NPU V0','CSR • DMA • 8×8 PE • SRAM','orange'),
              box(70,430,430,190,'PLIC / IRQ','Source 58 • hart 0 M-mode'),
              box(1170,430,350,190,'Isolation boundary','Commit / reset / retirement'),
              box(430,715,750,75,'Clock / reset / platform qualification','', 'grey')],
       arrows=[arrow(500,205,620,205,'MMIO'),arrow(1040,205,1170,205,'AXI'),arrow(830,430,830,285,'CSR / DMA'),arrow(620,525,500,525,'IRQ'),arrow(285,430,285,285,'MEIP'),arrow(1040,525,1170,525,'guard',True),arrow(1345,430,1345,285,'target',True)],
       note='100 MHz tại boundary NPU; toàn SoC có các miền MIG / JTAG cần CDC review.'),
      'npu': dict(title='KIẾN TRÚC IP • OUTPUT-STATIONARY 8×8',width=1600,height=1000,
       boxes=[box(65,110,380,125,'CSR / snapshot / IRQ','25 CSR • ABI 1.0'),box(600,110,395,125,'Controller','Tile / K chunk / ownership'),box(1150,110,380,125,'AXI DMA','64 bit • ≤16 beat'),
              box(1150,345,380,125,'A / B SRAM','2 bank × 512 B mỗi SRAM'),box(600,345,395,125,'Feeder + skew','PRIME • valid-K • CE hold'),box(65,345,380,125,'Systolic array 8×8','64 INT8 MAC → INT32','orange'),
              box(65,590,380,125,'Collector','64 accumulators → 32 words'),box(600,590,395,125,'C SRAM','256 B / tile'),box(1150,590,380,125,'DDR write-back','WRITE_C → final completion'),
              box(330,825,930,85,'R2: COMPUTE q overlap READ_A / READ_B q+1','','grey')],
       arrows=[arrow(445,173,600,173,'START'),arrow(995,173,1150,173,'stage'),arrow(1340,235,1340,345,'READ A/B'),arrow(1150,407,995,407,'2×64 bit'),arrow(600,407,445,407,'8 lanes'),arrow(255,470,255,590,'INT32'),arrow(445,652,600,652,'64 bit'),arrow(995,652,1150,652,'64 bit'),arrow(797,235,797,345,'control',True)],
       note='R2: đọc/ghi bank khác nhau; đợi compute trước đổi bank. COLLECT / WRITE_C sau chunk cuối.'),
      'recovery': dict(title='RECOVERY • GIỮ BUFFER TỚI KHI ĐỦ ĐIỀU KIỆN PHẦN CỨNG',width=1600,height=940,
       boxes=[box(60,130,420,140,'Fault / timeout / abort','Giữ quyền sở hữu buffer','orange'),box(590,130,420,140,'REQUEST isolation','Chặn admission mới'),box(1120,130,420,140,'Drain / target retire','Không dùng timeout làm ACK'),
              box(1120,430,420,150,'Hardware ACK','Boundary + endpoint sạch'),box(590,430,420,150,'RECOVER','Đợi RECOVER_ACK'),box(60,430,420,150,'RELEASE','Cho phép job tiếp theo'),
              box(400,755,800,95,'ACK chưa đủ → giữ HOLD; C của job lỗi là invalid','','grey')],
       arrows=[arrow(480,200,590,200),arrow(1010,200,1120,200),arrow(1330,270,1330,430,'qualified'),arrow(1120,505,1010,505),arrow(590,505,480,505)],
       note='DDR queued-target recovery đã kiểm trong simulation; qualification MIG vật lý vẫn OPEN.'),
      'sequence': dict(title='MỘT JOB THÀNH CÔNG • MMIO → GEMM → IRQ',width=1600,height=1030,
       boxes=[box(50,110,330,125,'CPU / HAL','Pack + fence + START'),box(440,110,330,125,'CSR / controller','Validate + snapshot'),box(830,110,330,125,'DMA + compute','Q chunk / tile'),box(1220,110,330,125,'DDR','A / B / C packed'),
              box(830,420,330,125,'WRITE_C cuối','Completion hợp lệ'),box(440,420,330,125,'DONE + IRQ','Pending được enable'),box(50,420,330,125,'PLIC source 58','CPU vào ISR'),
              box(50,740,600,135,'Handler / HAL','Chụp STATUS / ERROR → W1C → PLIC complete'),box(830,740,720,135,'CPU tiếp tục','Fence • unpack C • bias / requant / activation')],
       arrows=[arrow(380,173,440,173),arrow(770,173,830,173),arrow(1160,173,1220,173),arrow(995,235,995,420,'all tiles'),arrow(830,483,770,483),arrow(440,483,380,483),arrow(215,545,215,740),arrow(650,807,830,807,'mret / return')],
       note='Mũi tên biểu diễn quan hệ chức năng; không phải waveform tỷ lệ theo clock.'),
    }
    ASSETS.mkdir(exist_ok=True)
    (ASSETS/'diagrams.json').write_text(json.dumps(specs,ensure_ascii=False,indent=2),encoding='utf-8')
    colors={'blue':('#EAF1F8','#1C4167'),'orange':('#FFF0E4','#B74F08'),'grey':('#F1F3F6','#5B6572')}
    for name,d in specs.items():
        s=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{d["width"]}" height="{d["height"]}" viewBox="0 0 {d["width"]} {d["height"]}">', '<defs><marker id="a" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8" fill="#536779"/></marker></defs>', '<rect width="100%" height="100%" fill="white"/>',f'<text x="50" y="55" font-family="Arial" font-weight="bold" font-size="28" fill="#1C4167">{html.escape(d["title"])}</text>']
        for b in d['boxes']:
            fill,stroke=colors[b['color']]
            s.append(f'<rect x="{b["x"]}" y="{b["y"]}" width="{b["w"]}" height="{b["h"]}" rx="12" fill="{fill}" stroke="{stroke}" stroke-width="3"/>')
            s.append(f'<text x="{b["x"]+b["w"]/2}" y="{b["y"]+b["h"]/2-5}" text-anchor="middle" font-family="Arial" font-size="25" font-weight="bold" fill="{stroke}">{html.escape(b["title"])}</text>')
            if b['sub']: s.append(f'<text x="{b["x"]+b["w"]/2}" y="{b["y"]+b["h"]/2+34}" text-anchor="middle" font-family="Arial" font-size="21" fill="#364454">{html.escape(b["sub"])}</text>')
        for a in d['arrows']:
            dash=' stroke-dasharray="8 6"' if a['dash'] else ''
            s.append(f'<line x1="{a["x1"]}" y1="{a["y1"]}" x2="{a["x2"]}" y2="{a["y2"]}" stroke="#536779" stroke-width="3"{dash} marker-end="url(#a)"/>')
            if a['label']: s.append(f'<text x="{(a["x1"]+a["x2"])/2+8}" y="{(a["y1"]+a["y2"])/2-12}" text-anchor="middle" font-family="Arial" font-size="19" fill="#364454">{html.escape(a["label"])}</text>')
        s.append(f'<text x="50" y="{d["height"]-20}" font-family="Arial" font-size="22" fill="#5B6572">{html.escape(d["note"])}</text></svg>')
        (ASSETS/f'{name}.svg').write_text('\n'.join(s),encoding='utf-8')
    subprocess.run(['powershell','-NoProfile','-ExecutionPolicy','Bypass','-File',str(HERE/'render_has_figures.ps1'),'-AssetDir',str(ASSETS)],check=True)
    return specs

def parse(raw):
    blocks=[]; lines=raw.splitlines(); i=0; section=''; tables=0
    while i<len(lines):
        s=lines[i].strip()
        if not s or s.startswith('<!--'): i+=1; continue
        if s.startswith('```'):
            code=[]; i+=1
            while i<len(lines) and not lines[i].startswith('```'): code.append(lines[i]); i+=1
            blocks.append(('code','\n'.join(code))); i+=1; continue
        m=re.match(r'^(#{1,3}) (.*)',s)
        if m:
            level=len(m[1]); title=m[2]
            if level==2: section=title
            blocks.append(('h',level,title)); i+=1; continue
        m=re.match(r'!\[(.*?)\]\((.*?)\)',s)
        if m: blocks.append(('img',m[1],m[2])); i+=1; continue
        if s.startswith('|'):
            rows=[]
            while i<len(lines) and lines[i].strip().startswith('|'):
                row=[x.strip() for x in lines[i].strip().strip('|').split('|')]
                if not all(re.fullmatch('[: -]+',x) for x in row): rows.append(row)
                i+=1
            tables+=1
            # Caption uses nearest subsection title for precise, useful lists.
            topic=next((b[2] for b in reversed(blocks) if b[0]=='h'),section)
            blocks.append(('table',rows,f'Bảng {tables:02d}. {topic}')); continue
        if re.match(r'^(\d+\. |[-*] )',s):
            blocks.append(('list',s)); i+=1; continue
        parts=[s]; i+=1
        while i<len(lines) and lines[i].strip() and not re.match(r'^(#|\||```|!\[|<!--|\d+\. |[-*] )',lines[i].strip()):
            parts.append(lines[i].strip()); i+=1
        blocks.append(('p',' '.join(parts)))
    return blocks

NS={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main','r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships','wp':'http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing','a':'http://schemas.openxmlformats.org/drawingml/2006/main','pic':'http://schemas.openxmlformats.org/drawingml/2006/picture'}
for k,v in NS.items(): ET.register_namespace(k,v)
def el(tag,attrs=None,text=None):
    prefix,local=tag.split(':'); e=ET.Element('{'+NS[prefix]+'}'+local)
    for k,v in (attrs or {}).items():
        if ':' in k: p,l=k.split(':'); k='{'+NS[p]+'}'+l
        e.set(k,str(v))
    if text is not None: e.text=text
    return e
def sub(parent,tag,attrs=None,text=None):
    child=el(tag,attrs,text); parent.append(child); return child
def xml(e): return ET.tostring(e,encoding='utf-8',xml_declaration=True)
def clean(s): return re.sub(r'\*\*(.*?)\*\*|`([^`]+)`',lambda m:m[1] or m[2],s)

BASE_STYLES = (
    '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
    '<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Arial" w:hAnsi="Arial" w:cs="Arial" w:eastAsia="Arial"/>'
    '<w:sz w:val="22"/><w:szCs w:val="22"/><w:lang w:val="vi-VN"/></w:rPr></w:rPrDefault>'
    '<w:pPrDefault><w:pPr><w:spacing w:after="100" w:line="280" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>'
    '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/></w:style>'
    + ''.join(
        f'<w:style w:type="paragraph" w:styleId="{sid}"><w:name w:val="{name}"/><w:basedOn w:val="Normal"/>'
        f'<w:next w:val="Normal"/><w:qFormat/></w:style>'
        for sid, name in (('Heading1','heading 1'),('Heading2','heading 2'),('Heading3','heading 3'),('Caption','caption'),
                          ('Header','header'),('Footer','footer'),('Code','Code'),('TOC1','toc 1'),('TOC2','toc 2')))
    + '<w:style w:type="character" w:default="1" w:styleId="DefaultParagraphFont"><w:name w:val="Default Paragraph Font"/>'
    '<w:uiPriority w:val="1"/><w:semiHidden/></w:style>'
    '<w:style w:type="table" w:default="1" w:styleId="TableNormal"><w:name w:val="Normal Table"/><w:semiHidden/>'
    '<w:tblPr><w:tblInd w:w="0" w:type="dxa"/><w:tblCellMar><w:top w:w="0" w:type="dxa"/><w:left w:w="108" w:type="dxa"/>'
    '<w:bottom w:w="0" w:type="dxa"/><w:right w:w="108" w:type="dxa"/></w:tblCellMar></w:tblPr></w:style>'
    '</w:styles>')

class Doc:
    def __init__(self):
        self.root=el('w:document'); self.body=sub(self.root,'w:body'); self.bookmark=0
        self.rels=[('rId1','styles','styles.xml'),('rId2','settings','settings.xml'),('rId3','header','header1.xml'),('rId4','footer','footer1.xml')]
        self.media={}; self.link_count=0
        self.styles=ET.fromstring(BASE_STYLES)
        self.set_styles()
    def set_styles(self):
        configs={'Normal':(22,'253446',False),'Heading1':(32,'183B5B',True),'Heading2':(25,'245477',True),'Heading3':(23,'245477',True),'Caption':(19,'536779',False),'Header':(17,'536779',False),'Footer':(17,'536779',False),'Code':(17,'253446',False),'TOC1':(21,'183B5B',True),'TOC2':(19,'364454',False)}
        for name,(size,color,bold) in configs.items():
            s=next((x for x in self.styles.findall('w:style',NS) if x.get('{'+NS['w']+'}styleId')==name),None)
            if s is None: s=sub(self.styles,'w:style',{'w:type':'paragraph','w:styleId':name}); sub(s,'w:name',{'w:val':name})
            for tag in ['w:pPr','w:rPr']:
                old=s.find(tag,NS)
                if old is not None: s.remove(old)
            pp=sub(s,'w:pPr'); sub(pp,'w:spacing',{'w:before':200 if name.startswith('Heading') else 0,'w:after':120 if name.startswith('Heading') else 100,'w:line':280,'w:lineRule':'auto'}); sub(pp,'w:widowControl')
            if name.startswith('Heading'):
                sub(pp,'w:keepNext'); sub(pp,'w:keepLines'); sub(pp,'w:outlineLvl',{'w:val':int(name[-1])-1})
            rp=sub(s,'w:rPr'); font='Consolas' if name=='Code' else 'Arial'
            sub(rp,'w:rFonts',{'w:ascii':font,'w:hAnsi':font,'w:cs':font,'w:eastAsia':font})
            sub(rp,'w:sz',{'w:val':size}); sub(rp,'w:szCs',{'w:val':size}); sub(rp,'w:color',{'w:val':color}); sub(rp,'w:lang',{'w:val':'vi-VN'})
            if bold: sub(rp,'w:b')
    def run(self,p,text,bold=False,mono=False,size=None,color=None):
        r=sub(p,'w:r'); rp=sub(r,'w:rPr')
        if bold: sub(rp,'w:b')
        if mono: sub(rp,'w:rFonts',{'w:ascii':'Consolas','w:hAnsi':'Consolas'})
        if size: sub(rp,'w:sz',{'w:val':size})
        if color: sub(rp,'w:color',{'w:val':color})
        # Break long source paths at separators without altering their visible text.
        if len(text)>65 and '/' in text: text=text.replace('/','/\u200b').replace('_','_\u200b')
        t=sub(r,'w:t',text=text); t.set('{http://www.w3.org/XML/1998/namespace}space','preserve'); return r
    def inline(self,p,text,size=None):
        pattern=r'(\*\*.*?\*\*|`[^`]+`|\[[^\]]+\]\([^)]+\))'
        for part in re.split(pattern,text):
            m=re.fullmatch(r'\[([^\]]+)\]\(([^)]+)\)',part)
            if m:
                self.link_count+=1; rid=f'link{self.link_count}'
                self.rels.append((rid,'hyperlink',m[2]))
                h=sub(p,'w:hyperlink',{'r:id':rid}); self.run(h,m[1],size=size,color='245477')
            elif part.startswith('**') and part.endswith('**'): self.run(p,part[2:-2],bold=True,size=size)
            elif part.startswith('`') and part.endswith('`'): self.run(p,part[1:-1],mono=True,size=size)
            elif part: self.run(p,part,size=size)
    def paragraph(self,text='',style='Normal',parent=None,break_before=False,anchor=None,size=None):
        p=sub(parent if parent is not None else self.body,'w:p'); pp=sub(p,'w:pPr'); sub(pp,'w:pStyle',{'w:val':style})
        if break_before: sub(pp,'w:pageBreakBefore')
        if anchor:
            self.bookmark+=1; sub(p,'w:bookmarkStart',{'w:id':self.bookmark,'w:name':anchor})
        self.inline(p,text,size)
        if anchor: sub(p,'w:bookmarkEnd',{'w:id':self.bookmark})
        return p
    def nav(self,text,target,indent=0):
        p=self.paragraph('', 'TOC1' if indent==0 else 'TOC2')
        pp=p.find('w:pPr',NS); sub(pp,'w:spacing',{'w:after':65}); sub(pp,'w:ind',{'w:left':indent*220})
        h=sub(p,'w:hyperlink',{'w:anchor':target,'w:history':1}); self.run(h,text,size=20 if indent==0 else 18)
        tabs=sub(pp,'w:tabs'); sub(tabs,'w:tab',{'w:val':'right','w:leader':'dot','w:pos':9026-indent*220})
        r=sub(p,'w:r'); sub(r,'w:tab')
        field=sub(p,'w:fldSimple',{'w:instr':f'PAGEREF {target} \\h'}); self.run(field,'',size=18)
    def table(self,rows,caption,anchor):
        p=self.paragraph(caption,'Caption',anchor=anchor); sub(p.find('w:pPr',NS),'w:keepNext')
        table=sub(self.body,'w:tbl'); pr=sub(table,'w:tblPr'); sub(pr,'w:tblW',{'w:w':9026,'w:type':'dxa'}); sub(pr,'w:tblLayout',{'w:type':'fixed'})
        borders=sub(pr,'w:tblBorders')
        for side in ['top','left','bottom','right','insideH','insideV']: sub(borders,'w:'+side,{'w:val':'single','w:sz':4,'w:color':'D3DEE8'})
        margins=sub(pr,'w:tblCellMar')
        for side in ['top','bottom','left','right']: sub(margins,'w:'+side,{'w:w':80 if side in ['top','bottom'] else 95,'w:type':'dxa'})
        cols=len(rows[0]); weights=[max(len(clean(row[j])) for row in rows) for j in range(cols)]
        weights=[max(12,min(60,x))**0.65 for x in weights]
        widths=[round(9026*w/sum(weights)) for w in weights]; widths[-1]=9026-sum(widths[:-1])
        if rows[0]==['Offset','Tên','Access','Reset (hex)','Ý nghĩa']:
            widths=[900,2050,1250,1700,3126]
        elif rows[0]==['Thanh ghi','Bit/trường','Hành vi']:
            widths=[2050,3150,3826]
        grid=sub(table,'w:tblGrid')
        for w in widths: sub(grid,'w:gridCol',{'w:w':w})
        for index,row in enumerate(rows):
            tr=sub(table,'w:tr'); trpr=sub(tr,'w:trPr'); sub(trpr,'w:cantSplit')
            if index==0: sub(trpr,'w:tblHeader')
            for j,txt in enumerate(row):
                tc=sub(tr,'w:tc'); tcp=sub(tc,'w:tcPr'); sub(tcp,'w:tcW',{'w:w':widths[j],'w:type':'dxa'}); sub(tcp,'w:vAlign',{'w:val':'center'})
                sub(tcp,'w:shd',{'w:fill':'1C4167' if index==0 else ('F0F4F8' if index%2 else 'FFFFFF'),'w:val':'clear'})
                p=self.paragraph('',parent=tc); pp=p.find('w:pPr',NS); sub(pp,'w:spacing',{'w:after':30,'w:line':250,'w:lineRule':'auto'})
                if index==0: self.run(p,clean(txt),bold=True,size=18,color='FFFFFF')
                else: self.inline(p,txt,18)
        self.paragraph('')
    def picture(self,path,caption,anchor):
        data=(HERE/path).read_bytes(); width=int.from_bytes(data[16:20],'big'); height=int.from_bytes(data[20:24],'big')
        rid=f'image{len(self.media)+1}'; name=Path(path).name; self.media[name]=data; self.rels.append((rid,'image','media/'+name))
        cx=5660000; cy=round(cx*height/width)
        p=self.paragraph(''); sub(p.find('w:pPr',NS),'w:keepNext'); sub(p.find('w:pPr',NS),'w:jc',{'w:val':'center'})
        run=sub(p,'w:r'); drawing=sub(run,'w:drawing'); inline=sub(drawing,'wp:inline',{'distT':0,'distB':0,'distL':0,'distR':0})
        sub(inline,'wp:extent',{'cx':cx,'cy':cy}); sub(inline,'wp:docPr',{'id':len(self.media),'name':name,'descr':caption})
        graphic=sub(inline,'a:graphic'); gd=sub(graphic,'a:graphicData',{'uri':NS['pic']}); pic=sub(gd,'pic:pic')
        nv=sub(pic,'pic:nvPicPr'); sub(nv,'pic:cNvPr',{'id':0,'name':name}); sub(nv,'pic:cNvPicPr')
        bf=sub(pic,'pic:blipFill'); sub(bf,'a:blip',{'r:embed':rid}); stretch=sub(bf,'a:stretch'); sub(stretch,'a:fillRect')
        sp=sub(pic,'pic:spPr'); xf=sub(sp,'a:xfrm'); sub(xf,'a:off',{'x':0,'y':0}); sub(xf,'a:ext',{'cx':cx,'cy':cy}); geo=sub(sp,'a:prstGeom',{'prst':'rect'}); sub(geo,'a:avLst')
        self.paragraph(caption,'Caption',anchor=anchor)
    def save(self,path):
        section=sub(self.body,'w:sectPr'); sub(section,'w:headerReference',{'w:type':'default','r:id':'rId3'}); sub(section,'w:footerReference',{'w:type':'default','r:id':'rId4'})
        sub(section,'w:pgSz',{'w:w':11906,'w:h':16838}); sub(section,'w:pgMar',{'w:top':1440,'w:right':1440,'w:bottom':1440,'w:left':1440,'w:header':650,'w:footer':650}); sub(section,'w:titlePg')
        settings=el('w:settings'); sub(settings,'w:defaultTabStop',{'w:val':360}); sub(settings,'w:updateFields',{'w:val':'true'})
        header=el('w:hdr'); p=self.paragraph('',style='Header',parent=header); self.run(p,'NPU_IP_HAS  |  V1.0',size=17,color='536779'); self.run(p,'     NPU SoC V0 • ABI 1.0',size=17,color='536779')
        footer=el('w:ftr'); p=self.paragraph('',style='Footer',parent=footer); self.run(p,DISPLAY_DATE+'  •  Bản kỹ thuật để rà soát',size=16,color='536779'); self.run(p,'       Trang ',size=16)
        field=sub(p,'w:fldSimple',{'w:instr':'PAGE'}); self.run(field,'1',size=16)
        self.run(p,' / ',size=16); field=sub(p,'w:fldSimple',{'w:instr':'NUMPAGES'}); self.run(field,'1',size=16)
        relns='http://schemas.openxmlformats.org/package/2006/relationships'; relroot=ET.Element('Relationships',xmlns=relns)
        for rid,typ,target in self.rels:
            attrs={'Id':rid,'Type':'http://schemas.openxmlformats.org/officeDocument/2006/relationships/'+typ,'Target':target}
            if typ=='hyperlink': attrs['TargetMode']='External'
            ET.SubElement(relroot,'Relationship',attrs)
        package=ET.Element('Relationships',xmlns=relns); ET.SubElement(package,'Relationship',{'Id':'doc','Type':'http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument','Target':'word/document.xml'})
        ct=ET.Element('Types',xmlns='http://schemas.openxmlformats.org/package/2006/content-types')
        for ext,typ in [('rels','application/vnd.openxmlformats-package.relationships+xml'),('xml','application/xml'),('png','image/png')]: ET.SubElement(ct,'Default',{'Extension':ext,'ContentType':typ})
        for name,typ in [('document','document.main'),('styles','styles'),('settings','settings'),('header1','header'),('footer1','footer')]: ET.SubElement(ct,'Override',{'PartName':f'/word/{name}.xml','ContentType':f'application/vnd.openxmlformats-officedocument.wordprocessingml.{typ}+xml'})
        with ZipFile(path,'w',ZIP_DEFLATED) as z:
            for name,data in {'[Content_Types].xml':xml(ct),'_rels/.rels':xml(package),'word/document.xml':xml(self.root),'word/styles.xml':xml(self.styles),'word/settings.xml':xml(settings),'word/header1.xml':xml(header),'word/footer1.xml':xml(footer),'word/_rels/document.xml.rels':xml(relroot)}.items(): z.writestr(name,data)
            for name,data in self.media.items(): z.writestr('word/media/'+name,data)

def make_doc(blocks):
    d=Doc()
    p=d.paragraph('NPU SOC V0','Heading1'); pp=p.find('w:pPr',NS); sub(pp,'w:spacing',{'w:before':2000,'w:after':360})
    d.paragraph('HIGH-LEVEL ARCHITECTURE\nSPECIFICATION'.replace('\n',' '),'Heading1')
    d.paragraph('ĐẶC TẢ KIẾN TRÚC CẤP CAO IP NPU\nVÀ HỒ SƠ KỸ THUẬT DỰ ÁN'.replace('\n',' '),'Heading2')
    d.paragraph('INT8 × INT8 → INT32  |  Systolic array 8×8\nRISC-V CVA6 / Cheshire / VCU118'.replace('\n',' '))
    d.paragraph('Phiên bản tài liệu 1.0  •  Phiên bản IP V0  •  ABI 1.0')
    d.paragraph('30 tháng 10 năm 2026')
    d.paragraph('BẢN KỸ THUẬT ĐỂ RÀ SOÁT — CHƯA PHÊ DUYỆT','Caption')
    d.paragraph('Nguồn kỹ thuật: repository NPU_SoC_P0_Starter_Kit.')
    d.paragraph('Người biên soạn và người duyệt: chưa khai báo.',size=19)
    d.paragraph('Mục lục','Heading1',break_before=True)
    headings=[]; table_index=[]; figure_index=[]
    for i,b in enumerate(blocks):
        if b[0]=='h' and b[1] in [2,3]:
            headings.append((i,b)); d.nav(b[2],f'h{i}',b[1]-2)
        elif b[0]=='table': table_index.append((i,b))
        elif b[0]=='img': figure_index.append((i,b))
    d.paragraph('Mục lục và danh mục dùng liên kết tới đề mục; các trường số trang được Word cập nhật khi dàn trang.',size=18)
    d.paragraph('Danh mục bảng','Heading1',break_before=True)
    for i,b in table_index: d.nav(b[2],f't{i}',1)
    d.paragraph('Danh mục hình','Heading1',break_before=True)
    for i,b in figure_index: d.nav(b[1],f'f{i}',1)
    started=False
    for i,b in enumerate(blocks):
        kind=b[0]
        if kind=='h' and b[1]==2: started=True
        if not started: continue
        if kind=='h': d.paragraph(b[2],f'Heading{b[1]-1}',break_before=b[1]==2,anchor=f'h{i}')
        elif kind=='p': d.paragraph(b[1])
        elif kind=='list':
            p=d.paragraph(b[1] if not b[1].startswith('- ') else '• '+b[1][2:]); sub(p.find('w:pPr',NS),'w:ind',{'w:left':240,'w:hanging':200})
        elif kind=='code':
            for line in b[1].splitlines():
                p=d.paragraph(line,'Code'); pp=p.find('w:pPr',NS); sub(pp,'w:shd',{'w:fill':'F0F4F8'}); sub(pp,'w:spacing',{'w:after':0,'w:line':230,'w:lineRule':'auto'})
        elif kind=='table': d.table(b[1],b[2],f't{i}')
        elif kind=='img': d.picture(b[2],b[1],f'f{i}')
    d.save(HERE/f'{STEM}.docx')
    return len(table_index),len(figure_index)

def inline_html(s):
    s=html.escape(s)
    s=re.sub(r'\[([^\]]+)\]\(([^)]+)\)',r'<a href="\2">\1</a>',s)
    s=re.sub(r'\*\*(.*?)\*\*',r'<strong>\1</strong>',s)
    s=re.sub(r'`([^`]+)`',r'<code>\1</code>',s)
    return s
def make_html(blocks):
    css='''@page{size:A4;margin:22mm 22mm 20mm}*{box-sizing:border-box}body{font:11pt/1.45 Arial,sans-serif;color:#253446;max-width:190mm;margin:20px auto}h1,h2,h3{color:#183b5b;break-after:avoid}h1{font-size:25pt}h2{font-size:18pt;break-before:page;border-bottom:2px solid #e88636;padding-bottom:8px}h3{font-size:12.5pt;margin-top:20px}p{margin:0 0 9px;text-align:justify}table{width:100%;border-collapse:collapse;font-size:9pt;margin:8px 0 18px;table-layout:auto}thead{display:table-header-group}th{background:#1c4167;color:#fff;text-align:left}td,th{padding:7px;border:1px solid #d3dee8;vertical-align:top;overflow-wrap:anywhere}tr{break-inside:avoid}tr:nth-child(even){background:#f0f4f8}figure{margin:15px 0;break-inside:avoid}img{width:100%;height:auto}figcaption,.caption{font-size:9pt;color:#536779;text-align:center;break-after:avoid}pre{background:#f0f4f8;padding:10px;font:8.5pt/1.4 Consolas,monospace;white-space:pre-wrap;overflow-wrap:anywhere;break-inside:avoid}a{color:#245477;text-decoration:none;overflow-wrap:anywhere}.cover{height:245mm;padding-top:40mm;break-after:page}.cover p{text-align:left}.cover .tag{color:#b74f08;letter-spacing:2px;font-size:10pt}.cover h1{margin:20px 0}.nav{font-size:10pt}.nav a{display:block;margin:5px 0}.nav .sub{margin-left:18px;font-size:9pt}.item{padding-left:12px;text-align:left}@media screen{body{background:#fff;padding:25px;box-shadow:0 0 20px #ddd}h2{margin-top:50px}.cover{height:auto;min-height:650px}}'''
    out=['<!DOCTYPE html><html lang="vi"><meta charset="utf-8"><title>NPU IP HAS v1.0</title><style>'+css+'</style><body>', '<section class="cover"><p class="tag">NPU SOC V0 / TECHNICAL SPECIFICATION</p><h1>HIGH-LEVEL ARCHITECTURE SPECIFICATION</h1><h3>ĐẶC TẢ KIẾN TRÚC IP NPU<br>VÀ HỒ SƠ KỸ THUẬT DỰ ÁN</h3><p>INT8 × INT8 → INT32 • Systolic array 8×8<br>CVA6 / Cheshire / VCU118</p><p>Phiên bản tài liệu 1.0 • IP V0 • ABI 1.0</p><p>28/10/2026 — Bản kỹ thuật để rà soát, chưa phê duyệt</p><p>Nguồn kỹ thuật: repository NPU_SoC_P0_Starter_Kit.<br>Người biên soạn / người duyệt: chưa khai báo.</p></section>', '<h2>Mục lục</h2><nav class="nav">']
    for i,b in enumerate(blocks):
        if b[0]=='h' and b[1] in [2,3]: out.append(f'<a class="{"sub" if b[1]==3 else "main"}" href="#h{i}">{html.escape(b[2])}</a>')
    out = [part.replace('28/10/2026', DISPLAY_DATE) for part in out]
    out.append('</nav><h2>Danh mục bảng và hình</h2><nav class="nav">')
    for i,b in enumerate(blocks):
        if b[0] in ['table','img']: out.append(f'<a href="#b{i}">{html.escape(b[2] if b[0]=="table" else b[1])}</a>')
    out.append('</nav>'); started=False
    for i,b in enumerate(blocks):
        kind=b[0]
        if kind=='h' and b[1]==2: started=True
        if not started: continue
        if kind=='h': out.append(f'<h{b[1]} id="h{i}">{html.escape(b[2])}</h{b[1]}>')
        elif kind=='p': out.append('<p>'+inline_html(b[1])+'</p>')
        elif kind=='list': out.append('<p class="item">'+inline_html(b[1])+'</p>')
        elif kind=='code': out.append('<pre>'+html.escape(b[1])+'</pre>')
        elif kind=='img': out.append(f'<figure id="b{i}"><img src="{b[2].replace(".png",".svg") if (HERE/b[2].replace(".png",".svg")).is_file() else b[2]}" alt="{html.escape(b[1])}"><figcaption>{html.escape(b[1])}</figcaption></figure>')
        elif kind=='table':
            out.append(f'<p class="caption" id="b{i}">{html.escape(b[2])}</p><table><thead><tr>')
            out.extend('<th>'+inline_html(x)+'</th>' for x in b[1][0]); out.append('</tr></thead><tbody>')
            for row in b[1][1:]: out.append('<tr>'+''.join('<td>'+inline_html(x)+'</td>' for x in row)+'</tr>')
            out.append('</tbody></table>')
    out.append('</body></html>'); (HERE/f'{STEM}.html').write_text('\n'.join(out),encoding='utf-8')

def need(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def source_binding():
    inputs={}
    for _,paths in SOURCES.values():
        for p in paths: inputs[p]=digest(ROOT/p)
    return dict(source_sha256=inputs, manuscript_sha256=digest(HERE/f'{STEM}.md'),
        generator_sha256={
        name: digest(HERE/name)
        for name in ('build_has.py', 'render_has_figures.ps1', 'export_has_pdf.ps1')
    }, asset_sha256={
        path.relative_to(HERE).as_posix(): digest(path)
        for path in sorted(ASSETS.rglob('*')) if path.is_file()
    })


def document_content_sha(path):
    # Word updates PAGEREF fields in TOC paragraphs and rewrites OOXML.
    # Bind all other body/table text, independently of those XML rewrites.
    with ZipFile(path) as archive:
        body=ET.fromstring(archive.read('word/document.xml'))
    content=[]
    for paragraph in body.findall('.//w:p',NS):
        style=paragraph.find('w:pPr/w:pStyle',NS)
        if style is not None and style.get('{'+NS['w']+'}val') in ('TOC1','TOC2'):
            continue
        text=''.join(node.text or '' for node in paragraph.findall('.//w:t',NS)).replace('\u200b','')
        if text: content.append(text)
    return hashlib.sha256(json.dumps(content,ensure_ascii=False).encode()).hexdigest()


def save_source_snapshot():
    value=dict(bindings=source_binding(),
        document_content_sha256=document_content_sha(HERE/f'{STEM}.docx'),
        html_sha256=digest(HERE/f'{STEM}.html'))
    (HERE/'HAS_SOURCE_SNAPSHOT.json').write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def verify_render_binding():
    path=HERE/'HAS_SOURCE_SNAPSHOT.json'
    snapshot=json.loads(path.read_text('utf-8'))
    need(snapshot['bindings']==source_binding(), 'HAS source changed since build; rebuild and export PDF')
    need(snapshot['document_content_sha256']==document_content_sha(HERE/f'{STEM}.docx'),
         'Word body/table content changed since build')
    need(snapshot['html_sha256']==digest(HERE/f'{STEM}.html'), 'HTML changed since build')
    rendered=json.loads((HERE/'HAS_RENDER_RESULT.json').read_text('utf-8-sig'))
    need(rendered.get('source_snapshot_sha256')==digest(path), 'PDF export does not belong to this build')
    need(rendered.get('docx_sha256')==digest(HERE/f'{STEM}.docx') and
         rendered.get('pdf_sha256')==digest(HERE/f'{STEM}.pdf'), 'Word/PDF changed after export')
    need(rendered.get('renderer')=='Microsoft Word' and rendered.get('pages',0)>0, 'Missing Word pagination')
    return snapshot,rendered


def manifest(counts):
    snapshot,rendered=verify_render_binding()
    result={'document':STEM,'status_date':STATUS_DATE,'timezone':'Asia/Bangkok',
        'scope':'Documentation build only; no RTL simulation, FPGA build or evidence refresh.',
        **snapshot['bindings'],'tables':counts[0],'figures':counts[1],'artifacts':{},
        'source_snapshot_sha256':digest(HERE/'HAS_SOURCE_SNAPSHOT.json'),
        'document_content_sha256':snapshot['document_content_sha256'],'render':rendered}
    for ext in ['md','docx','html','pdf']:
        p=HERE/f'{STEM}.{ext}'; result['artifacts'][p.name]={'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
    (HERE/'HAS_BUILD_MANIFEST.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

def validate(abi):
    with ZipFile(HERE/f'{STEM}.docx') as z:
        if z.testzip(): raise ValueError('Invalid ZIP')
        for n in z.namelist():
            if n.endswith('.xml') or n.endswith('.rels'): ET.fromstring(z.read(n))
        root=ET.fromstring(z.read('word/document.xml'))
        text=' '.join(t.text or '' for t in root.findall('.//w:t',NS))
        for r in abi['registers']:
            need(r['name'] in text and f"0x{r['offset']:03X}" in text, 'CSR missing from Word document')
        register_tables=[]
        for table in root.findall('.//w:tbl',NS):
            rows=[]
            for tr in table.findall('w:tr',NS):
                rows.append([''.join(x.text or '' for x in tc.findall('.//w:t',NS)).replace('\u200b','') for tc in tr.findall('w:tc',NS)])
            if rows and rows[0]==['Offset','Tên','Access','Reset (hex)','Ý nghĩa']: register_tables.append(rows)
        need(len(register_tables)==1 and len(register_tables[0])==26, 'Expected one 25-register CSR table')
        for row,reg in zip(register_tables[0][1:],abi['registers']):
            need(row[:4]==[f"0x{reg['offset']:03X}",reg['name'],reg['access'],f"0x{reg['reset']:08X}"], 'CSR row differs from ABI')
        expected=len(re.findall(r'^!\[', (HERE/f'{STEM}.md').read_text('utf-8'), re.M))
        need(len(root.findall('.//w:drawing',NS))==expected, f'Expected {expected} figures')
        need('[Guideline]' not in text and '<IP NAME>' not in text, 'Placeholder text remains')
        need(not root.findall('.//w:gridSpan',NS), 'No merged table cells')
        for i in range(1,12): need(f'{i}. ' in text, 'HAS section missing')
        bookmarks={n.get('{'+NS['w']+'}name') for n in root.findall('.//w:bookmarkStart',NS)}
        for h in root.findall('.//w:hyperlink',NS):
            anchor=h.get('{'+NS['w']+'}anchor')
            if anchor: need(anchor in bookmarks, 'Broken Word internal link')
    for m,n,k in [(17,19,65),(1,100,784),(1,10,100),(676,8,9),(1,10,1352)]:
        t=((m+7)//8)*((n+7)//8); q=(k+63)//64
        print(f'shape {m}x{n}x{k}: actions={t*(3*q+2)}, bytes={t*(1024*q+256)}')
    print('PASS: DOCX XML/relationships, 25 CSR, all figures, navigation, source paths and calculations.')

def main():
    parser=argparse.ArgumentParser()
    group=parser.add_mutually_exclusive_group(); group.add_argument('--finalize',action='store_true'); group.add_argument('--check',action='store_true'); args=parser.parse_args()
    if args.check:
        snapshot,rendered=verify_render_binding()
        stored=json.loads((HERE/'HAS_BUILD_MANIFEST.json').read_text('utf-8'))
        need(stored['render']==rendered, 'HAS render metadata changed')
        need(stored['document_content_sha256']==snapshot['document_content_sha256'], 'HAS content binding changed')
        need(all(stored[key]==value for key,value in source_binding().items()), 'HAS manifest source mismatch')
        need(stored['source_snapshot_sha256']==digest(HERE/'HAS_SOURCE_SNAPSHOT.json'), 'HAS snapshot changed')
        for name,expected in stored['artifacts'].items():
            need(digest(HERE/name)==expected['sha256'], 'HAS artifact changed: '+name)
        abi=json.loads((ROOT/SOURCES['S02'][1][0]).read_text('utf-8')); validate(abi)
        print('HAS source/render/manifest integrity PASS'); return
    if args.finalize:
        abi=json.loads((ROOT/SOURCES['S02'][1][0]).read_text('utf-8'))
        validate(abi)
        blocks=parse((HERE/f'{STEM}.md').read_text('utf-8'))
        manifest((sum(b[0]=='table' for b in blocks),sum(b[0]=='img' for b in blocks)))
        print('Final artifact hashes refreshed after Word/PDF export.'); return
    raw,abi=prepare_manuscript(); diagrams(); blocks=parse(raw)
    counts=make_doc(blocks); make_html(blocks); validate(abi); save_source_snapshot()
    print(f'Created {STEM}: {counts[0]} tables, {counts[1]} figures; {len(raw.split())} source words.')
if __name__=='__main__': main()
