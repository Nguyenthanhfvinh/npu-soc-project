@echo off
rem ZedBoard one-click bring-up. Usage:
rem   fpga\zedboard\scripts\bringup.cmd               preflight + program + run + capture logs
rem   fpga\zedboard\scripts\bringup.cmd -PreflightOnly only check tools / cables / JTAG
rem   fpga\zedboard\scripts\bringup.cmd -ComPort COM7  force UART port
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0bringup_zedboard.ps1" %*
exit /b %ERRORLEVEL%
