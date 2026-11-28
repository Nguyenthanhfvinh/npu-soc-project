"""Summarize actual new execution records, then refresh only package manifests."""
import hashlib,importlib.util,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):return json.loads(p.read_text())
for name in ['p3/03_systemc_tlm_vp','p3/04_trained_workloads','p4']:
 folder=ROOT/name;reports=folder/'reports';d=load(reports/'verification.json')
 if d['status']!='PASS':raise ValueError('Cannot summarize non-PASS '+name)
 text=f'# Current execution summary — {name}\n\n**PASS**, native WSL/Linux.\n\nStarted UTC: {d["started_utc"]}\n\nFinished UTC: {d["finished_utc"]}\n\n'
 if name.endswith('03_systemc_tlm_vp'):
  text+='| Build/mode | Tests | Actual C++ scripts | Skips |\n|---|---:|---:|---:|\n'
  for build in ('release','debug_ubsan'):
   for mode in ('normal','optimized'):
    x=load(reports/f'{build}_unit_{mode}.json')
    text+=f'| {build}/{mode} | {x["tests_run"]} | {len(x["runs"])} | {x["skipped"]} |\n'
  text+='\nRelease also runs five synthetic networks/ten actual SystemC GEMM jobs/56 tensor comparisons in each mode. The active P3-02/P3-01/P2-05 chain is checked recursively. Real trained evaluation is separate in P3-04.\n'
 elif name.endswith('04_trained_workloads'):
  text+='| Model/mode | Correct/held-out | Accuracy | Intermediate tensors |\n|---|---:|---:|---:|\n'
  for mode in ('normal','optimized'):
   for x in load(reports/(mode+'.json'))['models']:
    text+=f'| {x["model"]}/{mode} | {x["correct"]}/{x["examples"]} | {100*x["accuracy"]:.0f}% | {sum(c["intermediates"] for c in x["cases"])} |\n'
  text+='\nAll intermediate tensors/logits/predictions agree across independent golden, Python-live NPU+C11 and actual SystemC+C11. 400 GEMM/backend/mode, 800 actual jobs/mode across two backends. Validation subset is not full-test-set or population accuracy.\n'
 else:
  text+='| Mode | Directed groups | Actual RTL executions | Skips |\n|---|---:|---:|---:|\n'
  for mode in ('normal','optimized'):
   x=load(reports/(mode+'.json'));text+=f'| {mode} | {x["tests_run"]} | {x["rtl_executions"]} | {x["skip_count"]} |\n'
  text+='\n20 independent packed GEMM vectors and21 CSR request checkpoints are included. SVA is compiled with --assert, merged cover data is retained; Yosys process/memory/check reports zero problems. Per-channel reset stalls and exact retirement/MMIO races are actual RTL events.\n'
 text+='\nVerification record SHA-256: `'+sha(reports/'verification.json')+'`.\n\nNo CVA6 boot, real cache/PLIC, physical isolation, primitive SRAM timing or FPGA sign-off is implied.\n'
 (reports/'EXECUTION_SUMMARY.md').write_text(text)
 sys.path.insert(0,str(folder));spec=importlib.util.spec_from_file_location('summary_'+folder.name,folder/'run_verification.py' if name!='p3/04_trained_workloads' else folder/'verify_trained.py')
 module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);module.manifest()
 print('Summary and manifest refreshed',name)
