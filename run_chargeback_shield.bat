@echo off
REM One-click launcher for Chargeback Shield (Windows).
REM First run: creates a virtual environment, installs packages, trains the model (a few minutes).
REM Later runs: starts straight away. Close this window to stop the app.
title Chargeback Shield
cd /d "%~dp0"

set PY=
for %%V in (3.12 3.11 3.10 3.13) do (
  if not defined PY (
    py -%%V -c "import sys" >nul 2>&1 && set PY=py -%%V
  )
)
if not defined PY (
  python -c "import sys; assert (3,10) <= sys.version_info[:2] <= (3,13)" >nul 2>&1 && set PY=python
)
if not defined PY (
  echo.
  echo Python 3.10 - 3.13 was not found. Install Python 3.12 from https://www.python.org/downloads/
  echo ^(tick "Add python.exe to PATH"^), then run this file again.
  pause
  exit /b 1
)
echo Using: %PY%

if not exist ".venv\Scripts\python.exe" (
  echo [1/4] Creating virtual environment...
  %PY% -m venv .venv || goto :fail
)
set VPY=.venv\Scripts\python.exe

if not exist ".venv\installed.ok" (
  echo [2/4] Installing packages - this takes a few minutes the first time...
  "%VPY%" -m pip install --upgrade pip >nul
  "%VPY%" -m pip install -r requirements.txt || goto :fail
  echo ok> ".venv\installed.ok"
)

if not exist "reports\model.joblib" (
  echo [3/4] Training the model and generating reports...
  "%VPY%" -m scripts.train || goto :fail
  "%VPY%" -m scripts.evaluate_packets || goto :fail
  "%VPY%" -m scripts.merchant_rollup || goto :fail
)

echo [4/4] Starting Chargeback Shield at http://localhost:8000  (close this window to stop)
start "" cmd /c "timeout /t 6 >nul & start http://localhost:8000"
"%VPY%" -m uvicorn src.api:app --host 127.0.0.1 --port 8000
goto :eof

:fail
echo.
echo Something went wrong - scroll up to see the error, or send a screenshot of this window.
pause
