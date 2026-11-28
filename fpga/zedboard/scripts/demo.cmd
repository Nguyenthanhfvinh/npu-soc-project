@echo off
rem ZedBoard NPU interactive demo over JTAG (part B). Examples:
rem   fpga\zedboard\scripts\demo.cmd builtin                    100 images compiled into firmware
rem   fpga\zedboard\scripts\demo.cmd images my_digit.png        your own PNG/JPG digits
rem   fpga\zedboard\scripts\demo.cmd mnist --count 10000        full MNIST test set
rem   fpga\zedboard\scripts\demo.cmd --host builtin             no board: WSL host emulation
rem Options before the mode: --nets mlp,cnn  --no-cpu-ref  --std  --pl-mhz 50  --batch 1000
python "%~dp0..\sw\demo\zedboard_demo.py" %*
exit /b %ERRORLEVEL%
