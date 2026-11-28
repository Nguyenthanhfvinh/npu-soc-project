@echo off
rem QuestaSim run for the ZedBoard 100 MHz NPU subsystem.
rem   run.cmd           batch: RTL + SVA + self-checking TB + X/Z monitor, writes build\zedboard.wlf
rem   run.cmd gui       same, with the waveform window open
rem   run.cmd view      open the waveform from the last batch run
rem   run.cmd selftest  inject one X on irq; PASSES only if the X monitor catches it
setlocal
pushd "%~dp0"
set "sim=vsim.exe"
where vsim.exe >nul 2>nul
if errorlevel 1 set "sim=C:\questasim64_10.7c\win64\vsim.exe"
set "mode=%~1"
if "%mode%"=="" set "mode=batch"
if /I "%mode%"=="gui" goto gui
if /I "%mode%"=="view" goto view
if /I "%mode%"=="batch" goto batch
if /I "%mode%"=="selftest" goto selftest
echo Usage: run.cmd [batch^|gui^|view^|selftest]
goto fail

:gui
"%sim%" -do questa.do
goto done

:view
if not exist build\zedboard.wlf (echo No build\zedboard.wlf yet - run "run.cmd" first.& goto fail)
"%sim%" -view build\zedboard.wlf -do "add wave -r /*"
goto done

:batch
set "NPU_XCHECK_SELFTEST="
"%sim%" -c -do questa.do > build_run.log 2>&1
set rc=%errorlevel%
type build_run.log | findstr /R /C:"PASS" /C:"FAIL" /C:"Error" /C:"SVA_TOTAL" /C:"SVA_FAILS" /C:"XCHECK"
if not "%rc%"=="0" goto fail
findstr /C:"PASS zedboard_subsys_tb" build_run.log >nul || goto fail
findstr /C:"SVA_FAILS=0" build_run.log >nul || goto fail
findstr /R /C:"SVA_TOTAL=0$" /C:"SVA_TOTAL=0 " build_run.log >nul && (echo No SVA assertions elaborated& goto fail)
findstr /C:"XCHECK PASS" build_run.log >nul || goto fail
findstr /R /C:"# \*\* Error" build_run.log >nul && goto fail
echo.
echo QUESTA PASS: TB self-check + SVA 0 failures + 0 X/Z events. Waveform: %~dp0build\zedboard.wlf
goto done

:selftest
set "NPU_XCHECK_SELFTEST=1"
"%sim%" -c -do questa.do > build_selftest.log 2>&1
set "NPU_XCHECK_SELFTEST="
type build_selftest.log | findstr /C:"SELFTEST" /C:"XCHECK"
findstr /C:"XCHECK FAIL" build_selftest.log >nul || (echo SELFTEST FAIL: injected X was NOT detected& goto fail)
echo SELFTEST PASS: X monitor detected the injected X on irq.
goto done

:fail
popd
exit /b 1
:done
popd
exit /b 0
