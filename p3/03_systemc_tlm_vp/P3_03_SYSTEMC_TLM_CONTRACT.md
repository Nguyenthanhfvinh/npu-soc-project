# P3-03 — SystemC/TLM LT contract V0 R0

Ngày: 18/10/2026. Software VP increment trên ABI/V0 hiện có. Không thay quyết định physical PLAT-01…08 và không cấp địa chỉ platform mới.

## 1. Module và giao tiếp

`Host.bus` nối `Npu.csr` bằng TLM-2.0 `b_transport`; `Npu.dma` nối `Memory.socket`. `Npu.irq` là output SystemC signal được clock thread duy nhất cập nhật. Sequencer/compute và CSR retirement chạy trong các SC_THREAD khác nhau của kernel SystemC. Không gọi engine Python để thực hiện công việc DUT. Probe target trong testbench chỉ forward malformed memory-payload tests đến cùng RAM target.

```mermaid
flowchart LR
  Host[Host driver / Python network orchestration] -->|TLM CSR b_transport| CSR[ABI 1.0 target]
  CSR --> Seq[SystemC sequencer / retained owner]
  Seq --> Compute[Functional INT8 GEMM / local buffers]
  Seq --> DMA[TLM DMA initiator]
  DMA -->|bounded INCR burst abstraction| RAM[Addressed RAM target]
  CSR -->|sc_signal bool| IRQ[Host IRQ observation]
  Oracle[Independent P3 golden / frozen artifacts] -. expected only .-> Check[External scoreboard]
  RAM -->|actual C image| Check
  Compute -->|packed output through DMA| RAM
```

MMIO target xử lý một request/clock. Incoming delay được consume bằng `wait`, trả delay=0; không temporal decoupling/DMI. Data little-endian, đúng 4 B, streaming width 4, full enabled write bytes; read byte enables không đổi full-word register read như regbus reference. Unmapped/misaligned/outside window → TLM address error; malformed length/width → burst error; partial write → byte-enable error; RO/reserved/illegal write → command error. Mỗi lỗi không có side effect từ request đó và không chặn completion độc lập.

CSR base mặc định 0, test được cấu hình 256 B-aligned và không overflow; không phải physical memory map. `DMA_BITS`/`ALLOW` là configuration/harness, không thêm CSR. Allow interval nội bộ inclusive để biểu diễn byte cuối uint64; Python chuyển từ baseline half-open `[lo,hi)` thành `[lo,hi-1]`.

## 2. Quy tắc CSR và completion

Giữ ID, capabilities, limits, IRQ/W1C, config-only-IDLE, START reject sticky và action count/index/job count theo generated header P2-01. Validation precedence: dimensions/action cap → A alignment/overflow → B → C → pairwise overlap → DMA width/whole-span allowlist. `128×256×2688` chấp nhận 65 536 action; K=2689 bị loại. Không triển khai job đó để tạo 65 536 action trong test validation.

Read và write legality dùng state trước completion. W1C đi trước completion SET; START cùng final completion thấy BUSY và bị reject. Result sinh đúng timestamp của cạnh clock chỉ được retire ở **cạnh có timestamp lớn hơn**; không phụ thuộc SC_THREAD nào được kernel evaluate trước. Test race phải kiểm bằng transport thực, không gọi callback completion giả từ Python.

Stage sinh on-demand từ accepted snapshot: `(tile,chunk,READ_A/B/COMPUTE)` rồi COLLECT/WRITE_C. Địa chỉ tính trực tiếp bằng checked uint64; không nạp expected action plan vào DUT. Ready là stimulus nội bộ: khi offer chưa nhận, giữ payload/token qua soft reset và không tạo DMA. Chỉ acceptance mới chạy engine; completion sau acceptance. Token là local ownership monitor, không phải AXI ID.

## 3. Memory/DMA abstraction

Mỗi DMA transaction chứa 1…16 beat 8 B, data length ≤128 B, căn 8 B, không qua 4 KiB, không wrap uint64. DMA tự chia stage 512 B A/B hoặc 256 B C. Mapped images có permission; không dùng dense RAM kích thước theo địa chỉ, nên kiểm được >4 GiB và cuối uint64.

Target consume `(beats+1+configured_stall)` clock trước khi hoàn tất. Read copy từ actual RAM; write commit actual payload vào RAM tại completion. Vì vậy DONE chỉ sau successful final write response. Toàn stage read được commit vào scratchpad sau tất cả burst thành công; prefix lỗi không được compute. Write error để lại các burst trước đã commit, không rollback C; cả inference invalid.

Transaction là atomic theo burst, **không phải AXI beat BFM**. Stall là target completion latency, không biểu diễn AWREADY/WREADY/RVALID/BVALID độc lập. Generic/address TLM errors dùng làm functional error stimulus tương ứng code DMA 5/6; không chứng minh AXI SLVERR/DECERR waveform.

`Integrity.quiesced=false` là test extension cho kết quả không đáng tin cậy. DUT giữ FAULT_HOLD/owner, STATUS=BUSY|QUIESCE, IRQ.ERROR và code 5/6; W1C/reset/START không re-arm. Supervisor window riêng tại CSR_BASE+0x1000 dùng REQUEST/ACK/RECOVER/RECOVER_ACK/RELEASE theo [giao thức isolation](../../platform/cheshire_v0/ISOLATION_PROTOCOL.md). ACK cần hai cạnh đủ điều kiện: fabric isolated, old responses blocked và response-domain reset done khi fault; không nhận một proof boolean từ CPU. `FABRIC` chỉ cấp các chân stimulus từ môi trường mô phỏng; chưa chứng minh bộ tạo ACK vật lý. Extension không giả lập RLAST và VP LT không kiểm đếm beat AXI; phần đó có bằng chứng RTL P4 riêng.

## 4. Compute và thời gian

Lõi LT tính signed INT8 × INT8 bằng functional tile/chunk loops, accumulator checked INT32, invalid M/N/K không tham gia. A/B là 512 B độc lập; clear accumulator một lần/tile; COLLECT serialize 32 word 64-bit trong 32 enabled collector ticks, invalid C lanes zero. Không mô phỏng register mesh/skew/primitive SRAM; nghĩa vụ đó vẫn thuộc P2-02/RTL.

CE giữ functional compute progression; periodic CE hold và target latency được ghi riêng. Chi phí compute/collector danh nghĩa giữ P2-02:

`T × (33 + K + 15Q)`, `T=ceil(M/8)ceil(N/8)`, `Q=ceil(K/64)`.

No-stall DMA là tổng `beats+1`/burst, như P2-03 report. Ví dụ FC/CNN/32×16×128/64×64×64 có nominal serialized ledger 9 482 / 19 295 / 3 976 / 18 048. `cycles` bao gồm toàn simulation, kể cả config/poll; `terminal_cycle-job_start_cycle` là START-to-terminal của model, cộng thêm offer/accept/retire overhead. Không thay thế nominal ledger bằng simulation total hoặc gọi chúng là latency hardware/inference.

Clock period harness 10 ns, resolution 1 ps; CSR latency và dispatch là lựa chọn VP. CPU C11 process, Python orchestration/file I/O không nằm trong simulated NPU time. Không suy ra speedup.

## 5. Reset và giới hạn gate

Soft reset khi offer chưa accepted giữ offer; khi DMA owned drain đúng burst đã issue, không burst kế tiếp. Khi compute/collector owned thì hoàn tất local stage trước clean reset, không store tiếp. Reset cùng final completion không sinh DONE. Clean reset xóa config/counters/IRQ mask theo ABI; thời gian/trace/token monotonic là monitor ngoài ABI, không thêm register.

R0 không có arbitrary multi-ID traffic, AXI outstanding, physical reset/CDC, external stale callback input, CVA6/Cheshire boot, cache coherence, interrupt controller hay BSP. VP-04/06/09 và phần physical của VP-01/02/03/05/08 OPEN. Synthetic network host kết nối actual raw VP C → C11 bias/requant/ReLU/pool → actual next-layer A; không dùng expected activation làm input.

Nguồn API chính: [Accellera SystemC](https://github.com/accellera-official/systemc), [build instructions](https://github.com/accellera-official/systemc/blob/main/INSTALL.md), [TLM-2 LRM](https://www.accellera.org/images/downloads/standards/systemc/TLM_2_0_LRM.pdf). Primary internal source: P2-01 generated ABI/header, P2-05 MAS/VP plan, P3-01 vector và P3-02 approved quantization contract.
