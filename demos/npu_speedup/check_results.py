"""Read-only integrity and arithmetic check of actual CPU/NPU measurements."""
import hashlib
import json
from pathlib import Path
import struct
import argparse
import statistics
import sys

HERE=Path(__file__).resolve().parent
OUT=HERE/'results'

def require(ok, message):
    if not ok:
        raise ValueError(message)

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def check(out=OUT):
    OUT=out
    d=json.loads((OUT/'results.json').read_text())
    require(d['status']=='PASS', 'Benchmark not complete')
    require(d['source_sha256']==sha(HERE/'benchmark.c'), 'Firmware source changed')
    require(d['firmware_sha256']==sha(OUT/'benchmark.elf'), 'ELF changed')
    for name, expected in d['artifacts_sha256'].items():
        require(sha(OUT/name)==expected, 'Artifact changed: '+name)
    shapes=[(r['m'],r['n'],r['k']) for r in d['cases']]
    require(shapes in [[(1,8,64),(8,8,64),(13,10,65),(16,16,128),(32,32,128)],[(1,100,784),(1,10,100),(676,8,9),(1,10,1352)]], 'Incomplete cases')
    if shapes[0]==(1,100,784):
        sys.path.insert(0,str(HERE.parent/'mnist_app'))
        from model import Models, matrix
        models=Models()
        image=(OUT/'m1_n100_k784/a.bin').read_bytes()
        candidates=[i for i in range(len(models.labels)) if bytes(models.images[i*784:(i+1)*784])==image]
        require(bool(candidates),'GEMM activation is not an actual stored MNIST image')
        pixels=list(image)
        operands=[]
        for model in ('mlp','cnn'):
            _,traces=models.infer(pixels,model)
            p=models.parameters[model]
            operands.extend([([pixels],matrix(p['weights1'])),(matrix(traces['fc2.input']),matrix(p['weights2']))] if model=='mlp' else
                            [(matrix(traces['im2col']),matrix(traces['conv.weights_b'])),([traces['flatten']['data']],matrix(p['fc_weights']))])
        for row,(a,b) in zip(d['cases'],operands):
            folder=OUT/f'm{row["m"]}_n{row["n"]}_k{row["k"]}'
            for name,values in [('a.bin',a),('b.bin',b)]:
                require((folder/name).read_bytes()==bytes(v&255 for line in values for v in line),'Real MNIST operand binding mismatch: '+name)
        print('PASS: all four GEMM operand pairs match real MNIST and trained weights')
    samples=0
    for row in d['cases']:
        folder=OUT/f'm{row["m"]}_n{row["n"]}_k{row["k"]}'
        golden=(folder/'golden.bin').read_bytes()
        require(len(golden)==row['m']*row['n']*4, 'Golden size')
        for mode, runs in row['samples'].items():
            require(len(runs)==d['repetitions'], 'Missing repetitions')
            for repeat,s in enumerate(runs):
                image=(folder/f'{mode}_{repeat}.json.C.bin').read_bytes()
                magic,total,pack,engine,unpack,retired=struct.unpack_from('<6Q',image,0xf000)
                require(magic==0x4e505542 and total==s['cycles'] and retired==s['retired_instructions'], 'Counter mismatch')
                require((pack,engine,unpack)==(s['packing_cycles'],s['submit_dma_compute_poll_cycles'],s['unpack_cycles']), 'Phase counter mismatch')
                require(image[0x8000:0x8000+len(golden)]==golden, 'Output mismatch')
                require(hashlib.sha256(golden).hexdigest()==s['output_sha256'], 'Golden mismatch')
                e=json.loads((folder/f'{mode}_{repeat}.json').read_text())
                require(e==s['execution'] and e['status']=='PASS' and e['actual_cva6'] and e['actual_cheshire'] and e['assertions_enabled'], 'RTL binding missing')
                require((e['npu_write_beats']>0)==(mode=='npu'), 'Wrong execution mode')
                require(mode!='npu' or total==pack+engine+unpack, 'Phase sum')
                samples+=1
        require(row['cpu_cycles']==statistics.median(s['cycles'] for s in row['samples']['cpu']) and row['npu_cycles']==statistics.median(s['cycles'] for s in row['samples']['npu']), 'Summary mismatch')
        require(abs(row['speedup']-row['cpu_cycles']/row['npu_cycles'])<1e-12, 'Incorrect speedup')
    print(f'PASS: {samples} actual CVA6 executions, {len(shapes)} shapes, exact outputs, phase accounting and artifact hashes.')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--out',type=Path,default=OUT)
    check(parser.parse_args().out)
