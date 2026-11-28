# P3-01 — Independent Golden GEMM & Portable Vectors (V0, R0)

Golden signed INT8 → raw INT32, K≤4096, cùng vector dùng cho Python/VP/RTL. Golden chỉ dùng standard library, **không import P0/P1/P2**. Các model đã cài chỉ được import trong phần đối chiếu. Không thêm FSM/DMA thay thế hoặc coi Python là VP SystemC/RTL.

| File | Vai trò |
|---|---|
| [golden_reference.py](golden_reference.py) | Dot-product oracle, packing/unpacking theo offset, request validation và expected action/burst descriptions |
| [fixtures.py](fixtures.py) | Dữ liệu có checkpoint tính tay và LCG32 cố định |
| [vector_package.py](vector_package.py), [generator](generate_vectors.py) | JSON/binary, hash, consumer integrity và kiểm tra byte tái sinh |
| [Contract](P3_01_GOLDEN_VECTOR_CONTRACT_V0.md) | Phạm vi số học, độc lập, validation và acceptance |
| [Vector format](VECTOR_FORMAT.md) | Công thức layout, kiểu dữ liệu, địa chỉ uint64 và cách consumer VP/RTL sử dụng |
| [Vector index](vectors/index.json) | 20 ca GEMM; mỗi ca có matrix JSON, 6 binary payloads và expected actions |
| [Request cases](vectors/request_cases.json) | 21 checkpoint START, gồm exact cap65536 và error priority |
| [Installed bindings](installed_bindings.py), [live checker](crosscheck_vectors.py) | Dùng trực tiếp Controller/CSRController/TileWave/DMASession/ImageMemory hiện có |
| [Verification](VERIFICATION.md), [tests](tests/test_golden.py) | Checkpoint, binary corruption, deterministic crosschecks và contract comparison |
| [Runner](run_verification.py), [report](P3_01_IMPLEMENTATION_REPORT.md) | Tái lập regression thường/-O, fingerprint và manifest |

Từ root project, Python3.10+ standard library; GCC trên PATH để chạy baseline C11:

```powershell
python p3/01_golden_model_vectors/generate_vectors.py --check
python -O p3/01_golden_model_vectors/generate_vectors.py --check
python -m unittest discover -s p3/01_golden_model_vectors/tests -v
python -O -m unittest discover -s p3/01_golden_model_vectors/tests -v
python p3/01_golden_model_vectors/run_verification.py --run
python p3/01_golden_model_vectors/run_verification.py --check
python -O p3/01_golden_model_vectors/run_verification.py --check
```

`--run` chạy 38 test P3-01, kiểm vector và chạy 23 live GEMM/21 CSR request mỗi chế độ; đồng thời tái lập sáu suite baseline P2-05 (200 lượt test mỗi chế độ) sau cập nhật điều hướng root. Các số này có phạm vi chồng nhau và không cộng thành số yêu cầu độc lập. Bản ghi tại [reports/verification.json](reports/verification.json); log riêng normal/optimized có hash. `--check` kiểm bằng chứng đã lưu và byte vector, không chạy lại engine/test. Không skip để vượt gate.

Sinh lại bundle chuẩn: `python p3/01_golden_model_vectors/generate_vectors.py`. Sinh vào thư mục thử nghiệm bằng `--out PATH`; output phải rỗng hoặc chỉ chứa các file được generator quản lý. Không tự xóa file lạ. Sau khi sửa source/spec/vector, chạy lại `run_verification.py --run` để cập nhật evidence/manifest.

Các ca bao gồm K1/63/64/65/1352/4096, M/N7/8/9/17/19, FC/CNN GEMM, padding bẩn, địa chỉ >4GiB, page edge và uint64 end. Chưa có golden quantized MLP/CNN đầy đủ, SystemC VP, RTL hoặc timing phần cứng. P1/P2-01…04 source/test/log/manifest được giữ nguyên; P2-05 chỉ tái sinh bằng chứng để phản ánh README root mới.
