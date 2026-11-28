@echo off
setlocal
set "PYTHONIOENCODING=utf-8"
pushd "%~dp0"
if /I "%~1"=="gui" goto gui
if /I "%~1"=="check" goto check
python.exe run.py
goto done
:gui
python.exe run.py --gui
goto done
:check
python.exe run.py --check
:done
set "build_exit=%errorlevel%"
popd
exit /b %build_exit%
