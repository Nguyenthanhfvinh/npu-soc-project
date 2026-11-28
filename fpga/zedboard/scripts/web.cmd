@echo off
rem ZedBoard NPU web demo: draw digits in the browser, inference on the board over JTAG.
rem   web.cmd            (board)      web.cmd --host   (WSL emulation)      web.cmd --port 8080
python "%~dp0..\sw\demo\zedboard_web.py" %*
