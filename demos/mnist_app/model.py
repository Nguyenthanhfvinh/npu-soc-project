"""Local trained INT8 models and independent reference inference (stdlib only)."""
from pathlib import Path
import hashlib
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TRAINED = ROOT / 'p3/04_trained_workloads'
sys.path.insert(0, str(TRAINED))
from trained_data import load
from trained_golden import evaluate
from tensor_io import tensor, matrix, binary


class Models:
    def __init__(self):
        self.parameters, self.images, self.labels, self.provenance = load()

    def sample(self, digit=7, variant=0):
        indices = [i for i, label in enumerate(self.labels) if label == digit]
        index = indices[variant % len(indices)]
        return list(self.images[index * 784:(index + 1) * 784]), index

    def infer(self, pixels, model='mlp'):
        if model not in ('mlp', 'cnn'):
            raise ValueError('Model must be mlp or cnn')
        if len(pixels) != 784 or any(type(v) is not int or not 0 <= v <= 127 for v in pixels):
            raise ValueError('Expected 784 INT8 pixels in [0,127]')
        if not any(pixels):
            raise ValueError('Draw a digit or select a sample image first.')
        started = time.perf_counter()
        traces = evaluate(model, self.parameters[model],
                          tensor([1, 784] if model == 'mlp' else [1, 28, 28, 1], pixels))
        elapsed = time.perf_counter() - started
        logits = traces['fc2.logits' if model == 'mlp' else 'fc.logits']['data']
        return dict(model=model, prediction=traces['argmax']['data'][0], logits=logits,
                    host_ms=elapsed * 1000, input_sha256=hashlib.sha256(bytes(pixels)).hexdigest()), traces
