"""Trained-model independent network oracle, preserving the P3-02 golden operator graph. Reuses only the approved independent P3-01 GEMM."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '01_golden_model_vectors'))
from golden_reference import gemm
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '02_quantized_mlp_cnn'))
import golden_ops as ops
from tensor_io import tensor, matrix, flatten
from trained_data import validate, validate_input


def evaluate(model, parameters, input_tensor):
    validate(model, parameters)
    validate_input(model, input_tensor)
    traces = {'input': tensor(input_tensor['shape'], input_tensor['data'])}
    p = parameters
    if model == 'mlp':
        if len(input_tensor['shape']) != 2 or input_tensor['shape'][1] != 784:
            raise ValueError('MLP input must be [batch,784]')
        batch = input_tensor['shape'][0]
        raw = gemm(matrix(input_tensor), matrix(p['weights1']))
        traces['fc1.raw'] = tensor([batch, 100], flatten(raw), 'i32')
        biased = ops.bias_add(raw, p['bias1']['data'])
        traces['fc1.biased'] = tensor([batch, 100], flatten(biased), 'i32')
        rounded, quantized = ops.requantize(biased, p['requant1']['M0'], p['requant1']['S'])
        traces['fc1.rounded'] = tensor([batch, 100], flatten(rounded), 'i32')
        traces['fc1.quant'] = tensor([batch, 100], flatten(quantized))
        act = ops.relu(flatten(quantized))
        traces['fc1.relu'] = tensor([batch, 100], act)
        traces['fc2.input'] = tensor([batch, 100], act)
        raw2 = gemm(matrix(traces['fc2.input']), matrix(p['weights2']))
        traces['fc2.raw'] = tensor([batch, 10], flatten(raw2), 'i32')
        logits = ops.bias_add(raw2, p['bias2']['data'])
        traces['fc2.logits'] = tensor([batch, 10], flatten(logits), 'i32')
        traces['argmax'] = tensor([batch], ops.argmax(logits), 'i32')
    elif model == 'cnn':
        if input_tensor['shape'] != [1, 28, 28, 1]:
            raise ValueError('CNN input must be [1,28,28,1]')
        a = ops.im2col(input_tensor['data'], 28, 28, 1)
        b = ops.weights_to_matrix(p['conv_weights']['data'], 8, 3, 3, 1)
        traces['im2col'] = tensor([676, 9], flatten(a))
        traces['conv.weights_b'] = tensor([9, 8], flatten(b))
        raw = gemm(a, b)
        traces['conv.raw'] = tensor([676, 8], flatten(raw), 'i32')
        biased = ops.bias_add(raw, p['conv_bias']['data'])
        traces['conv.biased'] = tensor([676, 8], flatten(biased), 'i32')
        rr, qq = ops.requantize(biased, p['requant_conv']['M0'], p['requant_conv']['S'])
        traces['conv.rounded'] = tensor([676, 8], flatten(rr), 'i32')
        traces['conv.quant'] = tensor([1, 26, 26, 8], flatten(qq))
        act = ops.relu(flatten(qq))
        traces['conv.relu'] = tensor([1, 26, 26, 8], act)
        pool = ops.pool2(act, 26, 26, 8)
        traces['pool'] = tensor([1, 13, 13, 8], pool)
        traces['flatten'] = tensor([1, 1352], list(pool))
        raw2 = gemm([list(pool)], matrix(p['fc_weights']))
        traces['fc.raw'] = tensor([1, 10], flatten(raw2), 'i32')
        logits = ops.bias_add(raw2, p['fc_bias']['data'])
        traces['fc.logits'] = tensor([1, 10], flatten(logits), 'i32')
        traces['argmax'] = tensor([1], ops.argmax(logits), 'i32')
    else:
        raise ValueError('unknown model')
    return traces
