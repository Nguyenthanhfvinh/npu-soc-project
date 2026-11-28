"""Reproducible real-MNIST CPU/NPU experiment; run under WSL, check on either OS."""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import statistics
import sys
import shutil
from concurrent.futures import ThreadPoolExecutor

from model import HERE, ROOT, TRAINED, Models, matrix
from rtl_backend import execute, validate_result, sha, source_hashes
from simulator_binding import verified_simulator


def save(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')


def stats(values):
    return dict(median=statistics.median(values), minimum=min(values), maximum=max(values))


def check(path):
    record=json.loads(path.read_text(encoding='utf-8'))
    assert record['status']=='PASS'
    assert record['sources']==source_hashes(), 'Stale source evidence'
    models=Models()
    for row in record['networks']:
        pixels,index=models.sample(row['digit'],0)
        assert index==row['subset_index']
        runs=[validate_result(path.parent/p) for p in row['runs']]
        assert len(runs)==record['repetitions']
        assert all(r['pixels']==pixels and r['model']==row['model'] for r in runs)
        for mode in ('cpu','npu'):
            assert row[mode]==stats([r['executions'][mode]['cycles'] for r in runs])
        assert row['speedup']==row['cpu']['median']/row['npu']['median']
    gemm=json.loads((path.parent/'gemm/results.json').read_text())
    assert gemm['status']=='PASS' and len(gemm['cases'])==4
    for name,digest in record['gemm_artifacts'].items():
        assert sha(path.parent/'gemm'/name)==digest, 'GEMM artifact drift: '+name
    assert sha(path.parent/'gemm/results.json')==record['gemm_results_sha256']
    for case in gemm['cases']:
        assert case['dataset']=='trained_mnist'
        for mode in ('cpu','npu'):
            assert case['statistics'][mode]==stats([r['cycles'] for r in case['samples'][mode]])
        assert case['speedup']==case['cpu_cycles']/case['npu_cycles']
    spec=importlib.util.spec_from_file_location('gemm_check',ROOT/'demos/npu_speedup/check_results.py')
    validator=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(validator)
    validator.check(path.parent/'gemm')
    print('PASS: real-MNIST network and GEMM evidence, hashes, tensors and speedup arithmetic')
    return record


def run(out, repetitions, digits, jobs=4):
    simulator,manifest,_=verified_simulator()
    out.mkdir(parents=True,exist_ok=False)
    models=Models()
    record=dict(status='RUNNING',started_utc=datetime.now(timezone.utc).isoformat(),
                scope='Actual CVA6/Cheshire + R2 NPU RTL; modeled 100 MHz; not board timing',
                baseline='Scalar C GCC -O2; fresh boot; static weights preloaded; dynamic packing and CPU postprocessing included',
                repetitions=repetitions,sources=source_hashes(),provenance=models.provenance,
                selection='First available subset image per digit, no filtering by prediction or speedup',
                networks=[])
    save(out/'summary.json',record)
    def measure(task):
        digit,model,repeat=task
        pixels,_=models.sample(digit,0)
        folder=out/f'{model}_digit{digit}_repeat{repeat}'
        result=execute(dict(model=model,pixels=pixels),folder)
        validate_result(folder/'result.json')
        print(f'PASS {model} digit={digit} repeat={repeat}: {result["speedup"]:.3f}x',flush=True)
    tasks=[(d,m,r) for d in digits for m in ('mlp','cnn') for r in range(repetitions)]
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        for _ in pool.map(measure,tasks):
            pass
    for digit in digits:
        pixels,index=models.sample(digit,0)
        for model in ('mlp','cnn'):
            paths=[]
            for repeat in range(repetitions):
                folder=out/f'{model}_digit{digit}_repeat{repeat}'
                paths.append(str((folder/'result.json').relative_to(out)))
            runs=[json.loads((out/p).read_text(encoding='utf-8')) for p in paths]
            row=dict(model=model,digit=digit,subset_index=index,
                     original_test_index=models.provenance['validation_indices'][index],runs=paths,
                     prediction=runs[0]['executions']['npu']['prediction'])
            for mode in ('cpu','npu'):
                row[mode]=stats([r['executions'][mode]['cycles'] for r in runs])
            row['speedup']=row['cpu']['median']/row['npu']['median']
            record['networks'].append(row)
            save(out/'summary.json',record)
    # Four real layer operands, derived from the first selected image.
    pixels,index=models.sample(digits[0],0)
    cases=[]
    for model in ('mlp','cnn'):
        _,traces=models.infer(pixels,model)
        p=models.parameters[model]
        if model=='mlp':
            pairs=[('mlp_fc1',[pixels],matrix(p['weights1'])),
                   ('mlp_fc2',matrix(traces['fc2.input']),matrix(p['weights2']))]
        else:
            pairs=[('cnn_conv',matrix(traces['im2col']),matrix(traces['conv.weights_b'])),
                   ('cnn_fc',[traces['flatten']['data']],matrix(p['fc_weights']))]
        for name,a,b in pairs:
            cases.append((name,len(a),len(b[0]),len(b),a,b))
    spec=importlib.util.spec_from_file_location('gemm_benchmark',ROOT/'demos/npu_speedup/run_benchmark.py')
    bench=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bench)
    bench.run(out/'gemm',simulator,repetitions,cases)
    gemm=json.loads((out/'gemm/results.json').read_text())
    record.update(status='PASS',finished_utc=datetime.now(timezone.utc).isoformat(),
                  gemm_source=dict(subset_index=index,digit=digits[0]),
                  gemm_artifacts=gemm['artifacts_sha256'],gemm_results_sha256=sha(out/'gemm/results.json'))
    save(out/'summary.json',record)
    check(out/'summary.json')
    lines=['# Real MNIST: CPU CVA6 / CPU + NPU R2','',record['scope'],record['baseline'],
           '',f'{repetitions} fresh boots per mode; median cycles, min/max stored in summary.json.',
           'Speedup = CPU / CPU+NPU. Weight packing is offline. No accuracy/speedup filtering.',
           '', '| Model | Digit | Prediction | CPU median | NPU median | Speedup |',
           '|---|---:|---:|---:|---:|---:|']
    for row in record['networks']:
        lines.append(f'| {row["model"]} | {row["digit"]} | {row["prediction"]} | {row["cpu"]["median"]:,.0f} | {row["npu"]["median"]:,.0f} | {row["speedup"]:.3f}x |')
    lines+=['','## GEMM using real activations and trained weights','',
            '| Layer | M x N x K | CPU median | NPU median | Speedup |','|---|---|---:|---:|---:|']
    for row in gemm['cases']:
        lines.append(f'| {row["name"]} | {row["m"]} x {row["n"]} x {row["k"]} | {row["cpu_cycles"]:,.0f} | {row["npu_cycles"]:,.0f} | {row["speedup"]:.3f}x |')
    (out/'RESULTS.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    if 7 in digits:
        for model in ('mlp','cnn'):
            target=HERE/'runs'/('validation_'+model)
            if target.exists():
                archive=HERE/'runs_history'
                archive.mkdir(exist_ok=True)
                target.rename(archive/(target.name+'_'+datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S_%f')))
            shutil.copytree(out/f'{model}_digit7_repeat0',target)
    (HERE/'LATEST_BENCHMARK.txt').write_text(str(out.relative_to(HERE))+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',type=Path)
    parser.add_argument('--out',type=Path)
    parser.add_argument('--repetitions',type=int,default=3)
    parser.add_argument('--jobs',type=int,default=4)
    parser.add_argument('--digits',type=int,nargs='+',default=list(range(10)))
    args=parser.parse_args()
    if args.check:
        check(args.check)
    else:
        if args.jobs<1 or args.repetitions<1 or len(set(args.digits))!=len(args.digits) or any(d not in range(10) for d in args.digits):
            parser.error('Use positive repetitions and unique digits 0..9')
        run((args.out or HERE/'benchmarks'/datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')).resolve(),args.repetitions,args.digits,args.jobs)
