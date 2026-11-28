@echo off
rem ZedBoard Zynq-7020 Pre-Bring-Up SystemC Virtual Platform Launcher
rem   run.cmd            Run both SystemC TLM-2.0 VP (100 MNIST + GEMM sweep) and SystemC+RTL Co-Sim VP
rem   run.cmd tlm        Run fast SystemC TLM-2.0 VP only (< 1s for 100 MNIST images)
rem   run.cmd rtl        Run cycle-accurate SystemC + Verilator (--sc) RTL Co-Sim VP
rem   run.cmd sc302      Run with SystemC 3.0.2 (/usr) instead of default SystemC 2.3.4 (/opt/systemc-2.3.4)
setlocal
pushd "%~dp0"
set "mode=%~1"
if "%mode%"=="" set "mode=all"

if /I "%mode%"=="all" (
    python run_vp.py --engine all
    goto done
)
if /I "%mode%"=="tlm" (
    python run_vp.py --engine tlm
    goto done
)
if /I "%mode%"=="rtl" (
    python run_vp.py --engine rtl
    goto done
)
if /I "%mode%"=="cosim" (
    python run_vp.py --engine rtl
    goto done
)
if /I "%mode%"=="sc302" (
    python run_vp.py --engine all --systemc-home /usr
    goto done
)

echo Usage: run.cmd [all^|tlm^|rtl^|sc302]
popd
exit /b 1

:done
set rc=%errorlevel%
popd
exit /b %rc%
