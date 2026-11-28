@echo off
setlocal
pushd "%~dp0"
set "mode=%~1"
if "%mode%"=="" set "mode=all"
if /I "%mode%"=="gui" goto gui
if /I "%mode%"=="questa" goto questa
if /I "%mode%"=="benchmark" goto benchmark
if /I "%mode%"=="check" goto check
if /I "%mode%"=="all" goto questa
echo Usage: run.cmd [all^|gui^|questa^|benchmark^|check]
goto fail

:find_questa
set "sim=vsim.exe"
where vsim.exe >nul 2>nul
if errorlevel 1 set "sim=C:\questasim64_10.7c\win64\vsim.exe"
exit /b 0

:gui
call :find_questa
"%sim%" -do questa.do
if errorlevel 1 goto fail
goto done

:questa
call :find_questa
"%sim%" -c -do questa.do
if errorlevel 1 goto fail
if /I "%mode%"=="questa" goto done

:benchmark
wsl.exe -d Ubuntu --cd "%~dp0." -- python3 run_benchmark.py
if errorlevel 1 goto fail
goto check

:check
python.exe check_results.py
if errorlevel 1 goto fail
goto done

:fail
popd
exit /b 1
:done
popd
exit /b 0
