@echo off
rem Open the ZedBoard 100 MHz NPU SoC in the Vivado 2025.1 GUI.
rem   open_vivado.cmd           open the project (sources, constraints, runs)
rem   open_vivado.cmd bd        open the project and the block design (PS7 + NPU + AXI interconnects)
rem   open_vivado.cmd routed    open the routed checkpoint: timing summary + device layout (no project needed)
setlocal
set "vivado=C:\Xilinx\2025.1\Vivado\bin\vivado.bat"
if not exist "%vivado%" set "vivado=vivado.bat"
set "mode=%~1"
if "%mode%"=="" set "mode=project"
set "here=%~dp0"
set "logdir=%here%..\build\gui_logs"
if not exist "%logdir%" mkdir "%logdir%"
pushd "%logdir%"
rem Outer "" pair is stripped by cmd /c, keeping the quoted .bat path and quoted .tcl path intact.
start "Vivado ZedBoard NPU" /min cmd /c ""%vivado%" -mode gui -source "%here%open_vivado.tcl" -tclargs %mode% -log vivado_gui.log -journal vivado_gui.jou"
echo Vivado is starting (30-60 s). Log: %logdir%\vivado_gui.log
popd
endlocal
