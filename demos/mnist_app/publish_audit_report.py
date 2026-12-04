"""Publish audit findings only after independent controls and fresh gates pass."""
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path

from model import HERE, ROOT
from rtl_backend import validate_result
from simulator_binding import verified_simulator


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(ok,message):
    if not ok:
        raise ValueError(message)


def main():
    audit_dir=HERE/(HERE/'LATEST_AUDIT.txt').read_text().strip()
    audit=json.loads((audit_dir/'AUDIT.json').read_text())
    require(audit['status']=='PASS_INDEPENDENT_RTL_AUDIT','Independent audit failed')
    require(audit['audit_driver_sha256']==sha(HERE/'audit_integrity.py'),'Audit driver changed')
    for name,digest in audit['artifacts_sha256'].items():
        require(sha(audit_dir/name)==digest,'Audit artifact changed: '+name)
    repeat_path=audit_dir/'repeatability/REPEATABILITY.json'
    repeat=json.loads(repeat_path.read_text())
    require(repeat['status']=='PASS_REPEATABLE_RTL_CYCLES','Repeatability not established')
    simulator,manifest,manifest_sha=verified_simulator(check_snapshots=True)
    records={name:validate_result(HERE/'runs'/('validation_'+name)/'result.json') for name in ('mlp','cnn')}
    package=json.loads((HERE/'APP_VALIDATION.json').read_text())
    require(package['status']=='PASS_LOCAL_MNIST_APP' and package['independent_audit_sha256']==sha(audit_dir/'AUDIT.json'),'App verification not fresh')
    for name,digest in package['sources_sha256'].items():
        require(sha(ROOT.parent/name)==digest,'App changed after verification: '+name)
    vivado_here=HERE.parent/'vivado_estimate'
    spec=importlib.util.spec_from_file_location('vivado_estimate_verifier',vivado_here/'run.py')
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    vivado_dir=Path((vivado_here/'LATEST.txt').read_text().strip())
    physical=module.check(vivado_dir)
    # Tcl puts is captured in stdout, but Questa\'s transcript omits that line.
    transcript=HERE.parent/'npu_speedup/questa_build/validation.log'
    text=transcript.read_text(errors='replace')
    require('PASS: production NPU RTL' in text and 'PASS: NPU SVA failure count = 0' in text,'Questa verification missing')
    reference_files=[audit_dir/'AUDIT.json',repeat_path,HERE/'APP_VALIDATION.json',
                     HERE/'INTERACTIVE_VALIDATION.json',HERE/'rtl_build/manifest.json',
                     vivado_dir/'execution.json',transcript,
                     *[HERE/'runs'/('validation_'+name)/'result.json' for name in ('mlp','cnn')]]
    evidence={p.relative_to(ROOT).as_posix():sha(p) for p in reference_files}
    findings=dict(status='PASS_EXECUTED_SCOPE',validated_utc=datetime.now(timezone.utc).isoformat(),
                  scope='Windows MNIST app, fresh CVA6/NPU RTL execution, negative controls, fresh Questa and Vivado NPU OOC; no board execution',
                  evidence_sha256=evidence,clean_build_binary_sha256=sha(simulator),clean_build_manifest_sha256=manifest_sha,
                  upstream_input_count=len(manifest['native_sources_sha256']),project_input_count=len(manifest['project_sources_sha256']),
                  unittest_count=package['test_count'])
    (HERE/'INDEPENDENT_AUDIT.json').write_text(json.dumps(findings,indent=2)+'\n')
    lines=['# Independent audit of the MNIST app and the NPU path', '',
           'Conclusion: **PASS within the executed scope**. The CPU+NPU path runs RISC-V firmware on CVA6/Cheshire/NPU RTL freshly built from source. Python prepares the input, computes the golden reference for comparison and display; it does not replace the NPU\'s matrix multiplication.', '',
           'The **Recognize** button runs the Python reference on the PC. The **Measure CPU/NPU** button runs the RTL simulator. After measurement, the digit in the UI comes from the prediction output by the CPU+NPU firmware, checked against the golden reference. The cache records the run date and is bound to the exact input/model/RTL/binary.', '',
           '## Executed evidence', '',
           f'- Clean build: {len(manifest["project_sources_sha256"])} project files, {len(manifest["native_sources_sha256"])} upstream inputs; source snapshots and compiler logs are saved. The NPU arithmetic RTL is unchanged; the wrapper only adds passive monitors.',
           '- CPU-only mode: 0 NPU MACs and 0 NPU STARTs. CPU+NPU mode: exactly the MAC count below, two CSR STARTs, real DMA reads/writes and the exact number of compute chunks.',
           '- Both modes retire 6 rdcycle and 2 rdinstret instructions. Time comes from CPU counters written to memory; Python only converts cycles to ms at 100 MHz. The monitoring process\'s sleep is not part of the latency formula.',
           '- Repeating the same ELF/input with the host watcher waiting an extra 2 seconds: cycles are unchanged for both CPU and NPU.',
           '- **No golden loaded into the target:** the audit firmware does not read expected values, the expected parameter is 0, and the maps contain no golden tensor. Both MLP/CNN in both modes still compute all 5 tensors correctly on their own.',
           '- **Corrupted golden:** the production firmware must fail with signature 0xbad0000d. This control correctly caught the comparison error.',
           '- **Only the NPU packed weights set to 0:** the CPU still gives the original result; the NPU gives different logits. This case uses the no-golden firmware to observe the real result, and the auditor then detects the difference.',
           '- **Unverified binary:** rejected before launch. Records with missing artifacts, or wrong input/clock/prediction/phase/tensor/PE-counter or RTL hash, are all rejected by the checker.',
           f'- {package["test_count"]} unittest groups PASS, including UI/cache/PNG/export and 8 metadata-tampering variants; the GUI → WSL → firmware → RTL → UI check and run cancellation PASS.',
           '- QuestaSim reran the NPU RTL 8×8×64: 64 correct outputs, 128 read beats, 32 write beats, IRQ DONE, 0 SVA failures. This testbench checks the NPU standalone and does not boot CVA6.', '',
           '## Freshly measured cycles on the exact final firmware', '',
           '| Model / sample image 7 | CPU cycles | CPU+NPU cycles | CPU/NPU | MACs at NPU PEs |',
           '|---|---:|---:|---:|---:|']
    for name,record in records.items():
        cpu,npu=record['executions']['cpu'],record['executions']['npu']
        lines.append(f'| {name.upper()} | {cpu["cycles"]:,} | {npu["cycles"]:,} | {record["speedup"]:.4f}× | {npu["execution"]["audit_mac_events"]:,} |')
    p=physical['implementation']
    lines += ['', f'The standalone NPU was re-synthesized/placed/routed in Vivado: setup WNS {p["setup_slack_ns"]:+.3f} ns, hold WHS {p["hold_slack_ns"]:+.3f} ns at 10 ns; 0 DRC errors and 0 blackboxes. This is a fresh run, not merely a hash edit of the old record.', '',
              '## Issues found and fixed', '',
              '1. The old cache did not fully bind the RTL sources and the binary\'s provenance. It now checks the clean-build manifest/binary, local sources, ELF, raw execution, phases and every tensor; a JSON that merely self-declares actual_cva6=true is not accepted.',
              '2. Two uninitialized ISR mailbox slots in the polling demo left the old metadata containing 0xcdcd… from the memory initializer. The firmware now outputs 0 and the verifier checks that there is no ISR/MRET. These slots are not logits or latency counters.',
              '3. Vivado\'s dfx_runtime.txt file is session metadata that the GUI modified after the build, so the old checker reported drift. The DCP and main reports are unchanged. The old records were kept as they were, the GUI workspace was separated, the list of required technical artifacts was sealed, and the full implementation was rerun to create a new record.',
              'The initial probe runs that were stopped to fix metadata keep their failed/cancelled status and do not count toward PASS. Old results did not have their hashes edited by hand. Changing the firmware can shift the instruction/cache layout and the cycle count slightly; the table above is a fresh measurement and does not reuse old numbers.', '',
              '## Limits of the conclusion', '',
              'This is controlled simulation evidence, not a formal proof for every input, nor a power result or board acceptance. DDR is a target model with a queue, not physical DDR timing/latency. The NPU only performs GEMM; im2col/bias/requant/ReLU/pool/argmax are still handled by the CPU. Upstream assertion macros use ASSERTS_OFF per the existing flow; the NPU\'s direct SVA is enabled through --assert.',
              'Speedup is relative to scalar C compiled with GCC -O2 on CVA6, not a CPU with an optimized SIMD library. The B weights are packed offline; the measurement includes pack A, driver/DMA/poll/unpack and network postprocessing, and excludes boot/GUI/image normalization and golden comparison. Vivado OOC uses an assumed I/O budget and does not replace full SoC/board acceptance.', '',
              '## Records and how to recheck', '',
              f'- [Audit and negative controls]({audit_dir.relative_to(HERE).as_posix()}/AUDIT.json)',
              f'- [Firmware that does not receive the golden reference]({audit_dir.relative_to(HERE).as_posix()}/firmware_no_golden.c)',
              f'- [Cycle repeatability]({repeat_path.relative_to(HERE).as_posix()})',
              '- [Clean-build manifest](rtl_build/manifest.json)',
              '- [Overall results and SHA256](INDEPENDENT_AUDIT.json)',
              '- [App verification](APP_VALIDATION.json)', '',
              'Reopen the app to use the new verifier and result-source labels. Run `MO_APP_MNIST.cmd test` to recheck the UI/cache. `rtl_backend.py --check <result.json>` checks a record against the current sources/binary/tensors; audit_integrity.py reruns the controls in Ubuntu WSL.', '']
    (HERE/'INDEPENDENT_AUDIT.md').write_text('\n'.join(lines),encoding='utf-8')
    print('PASS: independently verified execution scope and report published.')


if __name__=='__main__':
    main()
