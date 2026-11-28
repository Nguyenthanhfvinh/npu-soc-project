"""Approved synthetic/LCG32 profile; fixed coefficients, never runtime calibration."""
from tensor_io import tensor

PROFILE = {'version': 'P3-02-V0-R0', 'status': 'user-approved software profile',
           'approval': 'reviewed profile and synthetic + P3-01 LCG32 selected by user on 2026-10-18',
           'provenance': 'synthetic functional fixtures; no trained model/accuracy claim',
           'zero_point': 0, 'weight_range': [-127, 127], 'activation_range': [-128, 127],
           'bias_abs_max': 1 << 30, 'rounding': 'half_away_from_zero', 'scale_mode': 'per_tensor',
           'logits': 'biased_int32_no_requant', 'argmax_tie': 'lowest_index',
           'prng': {'name': 'LCG32', 'multiplier': 1664525, 'increment': 1013904223,
                    'modulus_bits': 32, 'output': 'updated_state >> 24'},
           'pixel_adapter': 'validate uint8 then shift right 1; INT8 artifact input is not converted again'}


def stream(seed, count):
    if type(seed) is not int or not 0 <= seed < 1 << 32 or type(count) is not int or count < 0:
        raise ValueError('invalid LCG seed/count')
    state, data = seed, []
    for _ in range(count):
        state = (1664525 * state + 1013904223) & 0xffffffff
        data.append(state >> 24)
    return data


def params():
    def weight(shape, seed):
        count = 1
        for d in shape:
            count *= d
        return tensor(shape, [v % 41 - 20 for v in stream(seed, count)])

    def bias(count, seed):
        return tensor([count], [v - 128 for v in stream(seed, count)], 'i32')

    return {
        'mlp': {'weights1': weight([784, 100], 0x30200001), 'bias1': bias(100, 0x30200002),
                'weights2': weight([100, 10], 0x30200003), 'bias2': bias(10, 0x30200004),
                'requant1': {'M0': 1 << 30, 'S': 39},
                'scales': {name: {'num': value, 'den': 1} for name, value in
                           [('input', 1), ('weight_hidden', 1), ('hidden_output', 512), ('weight_final', 1), ('logits', 512)]},
                'seeds': {'weights1': 0x30200001, 'bias1': 0x30200002, 'weights2': 0x30200003, 'bias2': 0x30200004}},
        'cnn': {'conv_weights': weight([8, 3, 3, 1], 0x30210001), 'conv_bias': bias(8, 0x30210002),
                'fc_weights': weight([1352, 10], 0x30210003), 'fc_bias': bias(10, 0x30210004),
                'requant_conv': {'M0': 1 << 30, 'S': 37},
                'scales': {name: {'num': value, 'den': 1} for name, value in
                           [('input', 1), ('weight_hidden', 1), ('hidden_output', 128), ('weight_final', 1), ('logits', 128)]},
                'seeds': {'conv_weights': 0x30210001, 'conv_bias': 0x30210002, 'fc_weights': 0x30210003, 'fc_bias': 0x30210004}},
    }


def inputs():
    # Same stream: batch1 is the first row of batch13, but batch13 rows differ.
    return {'mlp_b1': {'model': 'mlp', 'seed': 0x30220001,
                       'input': tensor([1, 784], [v >> 1 for v in stream(0x30220001, 784)])},
            'mlp_b13': {'model': 'mlp', 'seed': 0x30220001,
                        'input': tensor([13, 784], [v >> 1 for v in stream(0x30220001, 13 * 784)])},
            'cnn_b1': {'model': 'cnn', 'seed': 0x30220002,
                       'input': tensor([1, 28, 28, 1], [v >> 1 for v in stream(0x30220002, 784)])}}
