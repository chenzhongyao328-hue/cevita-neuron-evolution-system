@echo off
setlocal
cd /d "%~dp0"

set "HTML=%~dp0runtime\exports\cevita_wisdom_tree.html"
set "CEVITA_PY="

if exist "D:\python\python.exe" (
  set "CEVITA_PY=D:\python\python.exe"
)

if not defined CEVITA_PY (
  where python >nul 2>nul
  if %errorlevel%==0 (
    set "CEVITA_PY=python"
  )
)

if not defined CEVITA_PY (
  where py >nul 2>nul
  if %errorlevel%==0 (
    set "CEVITA_PY=py -3"
  )
)

if defined CEVITA_PY (
  %CEVITA_PY% cevita_wisdom_tree.py export
)

if exist "%HTML%" (
  start "" "%HTML%"
  exit /b 0
) else (
  echo Cevita wisdom tree page was not generated, and no prebuilt page was found.
  echo Install Python 3.10+ or ask Cevita to rebuild the package with runtime exports.
  exit /b 1
)
