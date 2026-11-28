# Real MNIST: CPU CVA6 / CPU + NPU R2

Actual CVA6/Cheshire + R2 NPU RTL; modeled 100 MHz; not board timing
Scalar C GCC -O2; fresh boot; static weights preloaded; dynamic packing and CPU postprocessing included

3 fresh boots per mode; median cycles, min/max stored in summary.json.
Speedup = CPU / CPU+NPU. Weight packing is offline. No accuracy/speedup filtering.

| Model | Digit | Prediction | CPU median | NPU median | Speedup |
|---|---:|---:|---:|---:|---:|
| mlp | 0 | 0 | 1,051,315 | 479,160 | 2.194x |
| cnn | 0 | 0 | 2,810,568 | 2,478,500 | 1.134x |
| mlp | 1 | 1 | 1,051,185 | 479,030 | 2.194x |
| cnn | 1 | 1 | 2,810,088 | 2,478,029 | 1.134x |
| mlp | 2 | 2 | 1,051,276 | 479,121 | 2.194x |
| cnn | 2 | 2 | 2,810,820 | 2,478,752 | 1.134x |
| mlp | 3 | 3 | 1,051,324 | 479,169 | 2.194x |
| cnn | 3 | 8 | 2,811,515 | 2,479,456 | 1.134x |
| mlp | 4 | 4 | 1,051,361 | 479,206 | 2.194x |
| cnn | 4 | 4 | 2,809,247 | 2,477,200 | 1.134x |
| mlp | 5 | 6 | 1,051,353 | 479,198 | 2.194x |
| cnn | 5 | 6 | 2,810,560 | 2,478,510 | 1.134x |
| mlp | 6 | 6 | 1,051,329 | 479,175 | 2.194x |
| cnn | 6 | 6 | 2,810,599 | 2,478,547 | 1.134x |
| mlp | 7 | 7 | 1,051,196 | 479,041 | 2.194x |
| cnn | 7 | 7 | 2,810,709 | 2,478,650 | 1.134x |
| mlp | 8 | 8 | 1,051,350 | 479,195 | 2.194x |
| cnn | 8 | 8 | 2,811,225 | 2,479,162 | 1.134x |
| mlp | 9 | 9 | 1,051,280 | 479,125 | 2.194x |
| cnn | 9 | 9 | 2,809,532 | 2,477,469 | 1.134x |

## GEMM using real activations and trained weights

| Layer | M x N x K | CPU median | NPU median | Speedup |
|---|---|---:|---:|---:|
| mlp_fc1 | 1 x 100 x 784 | 1,004,448 | 491,132 | 2.045x |
| mlp_fc2 | 1 x 10 x 100 | 13,937 | 27,287 | 0.511x |
| cnn_conv | 676 x 8 x 9 | 985,191 | 720,042 | 1.368x |
| cnn_fc | 1 x 10 x 1352 | 166,747 | 191,729 | 0.870x |
