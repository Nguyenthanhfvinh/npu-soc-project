# Tensor Move Engine (TME) — Concat / Slice / Upsample / Transpose / Reshape

RTL: [`rtl/npu_tensor_mover.sv`](../rtl/npu_tensor_mover.sv) · tích hợp: [`rtl/zedboard_npu_subsys.sv`](../rtl/zedboard_npu_subsys.sv) ·
driver: [`sw/zedboard_tensor_mover.h`](../sw/zedboard_tensor_mover.h) / [`.c`](../sw/zedboard_tensor_mover.c)

## 1. Vì sao là một khối riêng

DMA của NPU chỉ có ba lệnh cố định `READ_A`, `READ_B`, `WRITE_C` theo tile 8×8 / chunk 512 B
(`rtl/npu_controller.sv`). Các phép biến đổi bố cục tensor không cần tính toán, chỉ cần di chuyển byte với
địa chỉ theo nhiều chiều. Vì vậy TME là một DMA DDR → DDR độc lập, đặt cạnh NPU:

* Không sửa controller/DMA GEMM: golden-replay P4, SVA và ABI 1.0 giữ nguyên.
* Dùng chung cổng `S_AXI_HP0`: TME được cấp bus khi gasket của NPU không còn giao dịch nào đang bay
  (`!read_pending && !write_pending`) và giữ bus đến khi job xong. Nếu NPU phát yêu cầu trong lúc đó,
  `VALID` của NPU được giữ chờ (hợp lệ AXI). Hai job có thể khởi động cùng lúc; kết quả đúng khi chúng
  dùng vùng nhớ không giao nhau.

## 2. Mô hình lập trình

Một job gồm **hai phép duyệt** trên cùng một dòng byte:

```
walk = { ADDR, RUN, (CNT1,STR1), (CNT2,STR2), (CNT3,STR3), (CNT4,STR4) }
for i4 < CNT4, i3 < CNT3, i2 < CNT2, i1 < CNT1:
    đoạn = ADDR + i1*STR1 + i2*STR2 + i3*STR3 + i4*STR4, gồm RUN byte liên tiếp
```

Byte thứ *k* của phép duyệt nguồn được ghi vào byte thứ *k* của phép duyệt đích.

* `RUN`, `CNTk` ∈ 1..65535; `STRk` là bước nhảy byte có dấu 32 bit (0 = lặp lại, âm = đi lùi).
* Hai phép duyệt phải có cùng tổng số byte (≤ 16 MiB), kiểm tra lúc START.
* Không yêu cầu căn lề: địa chỉ và độ dài tùy ý ở mức byte (byte lẻ được ghi bằng `WSTRB`).
* Mỗi burst được kiểm tra nằm trong cửa sổ DMA `[DMA_FIRST, DMA_LAST]` **trước khi phát**.

### Công thức cho từng phép (tensor HWC, `e` = byte/phần tử)

| Phép | Nguồn | Đích |
| --- | --- | --- |
| Reshape / Flatten | `RUN = tổng` (hoặc không cần chạy TME nếu thứ tự byte giữ nguyên) | liên tục |
| Concat theo C (mỗi input) | liên tục `h·w·Cᵢ·e` | `ADDR = dst + c_off·e`, `RUN = Cᵢ·e`, `(w, C·e)`, `(h, w·C·e)` |
| Concat theo H | sao chép thẳng tới `dst + h_off·w·C·e` | liên tục |
| Slice `[h0:h1, w0:w1, c0:c1]` | `ADDR = src + ((h0·W+w0)·C+c0)·e`, `RUN = (c1-c0)·e`, `(w1-w0, C·e)`, `(h1-h0, W·C·e)` | liên tục |
| Upsample nearest `fy×fx` | `RUN = C·e`, `(fx, 0)`, `(W, C·e)`, `(fy, 0)`, `(H, W·C·e)` | liên tục |
| Transpose 2-D `R×C` | `RUN = e`, `(R, C·e)`, `(C, e)` | liên tục |
| Permute 4-D (vd. NCHW→NHWC) | `RUN = e` (hoặc trục trong cùng nếu giữ nguyên), bước nhảy theo hoán vị | liên tục |

Các hàm `zb_tme_copy`, `zb_tme_concat_c`, `zb_tme_concat_h`, `zb_tme_slice_hwc`, `zb_tme_upsample_hwc`,
`zb_tme_transpose2d`, `zb_tme_permute4` dựng sẵn các descriptor này.

## 3. Bản đồ thanh ghi (`ZB_NPU_EXT_BASE + 0x100`, tức `0x43C0_2100`)

| Offset | Tên | Truy cập | Ý nghĩa |
| --- | --- | --- | --- |
| `0x00` | `TME_ID` | RO | `0x544D4531` ("TME1") |
| `0x04` | `CTRL` | W / RW | bit0 `START` (xung), bit1 `ABORT` (xung), bit2 `IRQ_EN` (đọc lại được) |
| `0x08` | `STATUS` | RO + W1C | bit0 `BUSY`, bit1 `DONE` (W1C), bit2 `ERROR` (W1C), bit3 đang giữ bus, `[15:8]` mã lỗi |
| `0x0C` | `CYCLES` | RO | số chu kỳ PL của job gần nhất |
| `0x10` | `TOTAL` | RO | số byte của job đã kiểm tra |
| `0x14` | `CAPS` | RO | `[15:0]` FIFO byte (512), `[19:16]` burst đọc tối đa (4), `[23:20]` burst ghi chờ B (4), `[31:24]` số chiều (4) |
| `0x20..0x44` | `SRC_*` | RW | `ADDR, RUN, CNT1, STR1, CNT2, STR2, CNT3, STR3, CNT4, STR4` |
| `0x50..0x74` | `DST_*` | RW | như trên |

Ghi descriptor hoặc `START` khi đang `BUSY` → `SLVERR`; ghi không đủ 4 byte strobe → `SLVERR`; offset
không ánh xạ → `SLVERR`. `irq_o` của subsystem = ngắt NPU OR (`IRQ_EN` && (`DONE` || `ERROR`)).
Mọi lần ghi `CTRL` đều ghi lại `IRQ_EN`, nên `START`/`ABORT` phải mang theo bit 2 nếu muốn giữ ngắt.
`DONE`/`ERROR` (và ngắt) **chỉ xuất hiện khi job đã kết thúc** (`BUSY=0`): lỗi gặp trong lúc còn xả burst được giữ
trong thanh ghi nội bộ của job, nên W1C hay ISR không thể xóa nó và biến job lỗi thành `DONE`
(SVA `TME_status_retired`).

**Ngắt dùng chung (SPI 61).** ISR của driver NPU gọi handler phụ do driver TME đăng ký
(`zb_tme_set_irq(true)` → `zb_npu_set_aux_irq_handler`). Handler này chốt và xóa `DONE`/`ERROR` của TME.
ISR chỉ coi là GEMM hoàn tất khi `IRQ_STATUS` của NPU khác 0. Driver NPU không tự đọc vùng `0x2100`, nên vẫn
an toàn với bitstream cũ. `zb_tme_wait()` đọc `STATUS`, W1C và lấy giá trị ISR đã chốt trong một đoạn chặn IRQ (`cpsid i`), nên mỗi lần
hoàn tất chỉ được nhận đúng một lần; chỉ trả 0 khi job báo `DONE`;
không có job thì trả `-ZB_TME_E_ARG`, giống host model.

Mã lỗi: 1 descriptor sai (RUN/CNT = 0 hoặc > 65535) · 2 tổng byte nguồn ≠ đích · 3 > 16 MiB ·
4 burst ra ngoài cửa sổ DMA · 5 `RRESP` lỗi · 6 `BRESP` lỗi · 7 lỗi giao thức (`RLAST`/`RID`/`BID`) · 8 ABORT.
Lỗi 1–3 phát hiện trước khi có giao dịch nào (driver cũng kiểm tra trước với phép nhân bão hòa, nên tích
như `16 × 32768⁴ = 2⁶⁴` không bị tràn về 0). Lỗi 4–8: dừng phát burst mới, chờ hết burst đang bay rồi trả
bus; phần đích đã ghi trước lỗi không được hoàn tác.

## 4. Vi kiến trúc

* **Walker ×2** (`npu_tm_walker`): bộ đếm 4 cấp + 4 con trỏ cộng dồn (không nhân), mỗi bước đưa ra địa chỉ đoạn kế tiếp.
* **Reader**: cắt đoạn nguồn thành burst INCR ≤ 16×8 B, không vượt biên 4 KiB; tối đa 4 burst đọc đang bay (ID 0,
  trả về đúng thứ tự). Chỉ phát AR khi FIFO còn đủ chỗ cho toàn bộ burst (`RREADY` luôn = 1, không back-pressure R).
* **FIFO byte 512 B**: 8 làn LUTRAM 64×8; mỗi beat R ghi tối đa 8 byte vào 8 làn khác nhau ở bất kỳ vị trí byte nào
  (xoay byte), mỗi beat W đọc 8 byte liên tiếp từ bất kỳ vị trí nào.
* **Writer**: chỉ phát AW khi FIFO đã có đủ toàn bộ byte của burst ⇒ W không bao giờ phải chờ dữ liệu;
  W qua một tầng thanh ghi; tối đa 4 burst ghi chờ B.
* Hình học burst kế tiếp được tính qua **2 tầng thanh ghi** (tầng 1: địa chỉ đoạn, byte còn lại, khoảng cách tới
  cuối cửa sổ; tầng 2: số byte burst, beat cuối, kiểm tra cửa sổ, hết đoạn). Sau mỗi lần phát, bộ đếm `*_age_q`
  chặn lần phát kế tiếp 2 nhịp nên giá trị dùng luôn phản ánh walker đã cập nhật. Bản 1 tầng không đạt 100 MHz
  (WNS -0,675 ns, đường `r_off → cộng địa chỉ → min → so cửa sổ`, 20 mức logic).
* SVA (`ifndef SYNTHESIS`): giới hạn FIFO, AR/AW/W giữ ổn định khi chờ READY, không vượt 4 KiB, chỉ phát khi
  đang sở hữu bus, hoàn tất sạch (FIFO rỗng, không còn byte đặt trước).

## 5. Kiểm chứng

`sim/zedboard_subsys_tb.sv` → `run_tme_tests()` / `run_tme_concurrent()` (Verilator, `--assert`). Mô hình
tham chiếu mở rộng hai phép duyệt thành danh sách địa chỉ byte và so sánh **toàn bộ 256 KiB DDR** sau mỗi job
(phát hiện cả ghi thừa lẫn ghi thiếu):

* Có chủ đích: copy lệch lề, concat C (2 phần), slice HWC, upsample 2× (6×5×3 và 13×13×8), transpose int8/int32,
  NCHW→NHWC int16, lật hàng (stride âm), 9000 B vượt nhiều trang 4 KiB, copy 32 KiB; có và không có độ trễ DDR 20
  chu kỳ + stall ngẫu nhiên trên mọi kênh AXI.
* Lỗi 1/2/3/4 (đích ngoài cửa sổ, nguồn vắt qua biên cửa sổ) — DDR không đổi; ABORT giữa job → mã 8, bus được trả,
  khóa descriptor trả `SLVERR`; IRQ bật/tắt bằng W1C.
* 40 job ngẫu nhiên (stride âm/0, căn lề bất kỳ, độ trễ và stall ngẫu nhiên).
* Lỗi giao thức: bơm `RLAST` sớm 4 lần → mã 7, bus được trả, rồi copy 32 KiB phải PASS. SVA `TME_clean_start`
  yêu cầu không còn byte đặt trước/burst tồn đọng khi job mới nhận bus (bản trước khi sửa vi phạm assertion này).
* Bật IRQ + lỗi `RLAST` trong lúc đang xả: ngắt chỉ lên khi `BUSY=0`, mang mã 7; sau khi "ISR" W1C không có `DONE`
  muộn (bản công bố lỗi sớm trước đây làm ca này thất bại).
* GEMM 9×17×300 và transpose 64×96 chạy đồng thời: cả hai bit-exact, TME có giữ bus trong lúc job NPU đang chạy.
* `sw/zedboard_tme_host_test.c`: các hàm helper so với cài đặt C ngây thơ (copy, concat C/H, slice, upsample,
  transpose, đủ 24 hoán vị 4-D).

Đã chạy trong `sim/run_regression.py` (bước 2 và bước 4).

## 6. Hiệu năng mô phỏng (100 MHz, 64 bit = 8 B/chu kỳ đỉnh)

| Job | Độ trễ DDR | B/chu kỳ |
| --- | --- | --- |
| copy 32 KiB | 1 / 20 + stall | 7,07 / 4,82 |
| upsample 2× 13×13×8 → 26×26×8 | 1 / 20 + stall | 2,64 / 1,43 |
| transpose int8 13×21 / 64×96 | 1 / 20 + stall | 0,33 / 0,18 |
| transpose int32 9×11 | 1 | 1,23 |

### Timing và tài nguyên (Vivado 2025.1, OOC `zedboard_npu_subsys`, xc7z020clg484-1, 100 MHz, đã route)

| | LUT | LUTRAM | FF | DSP | BRAM |
| --- | ---: | ---: | ---: | ---: | ---: |
| `u_tensor_mover` | 2 465 | 96 | 1 700 | 2 | 0 |
| `u_npu_wrapper` (NPU) | 11 856 | 0 | 8 513 | 7 | 3 |
| toàn subsystem | 14 716 | 96 | 11 095 | 9 | 3 |

WNS **+0,227 ns**, WHS **+0,081 ns**, 0 endpoint lỗi, DRC 0 lỗi. Đường tới hạn là cập nhật bộ đếm byte đặt trước
(`rp_q → rsv_q`) của TME. Bộ nhân kiểm tra kích thước lúc START chọn sẵn CNT trước một nhịp (khi chưa làm vậy, WNS chỉ còn +0,019 ns). Đây là OOC chỉ ràng buộc clock (chưa có PS7/AXI Interconnect), nên chưa thay được số của bản build SoC đầy đủ.

Transpose với phần tử 1 byte bị giới hạn bởi độ trễ: mỗi phần tử là một burst đọc riêng, tối đa 4 burst đang bay.
Nếu cần nhanh hơn, hướng tiếp theo là transpose theo khối trong SRAM nội (đọc nguyên hàng, hoán vị trên chip).

## 7. Giới hạn và việc chưa làm

* Bitstream `reports/soc_100mhz/*.bit` **chưa build lại** với TME; gói IP `ip_package/npu_zynq_v1.1` chưa đóng gói lại.
  `scripts/build_zedboard_soc.tcl` đã thêm `npu_tensor_mover.sv`.
* Chưa chạy trên board.
* Bitstream cũ không có vùng `0x2100`: đọc `TME_ID` trả `SLVERR` → data abort trên Cortex-A9. Chỉ gọi `zb_tme_*`
  với bitstream có TME; phần còn lại của driver và ứng dụng MNIST không chạm vào TME.
* TME giữ bus suốt job: một job dài (vd. transpose int8 lớn) làm job NPU chạy song song bị chờ tương ứng.
* Vùng nguồn và đích giao nhau: không được hỗ trợ (kết quả không xác định).
