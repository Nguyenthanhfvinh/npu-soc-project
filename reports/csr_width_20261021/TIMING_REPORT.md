# Timing sau thu hẹp validation CSR — 21/10/2026

**Wrapper NPU đạt setup/hold tại 100 MHz trong flow out-of-context.**
Vivado 2025.1, `xcvu9p-flga2104-2L-e`, clock 10.000 ns; boundary input/output
delay giữ nguyên 1.000 ns và false-path reset ngoài giữ nguyên. Không thêm
pipeline hoặc thay ABI/latency để đạt kết quả này.

| Chỉ số sau route | Trước sửa CSR | Sau sửa CSR |
| --- | ---: | ---: |
| Setup WNS | -0.207 ns | **+0.885 ns** |
| Setup TNS | -40.448 ns | **0.000 ns** |
| Setup failing endpoints | 334 | **0** |
| Hold WHS | +0.043 ns | **+0.027 ns** |
| Hold failing endpoints | 0 | **0** |
| Pulse-width worst slack | +4.458 ns | **+4.458 ns** |
| DRC errors | 0 | **0** |
| LUT | 11 216 | **10 680** |
| FF | 6 055 | **6 038** |
| DSP48E2 | 23 | **7** |
| RAMB36E2 | 3 | **3** |

Tài nguyên lấy từ hàng top trong report utilization, không dùng count theo
prefix bao gồm cell nội bộ. WNS tăng 1.092 ns với cùng constraint.

Đường setup chậm nhất sau sửa:

```text
Source:      core/csr/cfg_q_reg[6][0]/C
Destination: core/csr/a_o_reg[56]/CE
Data delay:  9.009 ns = 4.085 ns logic + 4.924 ns routing
Logic levels: 34
Setup slack: +0.885 ns
```

Trước sửa: data delay 10.102 ns, gồm logic 6.236 ns và routing 3.866 ns,
33 logic levels. Việc thu hẹp số học giảm logic delay; số level của cell
đã mapping không phải số pipeline stage. Khối `always_ff` và cạnh nhận START/
chốt snapshot được giữ nguyên.

Số học mới: ceil(M/8) 8 bit, ceil(N/8) 6 bit, số tile 13 bit,
ceil(K/64) 7 bit, action count 20 bit. Địa chỉ vẫn đủ uint64; phép cộng
65 bit lấy carry-out để phát hiện tràn. Kiểm tra dimension vẫn dùng đủ
32 bit đầu vào, tránh alias từ bit cao. Thứ tự lỗi không đổi.

Methodology warnings: wide multiplier giảm 21 → 3; asynchronous driver vẫn 32;
same min/max IO delay vẫn 755. Có cảnh báo HD.CLK_SRC vì clock tree/buffer ngoài
chưa pin theo full-SoC placement. Không dùng false-path/multicycle để bỏ qua
đường validation CSR.

Đây là kết quả wrapper OOC, chưa phải full-Cheshire timing, DDR board, bitstream
hoặc sign-off VCU118 vật lý. Báo cáo này không thay thế record regression CPU/RTL.

- [Timing summary gốc](vivado/timing.txt)
- [20 setup paths](vivado/setup_paths.txt)
- [Constraints](vivado/constraints.xdc)
- [Route status](vivado/route_status.txt)
- [Routed utilization](vivado/routed_utilization.txt)
- [Methodology](vivado/methodology.txt)
- [Checkpoint](vivado/npu_platform_routed.dcp)
- [Số đo trước sửa dùng làm dữ liệu đối chiếu](../../tools/csr_width/reference/expected.json)
