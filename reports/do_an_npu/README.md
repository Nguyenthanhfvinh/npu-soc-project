# Bộ tài liệu viết đồ án NPU SoC V0

> Cập nhật 22/11/2026: đã chạy board 100 MHz, selftest 185/185 và MNIST 10.000 ảnh. MLP 97,45%, CNN 97,59%; speedup 3,89× / 1,38×. Regression P2–P4 và ZedBoard chạy lại 22/11: PASS; gói IP `npu_zynq:1.1` đã đóng gói lại với RTL v2. [Trạng thái và nguồn hiện hành](../../PROJECT_STATUS_REPORT.md). Các số liệu/bảng/bản xuất cũ bên dưới giữ ngày và phạm vi gốc, không thay kết quả mới.

**Cập nhật trang hướng dẫn: 22/11/2026.** `NPU_IP_HAS_v1.0` là bản đặc tả kiến trúc duy nhất của project; đặc tả tiếng Anh `doc/spec.md` đã được gộp vào (phụ lục I.3–I.4 và J). Bộ HAS gốc được soạn ngày 28/10;
mốc rà soát nguồn trước đó là 30/10/2026. Bản nguồn HAS và thuyết minh đã đồng bộ kết quả R2 (15–16/11)
và nhánh tối ưu **ZedBoard Zynq-7020 PS+PL 100,0 MHz** (18/11);
Word/PDF đã được build/export/finalize và kiểm manifest ở dưới: PDF tiếng Việt **68 trang, 23 hình** (xuất lại 22/11/2026).
Thư mục này chứa bản thuyết minh, phụ lục số liệu,
danh mục nguồn và sơ đồ phục vụ viết báo cáo. Các file gốc, log chạy và
checkpoint được dẫn bằng đường link trong `NGUON_VA_TRUY_VET.md`; chúng giữ
nguyên ở vị trí đã được các record SHA-256 tham chiếu.

| File | Cách dùng |
| --- | --- |
| [NPU_IP_HAS_v1.0.docx](NPU_IP_HAS_v1.0.docx) | Tài liệu Word tiếng Việt; 11 mục HAS, các phụ lục A–J và 23 hình (4 sơ đồ sinh tự động + 19 sơ đồ kỹ thuật lấy từ `deliverables/`, nằm ở `has_assets/so_do/`); số bảng/trang theo manifest cuối |
| [NPU_IP_HAS_v1.0.pdf](NPU_IP_HAS_v1.0.pdf) | PDF xuất bằng Microsoft Word, có mục lục, số trang và liên kết điều hướng; dùng để đọc/in/gửi review |
| [NPU_IP_HAS_v1.0.md](NPU_IP_HAS_v1.0.md) | Bản nguồn chỉnh sửa và tái tạo Word/PDF; bảng 25 CSR được sinh trực tiếp từ ABI JSON |
| [NPU_IP_HAS_v1.0.html](NPU_IP_HAS_v1.0.html) | Bản xem trên trình duyệt, sơ đồ SVG; cần giữ kèm thư mục `has_assets` |
| [BAO_CAO_CHI_TIET.md](BAO_CAO_CHI_TIET.md) | Bản thuyết minh có thể chuyển thành các chương đồ án; tập trung vào NPU, phương pháp và đánh giá |
| [PHU_LUC_SO_LIEU.md](PHU_LUC_SO_LIEU.md) | Công thức, ví dụ tự tính, bảng kết quả, phân biệt số đo và ước lượng |
| [NGUON_VA_TRUY_VET.md](NGUON_VA_TRUY_VET.md) | Nguồn P0–P4, RTL, record kiểm chứng và tài liệu ngoài cần ghi công |
| `HINH_01_SOC.mmd` | Ranh giới CPU, Cheshire, NPU, DDR và PLIC |
| `HINH_02_NPU.mmd` | Datapath A/B, skew, PE, collector và C |
| `HINH_03_JOB.mmd` | Trình tự một job từ MMIO tới IRQ |
| `HINH_04_RECOVERY.mmd` | Ownership và điều kiện recovery/isolation |

**Trình tự dùng:** đọc bản thuyết minh; lấy số ở phụ lục; đối chiếu mỗi câu
khẳng định với nguồn tương ứng; đặt hình `.mmd` vào chương kiến trúc/điều
khiển. Chỗ nào trường yêu cầu mẫu trình bày, thêm tên trường, người thực
hiện, giảng viên hướng dẫn, mục lục và định dạng trích dẫn theo mẫu đó.

**Bản HAS Word/PDF:** mở Word để chỉnh trực tiếp hoặc đọc PDF để xem
bố cục cố định. Nội dung gồm compute/PE, scratchpad/packing, DMA, CSR/IRQ,
reset/isolation, tích hợp Cheshire/CVA6, kiểm chứng P0–P4, HAL, trained MLP/CNN,
timing/tài nguyên và nguồn truy vết. Thông tin người biên soạn, người duyệt
và đơn vị sở hữu IP chưa khai báo; chưa có xác nhận phê duyệt phát hành.

Mã nguồn sơ đồ nằm trong `build_has.py`; bản SVG/PNG ở `has_assets/`.
`HAS_BUILD_MANIFEST.json` ghi hash các nguồn dẫn, generator, hình và artifact cuối;
`HAS_RENDER_RESULT.json` ghi số trang và phiên bản Word dùng xuất PDF.
Đây là kiểm tra tài liệu, không phải lượt chạy regression hoặc build FPGA mới.

Tái tạo từ thư mục này trên Windows có Python, PowerShell và Microsoft Word:

```powershell
python build_has.py
powershell -NoProfile -File export_has_pdf.ps1
python build_has.py --finalize
python build_has.py --check
```

Builder tự sinh toàn bộ gói OOXML (kể cả styles), không dùng template Word bên ngoài. Build dùng thư viện chuẩn Python và
System.Drawing của Windows; Word chạy ẩn để tính số trang và xuất PDF.
Lệnh build ghi lại các file HAS đã sinh; nếu chỉnh trực tiếp Word, lưu một
bản riêng hoặc cập nhật bản nguồn Markdown trước khi tái tạo.

`HAS_SOURCE_SNAPSHOT.json` niêm phong nguồn, generator, hình và nội dung
Word/HTML lúc build. Export ghi hash snapshot và Word/PDF thực. Finalize từ
chối nguồn hoặc nội dung đã đổi kể từ build, PDF thuộc lượt build khác, hay
artifact đã đổi sau export. `--check` kiểm tra lại chỉ đọc, kể cả Python `-O`.

**Phạm vi hiện tại:** tính đúng được kiểm bằng mô phỏng RTL và firmware.
- **Trên VCU118 (`xcvu9p-flga2104-2L-e`):** Wrapper NPU và candidate toàn SoC Cheshire/CVA6 đã route đạt 100 MHz;
  candidate R2 verified ngày 16/11 đạt setup +0,066 ns, hold +0,011 ns,
  DRC/blackbox 0 và CPU gate đúng checkpoint PASS; xem
  [execution summary](../../fpga/vcu118/reports/EXECUTION_SUMMARY.md) (chưa có bitstream VCU118).
- **Trên ZedBoard (`xc7z020clg484-1`, Zynq-7020 PS + PL):** Nhánh tối ưu [`fpga/zedboard`](../../fpga/zedboard/README.md)
  nâng xung nhịp từ 33,3 MHz lên **100,0 MHz** cho cả wrapper OOC (+0,561 ns WNS) và toàn SoC PS+PL
  (build v2 20/11: **+0,533 ns WNS, +0,035 ns WHS, 12 744 LUT = 23,95%, 10 650 FF = 10,01%, 3 RAMB36E1, 3 DSP48E1**; v1 18/11: +0,269 ns, 12 448 LUT),
  đã xuất đầy đủ `.bit`, `.xsa`, `.elf`, vượt qua kiểm thử P4/SVA/MNIST và đã chạy trên board thật ngày 20/11
  ([đánh giá board](../../fpga/zedboard/reports/board_run/BOARD_EVALUATION_20261120.md)).
**Bổ sung 19/11 — app MNIST chạy trên mô phỏng RTL CVA6/Cheshire (không phải board):** [báo cáo](../benchmark_real_mnist/README.md)
ghi nhận 144 boot PASS, speedup toàn mạng MLP khoảng **2,194×**, CNN **1,134×**;
accuracy đúng tập 10 ảnh/model là **9/10** và **8/10**. Các FC nhỏ chậm hơn CPU
được giữ nguyên trong bảng. Đây là bổ sung Markdown cho phần demo; các bản Word/PDF
HAS đã xuất giữ phiên bản/ngày xuất của chúng, không được coi tự động chứa bảng mới. Số hiện hành là kết quả board 10 000 ảnh ở trên;
bảng phân biệt ba bộ số MNIST nằm trong [phụ lục số liệu](PHU_LUC_SO_LIEU.md#phân-biệt-các-bộ-số-mnist).

Benchmark R2 lịch sử ngày 15/11 đo lịch ping-pong trên mô phỏng CVA6: pha HAL submit → ISR nhanh tối đa 68,59× so với
CPU vô hướng, mạng end-to-end 1,00–3,40× giữa đường base/fast; xem
[phương pháp và bảng R1/R2](../benchmark_20261111/README.md).
Kết quả vật lý đã có cho wrapper, toàn SoC VCU118, toàn SoC ZedBoard và ASIC; chỉ áp dụng
candidate/hash trong từng record. Khi lấy số viết đồ án, đối chiếu
[trạng thái hiện hành](../../PROJECT_STATUS_REPORT.md) và record gốc trước
các bảng có mốc 28–30/10 trong bộ thuyết minh. Việc build bộ tài liệu không
tự chạy regression hoặc Vivado.

**Nhánh ASIC bắt đầu ngày 29/10/2026:** xem [luồng ASIC cho riêng IP NPU](../../asic/README.md)
và [kết quả thực thi](../../asic/reports/STATUS.md). Nhánh này dùng Nangate45
typical và scratchpad bằng standard cell để đánh giá khả thi; chưa là
sign-off hoặc tapeout. R2 ngày 15/11 dùng 48 diode antenna,
OpenRCX TT +5,412118462/+0,001536882 ns setup/hold; DRC 0 marker,
EQY 648/648 PASS; slow setup và fast hold còn OPEN; phân tích nằm
trong [báo cáo antenna](../../asic/reports/ANTENNA_FINDINGS.md). Nguồn HAS đã
bổ sung phụ lục G và các nguồn ASIC. Word/PDF phải được build/export và
finalize cùng manifest trước khi coi là bản phản ánh các nguồn mới này.
