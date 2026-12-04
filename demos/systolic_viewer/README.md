# Systolic array trace viewer

Follow one signed INT8 matrix product through an output-stationary NPU. Each cell holds its INT32 partial sum while A travels across its row and B travels down its column.

## Open the demo

After cloning or downloading the repository, open [index.html](index.html) in a browser. Keep the files in this directory together. The viewer runs offline, including its recorded traces.

| Preset | Computation | Active RTL edges | Final outputs |
| --- | --- | --- | --- |
| 3×3 | 9 PEs × 3 products | 171–178 | 9 |
| 8×8 | 64 PEs × 8 products | 171–193 | 64 |

Choose a PE or an output cell to inspect its operands and partial sum. Click a waveform column to move to that rising edge. In the 8×8 preset, select `C[7,7]` and step from edge 186 to 193 to follow all eight additions. The final value is **−6521**.

**Compare with scalar GEMM** runs the usual row, column and inner-product loops on the same inputs. Each comparison step pairs one scalar multiply–accumulate with one recorded RTL edge. **Jump to array finish** shows how many outputs each schedule has completed. CPU instructions, memory latency and DMA time are outside this scheduling comparison.

## Trace provenance

The trace files contain the input matrices, per-edge PE state, expected results and observed DMA writeback. The capture manifest records the simulator, source hashes and revision. The two square presets were captured on the baseline ZedBoard RTL, before the CIFAR-10 extensions on the main branch. The original 2×3 capture is retained as a verifier fixture.

To run the source-hash and numerical checks against the matching baseline from a fresh clone, use Git Bash or Linux with Python 3.12. The following creates a separate worktree containing the baseline sources and the published viewer.

```bash
git worktree add --detach ../npu-trace-baseline a62e8086bf670f2138652b9dd358ce57bb970f5c
git archive HEAD demos/systolic_viewer | tar -x -C ../npu-trace-baseline
cd ../npu-trace-baseline
python3 -B demos/systolic_viewer/capture_dense.py --check
python3 -B demos/systolic_viewer/capture_trace.py --check
```

## Hướng dẫn nhanh

Mở [index.html](index.html) sau khi tải repo. Chọn **3×3** hoặc **8×8**, bấm vào ô C rồi dùng **Next** để theo dõi từng phép cộng trên waveform. Chọn **Compare with scalar GEMM** để so sánh cách tính lần lượt từng ô với cách nhiều PE cùng tích lũy. Hai bên dùng chung đầu vào và kết quả tham chiếu.
