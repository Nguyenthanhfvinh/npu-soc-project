"""Data/profile validation only, shared with readers; no mathematical operators."""
from tensor_io import tensor

SHAPES = {'mlp': {'weights1': [784, 100], 'bias1': [100], 'weights2': [100, 10], 'bias2': [10]},
          'cnn': {'conv_weights': [8, 3, 3, 1], 'conv_bias': [8], 'fc_weights': [1352, 10], 'fc_bias': [10]}}


def validate(model, params):
    if model not in SHAPES or type(params) is not dict:
        raise ValueError('unknown model/parameters')
    coefficient = 'requant1' if model == 'mlp' else 'requant_conv'
    if set(params) != set(SHAPES[model]) | {coefficient, 'seeds', 'scales'}:
        raise ValueError('model parameter keys differ')
    for name, shape in SHAPES[model].items():
        item = params[name]
        if type(item) is not dict or set(item) != {'shape', 'dtype', 'data'}:
            raise ValueError('invalid parameter tensor')
        tensor(item['shape'], item['data'], item['dtype'])
        is_bias = 'bias' in name
        if item['shape'] != shape or item['dtype'] != ('i32' if is_bias else 'i8'):
            raise ValueError('parameter shape/dtype mismatch')
        if any(abs(v) > (1 << 30 if is_bias else 127) for v in item['data']):
            raise ValueError('weight/bias outside network profile')
    coeff = params[coefficient]
    if type(coeff) is not dict or set(coeff) != {'M0', 'S'} or type(coeff['M0']) is not int or type(coeff['S']) is not int:
        raise ValueError('integer coefficient pair required')
    if not (1 << 30 <= coeff['M0'] < 1 << 31 and 31 <= coeff['S'] <= 62):
        raise ValueError('coefficient outside approved range')
    if type(params['seeds']) is not dict or set(params['seeds']) != set(SHAPES[model]):
        raise ValueError('tensor seed table mismatch')
    if any(type(v) is not int or not 0 <= v < 1 << 32 for v in params['seeds'].values()):
        raise ValueError('invalid tensor seed')
    expected_scale_keys = {'input', 'weight_hidden', 'hidden_output', 'weight_final', 'logits'}
    scales = params['scales']
    if type(scales) is not dict or set(scales) != expected_scale_keys:
        raise ValueError('scale metadata required for diagnostics')
    for rational in scales.values():
        if type(rational) is not dict or set(rational) != {'num', 'den'} or any(type(v) is not int or v <= 0 for v in rational.values()):
            raise ValueError('positive rational scales required')
    # Validate scale metadata without floating point; stored M0/S remains authoritative.
    x, w, y = [scales[k] for k in ('input', 'weight_hidden', 'hidden_output')]
    if coeff['M0'] * x['den'] * w['den'] * y['num'] != (1 << coeff['S']) * x['num'] * w['num'] * y['den']:
        raise ValueError('synthetic exact scale ratio disagrees with M0/S')
    wf, logits = scales['weight_final'], scales['logits']
    if logits['num'] * y['den'] * wf['den'] != y['num'] * wf['num'] * logits['den']:
        raise ValueError('logit scale metadata mismatch')


def validate_input(model, value):
    if type(value) is not dict or set(value) != {'shape', 'dtype', 'data'} or value['dtype'] != 'i8':
        raise ValueError('INT8 artifact input required')
    tensor(value['shape'], value['data'], value['dtype'])
    shape = value['shape']
    if model == 'mlp' and (len(shape) != 2 or shape[0] not in (1, 13) or shape[1] != 784):
        raise ValueError('approved MLP shape is batch1/13 x784')
    if model == 'cnn' and shape != [1, 28, 28, 1]:
        raise ValueError('approved CNN shape is [1,28,28,1]')
