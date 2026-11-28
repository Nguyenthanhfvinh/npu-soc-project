"""Python host graph with SystemC GEMM and actual independent CPU C11 operators.

No golden operator is used on the actual path; expected artifacts are read only
by the final comparator. This is a host driver, not a CVA6 firmware/ISS model.
"""
import json
from pathlib import Path
import sys

from vp_client import P302, vp_gemm, require
sys.path.insert(0, str(P302))
from artifact_io import load_case
from cpu_path import CPUPath
from tensor_io import tensor, matrix, flatten, binary, digest


def evaluate(model, parameters, inp, cpu, *, stalled=False, gemm_engine=None):
    if gemm_engine is None:
        gemm_engine = vp_gemm
    p = parameters
    actual = {'input': tensor(inp['shape'], inp['data'])}
    ledger = []
    if model == 'mlp':
        batch = inp['shape'][0]
        first, info = gemm_engine(matrix(inp), matrix(p['weights1']), stalled=stalled)
        ledger.append(dict(info, layer='fc1'))
        actual['fc1.raw'] = tensor([batch, 100], flatten(first), 'i32')
        biased = cpu.bias_add(first, p['bias1']['data'])
        actual['fc1.biased'] = tensor([batch, 100], flatten(biased), 'i32')
        rounded, quantized = cpu.requantize(biased, p['requant1']['M0'], p['requant1']['S'])
        actual['fc1.rounded'] = tensor([batch, 100], flatten(rounded), 'i32')
        actual['fc1.quant'] = tensor([batch, 100], flatten(quantized))
        act = cpu.relu(flatten(quantized))
        actual['fc1.relu'] = tensor([batch, 100], act)
        actual['fc2.input'] = tensor([batch, 100], cpu.copy(act))
        second, info = gemm_engine(matrix(actual['fc2.input']), matrix(p['weights2']), stalled=stalled)
        ledger.append(dict(info, layer='fc2'))
        actual['fc2.raw'] = tensor([batch, 10], flatten(second), 'i32')
        logits = cpu.bias_add(second, p['bias2']['data'])
        actual['fc2.logits'] = tensor([batch, 10], flatten(logits), 'i32')
        actual['argmax'] = tensor([batch], cpu.argmax(logits), 'i32')
    elif model == 'cnn':
        cols = cpu.im2col(inp['data'], 28, 28, 1)
        weights = cpu.weights_to_matrix(p['conv_weights']['data'], 8, 3, 3, 1)
        actual['im2col'] = tensor([676, 9], flatten(cols))
        actual['conv.weights_b'] = tensor([9, 8], flatten(weights))
        first, info = gemm_engine(cols, weights, stalled=stalled)
        ledger.append(dict(info, layer='conv'))
        actual['conv.raw'] = tensor([676, 8], flatten(first), 'i32')
        biased = cpu.bias_add(first, p['conv_bias']['data'])
        actual['conv.biased'] = tensor([676, 8], flatten(biased), 'i32')
        rounded, quantized = cpu.requantize(biased, p['requant_conv']['M0'], p['requant_conv']['S'])
        actual['conv.rounded'] = tensor([676, 8], flatten(rounded), 'i32')
        actual['conv.quant'] = tensor([1, 26, 26, 8], flatten(quantized))
        act = cpu.relu(flatten(quantized))
        actual['conv.relu'] = tensor([1, 26, 26, 8], act)
        pool = cpu.pool2(act, 26, 26, 8)
        actual['pool'] = tensor([1, 13, 13, 8], pool)
        actual['flatten'] = tensor([1, 1352], cpu.copy(pool))
        second, info = gemm_engine(matrix(actual['flatten']), matrix(p['fc_weights']), stalled=stalled)
        ledger.append(dict(info, layer='fc'))
        actual['fc.raw'] = tensor([1, 10], flatten(second), 'i32')
        logits = cpu.bias_add(second, p['fc_bias']['data'])
        actual['fc.logits'] = tensor([1, 10], flatten(logits), 'i32')
        actual['argmax'] = tensor([1], cpu.argmax(logits), 'i32')
    else:
        raise ValueError('Unsupported model')
    return actual, ledger


def run_networks():
    records = []
    with CPUPath() as cpu:
        for case, stalled in [('mlp_b1', False), ('mlp_b13', False), ('cnn_b1', False),
                              ('mlp_b1', True), ('cnn_b1', True)]:
            model, p, inp, expected = load_case(P302/'artifacts', case)
            actual, ledger = evaluate(model, p, inp, cpu, stalled=stalled)
            require(list(actual) == list(expected), 'Tensor names/order mismatch')
            for name in expected:
                require(actual[name] == expected[name], 'Bit-exact VP network mismatch: '+case+'/'+name)
            records.append(dict(id=case, stalled=stalled, status='PASS', intermediate_count=len(actual),
                tensor_sha256={name: digest(binary(item)) for name, item in actual.items()},
                gemm_ledger=ledger, argmax=actual['argmax']['data'], cpu_input_from_actual_previous_layer=True))
        return {'status': 'PASS', 'optimization': sys.flags.optimize, 'runs': records,
                'compiler': cpu.build, 'cpu_calls': dict(cpu.calls), 'physical_signoff': False,
                'trained_accuracy_claim': False}


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    args.out.write_text(json.dumps(run_networks(), indent=2)+'\n', encoding='utf-8')
    print('PASS: 5 SystemC/host-C11 networks, 10 actual SystemC GEMM jobs, 56 intermediate comparisons')
