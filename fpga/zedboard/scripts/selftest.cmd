@echo off
rem ZedBoard NPU robustness self-test (error paths, soft reset, isolation, size limits). Usage:
rem   fpga\zedboard\scripts\selftest.cmd                 preflight + program + run + capture logs
rem   fpga\zedboard\scripts\selftest.cmd -PreflightOnly   only check tools / cables / JTAG
rem Build first: python fpga\zedboard\sw\build_selftest_firmware.py
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0bringup_zedboard.ps1" -Selftest %*
exit /b %ERRORLEVEL%
