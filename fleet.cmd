@echo off
setlocal
cd /d "%~dp0"
set "PY=.venv-traffic\Scripts\python.exe"
if /i "%~1"=="setup" goto setup
if not exist "%PY%" (
  echo Run fleet.cmd setup first.
  exit /b 1
)
set "PATH=%CD%\.venv-traffic\Scripts;%PATH%"
"%PY%" tools/v7_fleet.py %*
exit /b %errorlevel%

:setup
if not exist "%PY%" py -3.11 -m venv .venv-traffic
if not exist "%PY%" exit /b 1
"%PY%" -m pip install -r requirements-ci.txt
if errorlevel 1 exit /b 1
"%PY%" -m pip check
exit /b %errorlevel%
