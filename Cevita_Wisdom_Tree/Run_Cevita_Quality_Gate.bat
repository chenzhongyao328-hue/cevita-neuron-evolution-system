@echo off
setlocal
cd /d "%~dp0"

where python >nul 2>nul
if %errorlevel%==0 (
  set "CEVITA_PY=python"
) else (
  where py >nul 2>nul
  if %errorlevel%==0 (
    set "CEVITA_PY=py -3"
  ) else (
    echo Python was not found. Install Python 3.10+ or add it to PATH.
    pause
    exit /b 1
  )
)

%CEVITA_PY% quality_gate.py --source-tree --require-package
pause
