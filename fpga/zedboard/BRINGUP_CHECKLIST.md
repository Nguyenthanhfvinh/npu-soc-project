# ZedBoard Bring-Up Checklist

Use the same one-click script [`scripts/bringup.cmd`](scripts/bringup.cmd). The script does not modify
`sw/program_zedboard.tcl` or any artifact, so the hashes in `reports/verification.json` remain valid.

## 1. Hardware (power off when changing jumpers)

| Item | Value | Notes |
|---|---|---|
| Boot mode `JP7..JP11` (MIO2..MIO6) | **all 5 to GND** | JTAG boot, cascaded JTAG, PLL used |
| `JP6` | keep the default (installed) | |
| Power | 12 V adapter into `J20`, `SW8 = ON` | green LED `LD13` lights |
| JTAG | Micro-USB into **`J17` PROG** | Digilent/FTDI, driver already on the machine |
| UART | Micro-USB into **`J14` UART** | Cypress CY7C64225, 115200 8N1 |
| VADJ (`J18`) | no effect | LEDs are in bank 33, fixed at 3.3 V |
| SD card | remove (optional) | avoids boot mode confusion |

Before running: close the Vivado Hardware Manager and any PuTTY/TeraTerm session holding the UART port.

## 2. Run

```powershell
fpga\zedboard\scripts\bringup.cmd -PreflightOnly   # only check tools, hashes, cables, JTAG
fpga\zedboard\scripts\bringup.cmd                  # preflight + load .bit + ps7_init + run .elf
fpga\zedboard\scripts\bringup.cmd -ComPort COM7    # specify the UART port if not detected automatically
fpga\zedboard\scripts\bringup.cmd -NoUart          # run without UART (read the JTAG mailbox only)
```

### Lowering the PL frequency (no bitstream rebuild needed)

```powershell
fpga\zedboard\scripts\bringup.cmd -PlClockMHz 50   # 50 MHz (1000/5/4); 66.67, 33.33, 25, 10... also work
```

After `ps7_post_config`, the script holds the PL in reset, changes the `FCLK0_CTRL (0xF8000170)` divider and then releases reset
([set_fclk0.tcl](scripts/set_fclk0.tcl)). A copy `program_zedboard_fclk.tcl` containing the hook is generated in the log folder;
the original file is not modified. Only frequencies ≤ 100 MHz are allowed, because timing is closed only at 100 MHz.
Note when reading results: the `PERF_CLK_HZ` register is a 100 MHz constant in the bitstream, so the `NPU HW (us)` column of the GEMM table
must be multiplied by `100/f`. `PL Cycles` and the MNIST times (measured with the ARM global timer) remain correct.

Logs are written to `reports/board_run/<timestamp>/`: `xsdb.log`, `uart.log`, `summary.json`
(results + hashes of the loaded artifacts). This is the evidence for closing gate `OPEN P2`.

## 3. Expected results

- XSDB prints `ZEDBOARD HARDWARE RESULT : PASS`, MLP 99/100, CNN 97/100, 0 mismatches, 4 IRQs.
- UART prints the GEMM benchmark table and then the results for 100 MNIST images.
- LEDs: `LD0` blinks (heartbeat), `LD4/LD5/LD6` flash while running, `LD2` Done, `LD3` must be off.

## 4. Part B: inference demo over JTAG (run after part A PASSes)

The separate firmware [`sw/zedboard_demo_app.c`](sw/zedboard_demo_app.c) (the regression ELF is unchanged) runs a loop:
stop at the `zb_demo_sync` breakpoint → XSDB writes a batch of images into non-cacheable DDR → the NPU runs MLP/CNN
(Turbo) + the CPU cross-checks bit-exactly → XSDB reads the results. XSDB only accesses memory while the CPU is halted.
Protocol: [`sw/zedboard_demo_protocol.h`](sw/zedboard_demo_protocol.h), server: [`scripts/demo_server.tcl`](scripts/demo_server.tcl).

```powershell
python fpga\zedboard\sw\build_demo_firmware.py --host      # build the demo ELF (+ the WSL simulation build)
fpga\zedboard\scripts\demo.cmd builtin                     # 100 images built into the firmware
fpga\zedboard\scripts\demo.cmd images seven.png digit_3.jpg  # your own digit images (white paper/black ink OK)
fpga\zedboard\scripts\demo.cmd mnist --count 10000         # the whole MNIST test set (~5 batches x 2048)
fpga\zedboard\scripts\demo.cmd --host mnist                # no board needed: simulation in WSL
```

**Digit drawing web page:** run `fpga\zedboard\scripts\web.cmd`; the browser opens http://127.0.0.1:8000.
Draw a digit; when the pen is lifted the image is sent over JTAG automatically; the round trip is about 0.1 s. The page shows the MLP/CNN predictions,
logits, the bit-exact flag and the NPU/CPU times. Each drawn image is saved to `reports/board_run/web_<time>_board/`.
Add `--host` to run without a board. Shortcuts: Enter to run, Esc to clear, keys 0–9 to choose the answer.
Press Ctrl+C to stop the server. Do not run it in parallel with `bringup.cmd` or `demo.cmd`, because they all use JTAG.

Options (placed before the mode name): `--nets mlp,cnn`, `--no-cpu-ref`, `--std` (the ABI 1.0 path instead of Turbo),
`--pl-mhz 50`, `--batch N`. Results: `reports/board_run/demo_<time>_<board|host>/` containing `results.csv`,
`summary.json`, `xsdb_demo.log` and the preprocessed images `pre_*.png`.

Host simulation results checked (20 November 2026): 100 built-in images MLP 99, CNN 97; **all 10,000 test images
MLP 97.45%, CNN 97.59%**, bit-exact 10,000/10,000 against the CPU. Times in `--host` mode are PC clock time, not board time.

## 4b. Robustness self-test (error paths, recovery, size limits)

```bat
python fpga\zedboard\sw\build_selftest_firmware.py
fpga\zedboard\scripts\selftest.cmd
```

This command loads the same bitstream but runs the separate ELF `zedboard_npu_selftest.elf`, taking about 10–30 s.
The test suite has 10 groups:
- G0: basic checks.
- G1: invalid MMIO accesses, SLVERR expected.
- G2: validation errors, error codes 1/2/3/4/9.
- G3: behavior while the NPU is BUSY.
- G4: soft reset in the middle of a job.
- G5: isolation, including ISOLATE, ACK, RECOVER, RELEASE.
- G6: limits M=1024, N=256, K=4096 and exactly 65,536 actions.
- G7: 40 random jobs.
- G8: extreme values.
- G9: GIC interrupts.

Results are saved in `reports/board_run/selftest_<time>/uart.log`; each test prints one `[PASS]` or `[FAIL]` line.
The firmware catches data aborts caused by SLVERR itself, so the "W ... (read-only)" lines that PASS mean the hardware correctly rejected the access.

To try it without a board (this firmware runs on the RTL through Verilator, about 1–3 minutes):
```bash
cd fpga/zedboard/sim/vp && cmake -S . -B ~/.cache/zb_vp_selftest_build && cmake --build ~/.cache/zb_vp_selftest_build --target zedboard_vp_selftest && ~/.cache/zb_vp_selftest_build/zedboard_vp_selftest
```

## 5. Troubleshooting

| Symptom | Common cause |
|---|---|
| `No Digilent/FTDI JTAG device` | Cable plugged into `J14` by mistake, charge-only cable, power off |
| `Cypress USB-UART present but no COM port` | Missing Cypress USB-Serial driver: Device Manager > Update driver (Windows Update) |
| `JTAG probe failed` | Wrong boot jumpers, Vivado HW Manager holding the cable, board needs a power cycle |
| `MAILBOX NOT INITIALIZED` | Firmware did not reach `main` (ps7_init DDR error): power cycle and rerun |
| `CPU EXCEPTION ... PC/FSR/FAR` | Abort in the firmware: look up the PC with `arm-none-eabi-addr2line -e sw/build/zedboard_npu_mnist.elf <PC>` |
| UART silent but XSDB PASS | Wrong COM port: use `-ComPort` |
| Hangs at `fpga -file` | Use another USB cable / a USB 2.0 port, power cycle |
