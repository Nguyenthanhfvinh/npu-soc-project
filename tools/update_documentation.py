"""Render current documentation from recorded results; never refresh execution evidence.

Run after the native read-only verifiers. This is a documentation snapshot,
not a replacement for PROJECT_STATUS_AUDIT.json or a new hardware run.
"""
from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
DATE = '19/11/2026'
DEMO = 'demos/mnist_app'
REAL_RUN = DEMO + '/' + (ROOT/DEMO/'LATEST_BENCHMARK.txt').read_text().strip().replace('\\','/')
REAL_AUDIT = DEMO + '/' + (ROOT/DEMO/'LATEST_AUDIT.txt').read_text().strip().replace('\\','/')
FPGA = 'closure_queue_locality_r2_verified_20261116'
RECORDS = {
    'P205': 'p2/05_soc_integration_verification/reports/regression.json',
    'P301': 'p3/01_golden_model_vectors/reports/verification.json',
    'P302': 'p3/02_quantized_mlp_cnn/reports/verification.json',
    'P303': 'p3/03_systemc_tlm_vp/reports/verification.json',
    'trained': 'p3/04_trained_workloads/reports/verification.json',
    'RTL': 'p4/reports/verification.json',
    'HAL_RTL': 'p4/platform_integration/reports/verification.json',
    'CPU_RTL': 'reports/soc_boot_20261018/verification.json',
    'FPGA_R2': f'fpga/vcu118/reports/{FPGA}_execution.json',
    'FPGA_CPU_R2': 'fpga/vcu118/reports/queue_cut_soc/verification.json',
    'OOC_R2': 'reports/pingpong_20261115/vivado_r4/implementation.json',
    'OOC_R2_execution': 'reports/pingpong_20261115/vivado_r4/execution.json',
    'ZEDBOARD_OOC_100M': 'fpga/zedboard/reports/ooc_100mhz/implementation.json',
    'ZEDBOARD_SOC_100M': 'fpga/zedboard/reports/soc_100mhz/implementation.json',
    'ZEDBOARD_VERIF': 'fpga/zedboard/reports/verification.json',
    'ASIC_RTL': 'asic/reports/rtl.json',
    'ASIC_synthesis': 'asic/reports/synthesis.json',
    'ASIC_physical': 'asic/reports/physical.json',
    'ASIC_gate': 'asic/reports/gate.json',
    'ASIC_streamout': 'asic/reports/streamout.json',
    'ASIC_extracted': 'asic/reports/postroute_timing.json',
    'ASIC_DRC': 'asic/reports/drc.json',
    'ASIC_EQY': 'asic/reports/eqy_equivalence.json',
    'ASIC_PVT': 'asic/reports/pvt.json',
    'benchmark': 'reports/benchmark_20261111/benchmark_results.json',
    'real_MNIST_networks': REAL_RUN + '/summary.json',
    'real_MNIST_GEMM': REAL_RUN + '/gemm/results.json',
    'MNIST_app': DEMO + '/APP_VALIDATION.json',
    'MNIST_independent_audit': REAL_AUDIT + '/AUDIT.json',
    'real_data_negative_tests': 'demos/npu_speedup/REAL_DATA_TESTS.json',
}


def read(path):
    return json.loads((ROOT / path).read_text(encoding='utf-8-sig'))


def digest(path):
    return hashlib.sha256((ROOT / path).read_bytes()).hexdigest()


def main():
    rows = {key: read(path) for key, path in RECORDS.items()}
    fpga = rows['FPGA_R2']
    acceptance = read(f'fpga/vcu118/reports/{FPGA}_acceptance.json')
    ooc = rows['OOC_R2']
    zb_ooc = rows['ZEDBOARD_OOC_100M']
    zb_soc = rows['ZEDBOARD_SOC_100M']
    syn = rows['ASIC_synthesis']['metrics']
    tt = rows['ASIC_extracted']['metrics']
    proof = rows['ASIC_EQY']
    for key in ('P205', 'P301', 'P302', 'P303', 'trained', 'RTL', 'HAL_RTL',
                'ZEDBOARD_OOC_100M', 'ZEDBOARD_VERIF',
                'ASIC_RTL', 'ASIC_synthesis', 'ASIC_physical', 'ASIC_gate',
                'ASIC_streamout', 'ASIC_extracted', 'ASIC_DRC'):
        if rows[key]['status'] != 'PASS':
            raise ValueError(f'Incomplete recorded result: {key}: {rows[key]["status"]}')
    assert fpga['status'] == 'PASS_CONSTRAINED_TIMING'
    assert fpga['requires_full_soc_validation'] is False
    assert rows['FPGA_CPU_R2']['implementation_stage'] == fpga['input_stage']
    assert zb_soc['status'] == 'PASS_BITSTREAM_AND_XSA_READY'
    assert zb_soc['drc_errors'] == 0 and zb_soc['setup_wns_ns'] >= 0.0 and zb_soc['hold_whs_ns'] >= 0.0
    assert proof['partition_count'] == proof['passed_partition_count'] == 648
    assert rows['ASIC_DRC']['marker_count'] == 0
    # Bind each cited source, including the acceptance table used below.
    bindings = {path: digest(path) for path in RECORDS.values()}
    extra = f'fpga/vcu118/reports/{FPGA}_acceptance.json'
    bindings[extra] = digest(extra)
    snapshot = dict(documentation_date='2026-11-19', timezone='Asia/Bangkok',
                    scope='Documentation snapshot including real-MNIST R2 app/network/GEMM evidence and ZedBoard 100 MHz records; no unrecorded simulation.',
                    physical_signoff=False, records=bindings)
    (ROOT/'reports/DOCUMENTATION_SOURCES.json').write_text(
        json.dumps(snapshot, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    pvt_rows = '\n'.join(
        f"| {name} | {item['voltage']} | {item['temperature_c']} | {item['metrics']['setup_wns_ns']:+.9f} | {item['metrics']['hold_wns_ns']:+.9f} | {'Đạt' if item['timing_met'] else 'OPEN'} |"
        for name, item in rows['ASIC_PVT']['corners'].items())
    record_rows = '\n'.join(
        f"| {key} | {value.get('status', 'Xem chỉ tiêu trong record')} | {value.get('started_utc', '—')} | {value.get('finished_utc', '—')} | [record]({RECORDS[key]}) |"
        for key, value in rows.items())
    report = f'''# Trạng thái NPU SoC V0 — kết quả hiện tại

Cập nhật tài liệu **{DATE} (Asia/Bangkok)** từ các record được dẫn bên dưới.
Đây là tổng hợp tài liệu gắn chặt với các record thực thi đã niêm phong SHA-256.
[Danh sách nguồn và SHA-256](reports/DOCUMENTATION_SOURCES.json) ràng buộc số liệu sử dụng.
`PROJECT_STATUS_AUDIT.json` giữ mốc audit cũ 15/11 lúc 08:32 UTC và hash của bản báo cáo
trước R2; không sửa hash audit lịch sử để tạo PASS.

## 1. Kết quả chính và phạm vi

- R2 mặc định bật `ENABLE_PINGPONG=1`: A/B mỗi SRAM có hai bank 512 B;
  COMPUTE chunk hiện tại chồng với READ_A/READ_B của chunk kế tiếp.
  `ENABLE_PINGPONG=0` giữ lịch R1 tuần tự. C vẫn 256 B; tổng scratchpad R2 là 2 304 B.
- RTL, HAL và firmware CVA6/Cheshire đã chạy lại ngày 15/11; suite CPU có 223 boot,
  200 mạng, 400 GEMM và 2 300 so sánh tensor mỗi mode thường/`-O`, không skip.
  MNIST subset 100 ảnh/model: MLP 99/100, CNN 97/100; chưa đánh giá toàn bộ 10 000 ảnh test.
- **VCU118 (`xcvu9p-flga2104-2L-e`, 100 MHz):**
  - Wrapper R2 OOC: WNS **+{ooc['setup_slack_ns']:.3f} ns**, hold **+{ooc['hold_slack_ns']:.3f} ns**,
    DRC 0, {ooc['ff']:,} FF, {ooc['dsp']} DSP, {ooc['ramb36']} RAMB36E2
    (`lut_cells_by_prefix={ooc['lut_cells_by_prefix']}`).
  - Toàn SoC Cheshire/CVA6 R2 candidate `{FPGA}` ngày 16/11:
    `PASS_CONSTRAINED_TIMING`, setup **+{acceptance['setup_wns_ns']:.3f} ns**,
    hold **+{acceptance['hold_whs_ns']:.3f} ns**, DRC/blackbox 0; CPU gate gắn đúng checkpoint
    (`requires_full_soc_validation=False`). Chưa xuất bitstream hoặc chạy board VCU118.
- **ZedBoard (`xc7z020clg484-1`, Zynq-7020 PS + PL, 100 MHz — cập nhật 18/11):**
  - Bản RTL baseline chưa pipeline (`reports/zedboard_feasibility`) chỉ đạt 33,3 MHz (+3,401 ns; trượt −12,075 ns ở 100 MHz và −0,213 ns ở 40 MHz do chuỗi kiểm tra CSR ~25 ns và bộ nhân địa chỉ 64-bit).
  - Nhánh tối ưu vi kiến trúc [`fpga/zedboard`](fpga/zedboard/README.md) (pipeline CSR 3 chặng, khử 7 DSP nhân địa chỉ ở controller, nhân bản thanh ghi điều khiển theo hàng PE, pipeline BRAM/MAC, LUTRAM gasket, cầu nối AXI4-Lite đăng ký và bộ đếm chu kỳ phần cứng `+0x2000`):
    - Wrapper OOC 100 MHz: setup **+{zb_ooc['setup_slack_ns']:.3f} ns**, hold **+{zb_ooc['hold_slack_ns']:.3f} ns**, {zb_ooc['slice_luts']:,} LUT, {zb_ooc['ff']:,} FF, {zb_ooc['dsp']} DSP48E1, {zb_ooc['ramb36']} RAMB36E1, DRC 0.
    - Toàn SoC PS + PL 100 MHz (`M_AXI_GP0` + `S_AXI_HP0` 64-bit + `IRQ_F2P[0]` + 8 LED): setup **+{zb_soc['setup_wns_ns']:.3f} ns**, hold **+{zb_soc['hold_whs_ns']:.3f} ns**, TNS 0, DRC 0; chiếm **{zb_soc['slice_luts']:,} LUT ({zb_soc['slice_luts_pct']:.2f} %)**, **{zb_soc['slice_registers']:,} FF ({zb_soc['slice_registers_pct']:.2f} %)**, **{zb_soc['ramb36e1']} RAMB36E1 ({zb_soc['ramb36e1_pct']:.2f} %)**, **{zb_soc['dsp48e1']} DSP48E1 ({zb_soc['dsp48e1_pct']:.2f} %)**.
    - Đã xuất sẵn Bitstream (`zedboard_soc_wrapper.bit`), Vitis Hardware Platform (`zedboard_soc_wrapper.xsa`) và Firmware Bare-Metal ARM Cortex-A9 (`zedboard_npu_mnist.elf`), vượt qua toàn bộ kiểm thử P4/SVA, subsystem TB và parity bit-exact 100 ảnh MNIST. Chờ cắm mạch ZedBoard vật lý để ghi log chạy JTAG/UART thực tế.
- **ASIC Nangate45 R2 (100 MHz):** synthesis **{syn['cell_count']:,} cell**, cell area **{syn['cell_area_um2']:.3f} µm²**;
  sau P&R **{rows['ASIC_physical']['reported_cell_area_um2']:.0f} µm²**, {rows['ASIC_physical']['antenna_diodes']['total']} diode antenna,
  router violation 0, full-chip FreePDK45 DRC 0 marker.
  SPEF OpenRCX typical setup **+{tt['setup_wns_ns']:.9f} ns**, hold **+{tt['hold_wns_ns']:.9f} ns**.
  EQY/PDR **{proof['passed_partition_count']}/{proof['partition_count']} partition PASS**;
  proof là HDL undef-aware refinement sau async2sync, chưa qualification initial/reset hoặc physical ECO/DFT.

## 2. Hợp đồng và phân chia CPU/NPU

Signed INT8 × INT8 → raw INT32; zero-point 0; array output-stationary 8×8;
K_TILE=64; M≤1 024, N≤256, K≤4 096; action cap≤65 536.
`T=ceil(M/8)*ceil(N/8)`, `Q=ceil(K/64)`, `S=T*(3Q+2)`.
Ping-pong giữ số action và layout DDR, chỉ thay lịch thực thi và bank nội bộ.
Mỗi operand chunk vẫn chuyển 512 B; mỗi C tile 256 B.
CPU làm packing/im2col, bias, requantization, ReLU, pooling và argmax.
ABI 1.0 có 25 CSR; DMA 64-bit, fixed ID 0, INCR≤16 beat, không vượt 4 KiB.
- Trên **Cheshire/CVA6**: CSR `0x03010000`, supervisor `0x03011000`; DMA uncached `[0x80400000,0x80800000)`; PLIC source 58, hart 0-M context 0.
- Trên **ZedBoard Zynq-7020**: CSR `0x43C00000`, supervisor `0x43C01000`, extension/perf-counter `0x43C02000` (`OPT_A_BROADCAST` + bộ đếm chu kỳ 100 MHz); DMA Non-Cacheable 16 MiB `[0x10000000,0x11000000)` qua `S_AXI_HP0`; ngắt `IRQ_F2P[0]` (GIC ID 61).
Xem [Đặc tả hiện tại](doc/spec.md) và [Hướng dẫn ZedBoard](fpga/zedboard/README.md).

## 3. Benchmark CPU/NPU R2 và So sánh Triển khai ZedBoard

[Benchmark có fence tại ranh giới phase](reports/benchmark_20261111/README.md), chạy 15/11,
đo `mcycle` trong mô phỏng CVA6/Cheshire ở giả định 100 MHz. CPU là vòng lặp C vô hướng `-O2`.
Pha “NPU hw” trên CVA6 gồm HAL submit, MMIO, NPU, PLIC, WFI và ISR return; trên phân hệ ZedBoard (`+0x2000`), phần cứng PL đếm trực tiếp cả chu kỳ thuần `START → DONE`, `COMPUTE`, `DMA` và `Ping-Pong Overlap`.

| Chỉ tiêu | Kết quả |
| --- | --- |
| Speedup pha HAL submit → ISR trên các GEMM (CVA6 R2) | 0,93–68,59× |
| MAC/cycle tốt nhất trên khoảng đo CVA6 | 6,51/64 ≈ 10,2 % |
| MLP image 0, base / fast e2e (CVA6 R2) | 1,62× / 3,20× |
| CNN image 0, base / fast e2e (CVA6 R2) | 1,00× / 3,40× |
| Cải thiện pha NPU R2 so R1 khi nhiều K chunk | Khoảng 5–14 %; single-chunk không đổi |
| Nâng tần số tối đa trên ZedBoard `xc7z020clg484-1` | **33,3 MHz → 100,0 MHz (3,0×)**; WNS toàn SoC **+{zb_soc['setup_wns_ns']:.3f} ns** |

Các số network CVA6 áp dụng image 0 của benchmark, không phải median 100 ảnh hoặc số đo board vật lý.
Các kết quả unfenced trước 15/11 được giữ là superseded, không dùng làm baseline hiện tại.

## 4. ASIC PVT và gate còn mở

Ba Liberty dùng cùng RC route TT, chưa multi-RC/multi-mode sign-off.

| PVT | V | °C | Setup WNS ns | Hold WNS ns | Kết luận |
| --- | ---: | ---: | ---: | ---: | --- |
{pvt_rows}

Physical-stage timing trước OpenRCX có hold âm; kết luận typical đạt dựa vào
`postroute_timing.json` với SPEF, không dùng số pre-extraction thay cho số extracted.
Nangate45/FreePDK45 là baseline học thuật; memory bằng standard cell, chưa SRAM macro.
Cell area không phải diện tích die hoặc phép đo silicon.
Trường `memory_implementation` trong record synthesis còn ghi 1 280 B của R1;
dung lượng R2 theo RTL là 2 304 B. Giữ nguyên record thực thi và ghi rõ khác biệt metadata.

Các gate còn mở: cắm mạch ZedBoard chạy `program_zedboard.tcl` thu log JTAG/UART thực tế; bitstream/boot trên VCU118; DDR commit/retirement và recovery vật lý;
review reset/CDC/RDC; đóng slow setup và fast hold ASIC; foundry PDK/SRAM, sign-off DRC/LVS/IR/EM,
DFT/ATPG và workload power; post-processing trong core; toàn bộ 10 000 ảnh MNIST test set.

## 5. Record thực thi và thời gian UTC

Ngày trong tên thư mục là milestone, không phải ngày chạy. Mỗi dòng giữ timestamp gốc.
PASS chỉ áp dụng phạm vi trong record. Không cộng các suite có chung corpus thành số test độc lập.

| Record | Trạng thái ghi nhận | started_utc | finished_utc | Nguồn |
| --- | --- | --- | --- | --- |
{record_rows}

## 6. Cách dùng tài liệu

[Mục lục báo cáo](reports/README.md), [bộ tài liệu đồ án](reports/do_an_npu/README.md),
[triển khai ZedBoard 100 MHz](fpga/zedboard/README.md),
[kiến trúc và flow](reports/architecture/ARCHITECTURE_AND_FLOW.md),
[quá trình thiết kế](reports/PROJECT_ENGINEERING_REPORT.md).
P0–P3 HAS/MAS, reference models, R1 và các archive giữ hợp đồng/mốc lịch sử;
không coi mô hình timing tuần tự của chúng là lịch R2 thực đo.
Gói IP `ip_package/npu_v1.0/rtl/core` giữ nguyên R2 chuẩn; nhánh `fpga/zedboard/rtl` chứa bản tối ưu sâu cho Zynq-7020 100 MHz.
`--check` xác nhận freshness/hash; không được tính là lần chạy simulation/P&R mới.
'''
    real=rows['real_MNIST_networks']
    gemm=rows['real_MNIST_GEMM']
    if real['status']!='PASS' or gemm['status']!='PASS' or rows['real_data_negative_tests']['status']!='PASS':
        raise ValueError('Real-MNIST evidence incomplete')
    network_lines=[]
    for model in ('mlp','cnn'):
        selected=[r for r in real['networks'] if r['model']==model]
        low=min(r['speedup'] for r in selected)
        high=max(r['speedup'] for r in selected)
        correct=sum(r['prediction']==r['digit'] for r in selected)
        network_lines.append(f'| {model.upper()} | {low:.4f}–{high:.4f}× | {correct}/{len(selected)} |')
    block='''## Demo MNIST dữ liệu thật — cập nhật 19/11/2026

Mỗi chữ số 0–9 lấy ảnh đầu tiên trong subset có sẵn, không lọc theo dự đoán hoặc tốc độ.
MLP/CNN chạy 3 fresh boot/mode/ảnh: 120 boot inference, cộng 24 boot cho 4 GEMM.
CPU và NPU khớp golden bit-for-bit. Đây là cycle RTL CVA6/Cheshire tại clock mô hình
100 MHz, không phải phép đo board. CPU dùng scalar C GCC `-O2`; trọng số nạp trước,
dynamic packing, DMA, polling, unpack và các toán tử CPU nằm trong thời gian toàn mạng.

| Model | Khoảng speedup toàn mạng (median 3 lần) | Accuracy trên 10 ảnh |
|---|---:|---:|
'''+ '\n'.join(network_lines)+'''

Accuracy 10 ảnh và kết quả 100 ảnh/model ở mục 1 là hai tập đánh giá khác nhau.
PASS số học không đồng nghĩa dự đoán luôn đúng nhãn. FC nhỏ có thể chậm hơn trên NPU.
10 test app, 2 test giả ảnh/trọng số (kể cả cập nhật checksum), audit không nạp đáp án
và kiểm tra phụ thuộc trọng số đã PASS.
Xem [báo cáo dữ liệu thật](reports/benchmark_real_mnist/README.md),
[kết quả từng ảnh]('''+REAL_RUN+'''/RESULTS.md) và [cách chạy](demos/README.md).
Benchmark 15/11 ở mục 3 giữ phạm vi HAL submit→ISR và base/fast riêng;
không ghép với phép đo polling của app để suy ra mức tăng tốc R1/R2.

'''
    report=report.replace('## 4. ASIC PVT',block+'## 4. ASIC PVT',1)
    folder=ROOT/'reports/benchmark_real_mnist'
    folder.mkdir(exist_ok=True)
    details=block.replace('reports/benchmark_real_mnist/README.md','README.md').replace(']('+REAL_RUN,'](../../'+REAL_RUN).replace('](demos/README.md)','](../../demos/README.md)')
    details=details.replace('ở mục 1','trong báo cáo trạng thái project').replace('Benchmark 15/11 ở mục 3','Benchmark 15/11 lịch sử')
    details=details.replace('Xem [báo cáo dữ liệu thật](README.md),\n','Xem ')
    details=details.replace('## Demo MNIST','# Demo MNIST',1)
    details+='''\n## GEMM từ activation và trọng số thật

Các operand lấy từ ảnh chữ số 0 trong bộ demo; CNN dùng im2col/activation
được golden model tính từ cùng ảnh. Mỗi dòng là median 3 lần/mode.

| Lớp | M × N × K | CPU cycle | CPU+NPU cycle | Speedup |
|---|---|---:|---:|---:|
'''
    for r in gemm['cases']:
        details+=f'| {r["name"]} | {r["m"]} × {r["n"]} × {r["k"]} | {r["cpu_cycles"]:,} | {r["npu_cycles"]:,} | {r["speedup"]:.3f}× |\n'
    details+='''
Speedup = CPU cycle / CPU+NPU cycle; nhỏ hơn 1 nghĩa là NPU chậm hơn CPU.
Pha NPU+driver gồm HAL/CSR, DMA, compute và polling, không phải compute thuần.
Min/max và từng lần đo lưu trong JSON. 1 ms tương ứng 100.000 cycle ở 100 MHz.

## Nguồn dữ liệu và bằng chứng

Ảnh/model INT8 từ `p3/04_trained_workloads/artifacts`, model huấn luyện bằng
60.000 ảnh MNIST, calibration chỉ dùng dữ liệu train. Provenance lưu URL, SHA256
dataset và chỉ số ảnh test gốc. Không huấn luyện lại hoặc tạo ảnh ngẫu nhiên cho bảng này.
Checker tái tạo cả bốn cặp operand từ ảnh/model gốc; checksum tự sửa không đủ để qua kiểm tra.
Audit chạy không nạp golden vào firmware, cố ý làm sai golden, thay trọng số NPU
và từ chối simulator chưa được xác minh. Mọi tensor/logit phải khớp golden độc lập.

'''
    for label,path in [('Kết quả mạng',RECORDS['real_MNIST_networks']),('Kết quả GEMM',RECORDS['real_MNIST_GEMM']),('Kiểm chứng app',RECORDS['MNIST_app']),('Audit độc lập',RECORDS['MNIST_independent_audit']),('Hai test chống giả dữ liệu',RECORDS['real_data_negative_tests'])]:
        details+=f'- [{label}](../../{path})\n'
    details+='\n[Danh sách record và SHA256](../DOCUMENTATION_SOURCES.json). Ngày thư mục là UTC; đợt chạy đi qua nửa đêm 18–19/11 tại Asia/Bangkok.\n'
    (folder/'README.md').write_text(details,encoding='utf-8')
    (ROOT/'PROJECT_STATUS_REPORT.md').write_text(report, encoding='utf-8')
    print('Rendered PROJECT_STATUS_REPORT.md and reports/DOCUMENTATION_SOURCES.json')


if __name__ == '__main__':
    main()
