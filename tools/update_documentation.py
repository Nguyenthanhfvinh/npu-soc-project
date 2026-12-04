"""Render current documentation from recorded results; never refresh execution evidence.

Run after the native read-only verifiers. This is a documentation snapshot,
not a replacement for PROJECT_STATUS_AUDIT.json or a new hardware run.
"""
from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
DATE = '19 November 2026'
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
        f"| {name} | {item['voltage']} | {item['temperature_c']} | {item['metrics']['setup_wns_ns']:+.9f} | {item['metrics']['hold_wns_ns']:+.9f} | {'Met' if item['timing_met'] else 'OPEN'} |"
        for name, item in rows['ASIC_PVT']['corners'].items())
    record_rows = '\n'.join(
        f"| {key} | {value.get('status', 'See the metrics in the record')} | {value.get('started_utc', '—')} | {value.get('finished_utc', '—')} | [record]({RECORDS[key]}) |"
        for key, value in rows.items())
    report = f'''# NPU SoC V0 status — current results

Documentation updated **{DATE} (Asia/Bangkok)** from the records cited below.
This is a documentation summary tightly bound to execution records sealed with SHA-256.
The [list of sources and SHA-256](reports/DOCUMENTATION_SOURCES.json) binds the figures used.
`PROJECT_STATUS_AUDIT.json` keeps the old audit point of 15 November at 08:32 UTC and the hash of the report
before R2; the historical audit hash is not modified to create a PASS.

## 1. Main results and scope

- R2 enables `ENABLE_PINGPONG=1` by default: A/B each have two 512 B SRAM banks;
  COMPUTE of the current chunk overlaps READ_A/READ_B of the next chunk.
  `ENABLE_PINGPONG=0` keeps the sequential R1 schedule. C is still 256 B; the total R2 scratchpad is 2,304 B.
- RTL, HAL and CVA6/Cheshire firmware were rerun on 15 November; the CPU suite has 223 boots,
  200 networks, 400 GEMM and 2,300 tensor comparisons per normal/`-O` mode, no skips.
  MNIST subset of 100 images/model: MLP 99/100, CNN 97/100; the full 10,000 test images have not been evaluated.
- **VCU118 (`xcvu9p-flga2104-2L-e`, 100 MHz):**
  - Wrapper R2 OOC: WNS **+{ooc['setup_slack_ns']:.3f} ns**, hold **+{ooc['hold_slack_ns']:.3f} ns**,
    DRC 0, {ooc['ff']:,} FF, {ooc['dsp']} DSP, {ooc['ramb36']} RAMB36E2
    (`lut_cells_by_prefix={ooc['lut_cells_by_prefix']}`).
  - Full Cheshire/CVA6 SoC R2 candidate `{FPGA}` on 16 November:
    `PASS_CONSTRAINED_TIMING`, setup **+{acceptance['setup_wns_ns']:.3f} ns**,
    hold **+{acceptance['hold_whs_ns']:.3f} ns**, DRC/blackbox 0; CPU gate bound to the exact checkpoint
    (`requires_full_soc_validation=False`). No bitstream exported or VCU118 board run yet.
- **ZedBoard (`xc7z020clg484-1`, Zynq-7020 PS + PL, 100 MHz — updated 18 November):**
  - The unpipelined baseline RTL (`reports/zedboard_feasibility`) only reached 33.3 MHz (+3.401 ns; failing by −12.075 ns at 100 MHz and −0.213 ns at 40 MHz because of the ~25 ns CSR check chain and the 64-bit address multiplier).
  - The microarchitecture-optimized branch [`fpga/zedboard`](fpga/zedboard/README.md) (3-stage CSR pipeline, removal of the 7 address-multiplier DSPs in the controller, replication of the control registers per PE row, BRAM/MAC pipelining, LUTRAM gasket, registered AXI4-Lite bridge and the hardware cycle counter at `+0x2000`):
    - Wrapper OOC 100 MHz: setup **+{zb_ooc['setup_slack_ns']:.3f} ns**, hold **+{zb_ooc['hold_slack_ns']:.3f} ns**, {zb_ooc['slice_luts']:,} LUT, {zb_ooc['ff']:,} FF, {zb_ooc['dsp']} DSP48E1, {zb_ooc['ramb36']} RAMB36E1, DRC 0.
    - Full PS + PL SoC 100 MHz (`M_AXI_GP0` + 64-bit `S_AXI_HP0` + `IRQ_F2P[0]` + 8 LEDs): setup **+{zb_soc['setup_wns_ns']:.3f} ns**, hold **+{zb_soc['hold_whs_ns']:.3f} ns**, TNS 0, DRC 0; uses **{zb_soc['slice_luts']:,} LUT ({zb_soc['slice_luts_pct']:.2f}%)**, **{zb_soc['slice_registers']:,} FF ({zb_soc['slice_registers_pct']:.2f}%)**, **{zb_soc['ramb36e1']} RAMB36E1 ({zb_soc['ramb36e1_pct']:.2f}%)**, **{zb_soc['dsp48e1']} DSP48E1 ({zb_soc['dsp48e1_pct']:.2f}%)**.
    - The Bitstream (`zedboard_soc_wrapper.bit`), Vitis Hardware Platform (`zedboard_soc_wrapper.xsa`) and Bare-Metal ARM Cortex-A9 Firmware (`zedboard_npu_mnist.elf`) have been exported and pass all P4/SVA tests, the subsystem TB and bit-exact parity on 100 MNIST images. Awaiting a physical ZedBoard connection to record actual JTAG/UART run logs.
- **ASIC Nangate45 R2 (100 MHz):** synthesis **{syn['cell_count']:,} cells**, cell area **{syn['cell_area_um2']:.3f} µm²**;
  after P&R **{rows['ASIC_physical']['reported_cell_area_um2']:.0f} µm²**, {rows['ASIC_physical']['antenna_diodes']['total']} antenna diodes,
  0 router violations, full-chip FreePDK45 DRC 0 markers.
  SPEF OpenRCX typical setup **+{tt['setup_wns_ns']:.9f} ns**, hold **+{tt['hold_wns_ns']:.9f} ns**.
  EQY/PDR **{proof['passed_partition_count']}/{proof['partition_count']} partitions PASS**;
  the proof is an HDL undef-aware refinement after async2sync, without initial/reset or physical ECO/DFT qualification.

## 2. Contract and CPU/NPU partitioning

Signed INT8 × INT8 → raw INT32; zero-point 0; 8×8 output-stationary array;
K_TILE=64; M≤1,024, N≤256, K≤4,096; action cap≤65,536.
`T=ceil(M/8)*ceil(N/8)`, `Q=ceil(K/64)`, `S=T*(3Q+2)`.
Ping-pong keeps the action count and DDR layout; it only changes the execution schedule and the internal banks.
Each operand chunk still transfers 512 B; each C tile 256 B.
The CPU does packing/im2col, bias, requantization, ReLU, pooling and argmax.
ABI 1.0 has 25 CSRs; 64-bit DMA, fixed ID 0, INCR≤16 beats, not crossing 4 KiB.
- On **Cheshire/CVA6**: CSR `0x03010000`, supervisor `0x03011000`; DMA uncached `[0x80400000,0x80800000)`; PLIC source 58, hart 0-M context 0.
- On **ZedBoard Zynq-7020**: CSR `0x43C00000`, supervisor `0x43C01000`, extension/perf-counter `0x43C02000` (`OPT_A_BROADCAST` + 100 MHz cycle counter); 16 MiB Non-Cacheable DMA `[0x10000000,0x11000000)` through `S_AXI_HP0`; interrupt `IRQ_F2P[0]` (GIC ID 61).
See the [current specification](doc/spec.md) and the [ZedBoard guide](fpga/zedboard/README.md).

## 3. R2 CPU/NPU benchmark and ZedBoard implementation comparison

The [benchmark with fences at phase boundaries](reports/benchmark_20261111/README.md), run on 15 November,
measures `mcycle` in the CVA6/Cheshire simulation under a 100 MHz assumption. The CPU is a scalar C loop at `-O2`.
The “NPU hw” phase on CVA6 includes HAL submit, MMIO, NPU, PLIC, WFI and ISR return; on the ZedBoard subsystem (`+0x2000`), the PL hardware directly counts the pure `START → DONE`, `COMPUTE`, `DMA` and `Ping-Pong Overlap` cycles.

| Metric | Result |
| --- | --- |
| HAL submit → ISR phase speedup across the GEMMs (CVA6 R2) | 0.93–68.59× |
| Best MAC/cycle over the CVA6 measurement range | 6.51/64 ≈ 10.2% |
| MLP image 0, base / fast e2e (CVA6 R2) | 1.62× / 3.20× |
| CNN image 0, base / fast e2e (CVA6 R2) | 1.00× / 3.40× |
| R2 NPU phase improvement over R1 with multiple K chunks | About 5–14%; single-chunk unchanged |
| Maximum frequency increase on ZedBoard `xc7z020clg484-1` | **33.3 MHz → 100.0 MHz (3.0×)**; full-SoC WNS **+{zb_soc['setup_wns_ns']:.3f} ns** |

The CVA6 network figures apply to image 0 of the benchmark, not the median of 100 images or a physical board measurement.
The unfenced results from before 15 November are kept as superseded and are not used as the current baseline.

## 4. ASIC PVT and open gates

The three Liberty files use the same TT route RC; no multi-RC/multi-mode sign-off yet.

| PVT | V | °C | Setup WNS ns | Hold WNS ns | Conclusion |
| --- | ---: | ---: | ---: | ---: | --- |
{pvt_rows}

Physical-stage timing before OpenRCX has negative hold; the conclusion that typical is met relies on
`postroute_timing.json` with SPEF, and pre-extraction figures are not used in place of extracted ones.
Nangate45/FreePDK45 is an educational baseline; memory is standard-cell, not yet SRAM macros.
Cell area is not the die area or a silicon measurement.
The `memory_implementation` field in the synthesis record still states the 1,280 B of R1;
the R2 capacity according to the RTL is 2,304 B. The execution record is kept unchanged and the metadata difference is stated explicitly.

Open gates: connect a ZedBoard and run `program_zedboard.tcl` to collect actual JTAG/UART logs; bitstream/boot on VCU118; DDR commit/retirement and physical recovery;
reset/CDC/RDC review; close ASIC slow setup and fast hold; foundry PDK/SRAM, DRC/LVS/IR/EM sign-off,
DFT/ATPG and workload power; post-processing in the core; the full 10,000-image MNIST test set.

## 5. Execution records and UTC times

The date in a directory name is a milestone, not the run date. Each row keeps the original timestamps.
PASS only applies to the scope in the record. Suites sharing a corpus are not added up into a count of independent tests.

| Record | Recorded status | started_utc | finished_utc | Source |
| --- | --- | --- | --- | --- |
{record_rows}

## 6. Using the documentation

[Report index](reports/README.md), [project report set](reports/do_an_npu/README.md),
[ZedBoard 100 MHz implementation](fpga/zedboard/README.md),
[architecture and flow](reports/architecture/ARCHITECTURE_AND_FLOW.md),
[design process](reports/PROJECT_ENGINEERING_REPORT.md).
The P0–P3 HAS/MAS, reference models, R1 and the archives keep their historical contracts/milestones;
their sequential timing models are not to be treated as the measured R2 schedule.
The IP package `ip_package/npu_v1.0/rtl/core` keeps the canonical R2; the `fpga/zedboard/rtl` branch contains the deeply optimized version for Zynq-7020 at 100 MHz.
`--check` confirms freshness/hashes; it must not be counted as a new simulation/P&R run.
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
    block='''## Real-data MNIST demo — updated 19 November 2026

For each digit 0–9 the first image in the available subset is taken, without filtering by prediction or speed.
MLP/CNN run 3 fresh boots/mode/image: 120 inference boots, plus 24 boots for 4 GEMMs.
CPU and NPU match the golden bit for bit. These are CVA6/Cheshire RTL cycles at the model clock of
100 MHz, not a board measurement. The CPU uses scalar C with GCC `-O2`; weights are preloaded;
dynamic packing, DMA, polling, unpack and the CPU operators are included in the whole-network time.

| Model | Whole-network speedup range (median of 3 runs) | Accuracy on 10 images |
|---|---:|---:|
'''+ '\n'.join(network_lines)+'''

The 10-image accuracy and the 100 images/model result in section 1 are two different evaluation sets.
An arithmetic PASS does not mean the prediction always matches the label. Small FC layers can be slower on the NPU.
10 app tests, 2 fake image/weight tests (including a checksum update), an audit that does not load the answers
and a weight-dependency check have PASSED.
See the [real-data report](reports/benchmark_real_mnist/README.md),
[per-image results]('''+REAL_RUN+'''/RESULTS.md) and [how to run](demos/README.md).
The 15 November benchmark in section 3 keeps the HAL submit→ISR scope and separate base/fast;
it is not combined with the app's polling measurement to infer the R1/R2 speedup.

'''
    report=report.replace('## 4. ASIC PVT',block+'## 4. ASIC PVT',1)
    folder=ROOT/'reports/benchmark_real_mnist'
    folder.mkdir(exist_ok=True)
    details=block.replace('reports/benchmark_real_mnist/README.md','README.md').replace(']('+REAL_RUN,'](../../'+REAL_RUN).replace('](demos/README.md)','](../../demos/README.md)')
    details=details.replace('in section 1','in the project status report').replace('The 15 November benchmark in section 3','The historical 15 November benchmark')
    details=details.replace('See the [real-data report](README.md),\n','See ')
    details=details.replace('## Real-data MNIST demo','# Real-data MNIST demo',1)
    details+='''\n## GEMM from real activations and weights

The operands are taken from the digit 0 image in the demo set; the CNN uses the im2col/activation
computed by the golden model from the same image. Each row is the median of 3 runs/mode.

| Layer | M × N × K | CPU cycles | CPU+NPU cycles | Speedup |
|---|---|---:|---:|---:|
'''
    for r in gemm['cases']:
        details+=f'| {r["name"]} | {r["m"]} × {r["n"]} × {r["k"]} | {r["cpu_cycles"]:,} | {r["npu_cycles"]:,} | {r["speedup"]:.3f}× |\n'
    details+='''
Speedup = CPU cycles / CPU+NPU cycles; below 1 means the NPU is slower than the CPU.
The NPU+driver phase includes HAL/CSR, DMA, compute and polling, not pure compute.
Min/max and every individual measurement are stored in the JSON. 1 ms corresponds to 100,000 cycles at 100 MHz.

## Data sources and evidence

INT8 images/models from `p3/04_trained_workloads/artifacts`, models trained on
60,000 MNIST images, calibration only uses training data. The provenance records the URL, dataset SHA256
and the original test image indices. No retraining or random image generation was done for this table.
The checker regenerates all four operand pairs from the original images/models; a self-corrected checksum is not enough to pass.
The audit runs without loading the golden into the firmware, deliberately corrupts the golden, replaces the NPU weights
and rejects unverified simulators. Every tensor/logit must match the independent golden.

'''
    for label,path in [('Network results',RECORDS['real_MNIST_networks']),('GEMM results',RECORDS['real_MNIST_GEMM']),('App verification',RECORDS['MNIST_app']),('Independent audit',RECORDS['MNIST_independent_audit']),('Two anti-fake-data tests',RECORDS['real_data_negative_tests'])]:
        details+=f'- [{label}](../../{path})\n'
    details+='\n[Record list and SHA256](../DOCUMENTATION_SOURCES.json). Directory dates are UTC; the run crossed midnight of 18–19 November in Asia/Bangkok.\n'
    (folder/'README.md').write_text(details,encoding='utf-8')
    (ROOT/'PROJECT_STATUS_REPORT.md').write_text(report, encoding='utf-8')
    print('Rendered PROJECT_STATUS_REPORT.md and reports/DOCUMENTATION_SOURCES.json')


if __name__ == '__main__':
    main()
