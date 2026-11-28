@echo off
setlocal
set "PYTHONIOENCODING=utf-8"
set "PYTHONDONTWRITEBYTECODE=1"
pushd "%~dp0"
if /I "%~1"=="test" goto test
if /I "%~1"=="console" goto console
if /I "%~1"=="build" goto build
if /I "%~1"=="benchmark" goto benchmark
if /I "%~1"=="check" goto check
start "" pythonw.exe "%~dp0app.py"
popd
exit /b 0
:test
python.exe test_app.py
goto done
:console
python.exe app.py
goto done
:build
wsl.exe -d Ubuntu --cd "%~dp0." -- python3 -u build_verified_simulator.py
goto done
:benchmark
wsl.exe -d Ubuntu --cd "%~dp0." -- python3 -u benchmark_suite.py
goto done
:check
for /f "usebackq delims=" %%p in ("%~dp0LATEST_BENCHMARK.txt") do python.exe benchmark_suite.py --check "%~dp0%%p/summary.json"
:done
set "app_exit=%errorlevel%"
popd
exit /b %app_exit%
