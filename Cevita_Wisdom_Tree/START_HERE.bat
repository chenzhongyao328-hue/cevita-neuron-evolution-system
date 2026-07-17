@echo off
setlocal
cd /d "%~dp0"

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

if not defined CEVITA_PY (
  echo Python was not found. Opening the prebuilt Cevita wisdom tree page if it exists.
  call "%~dp0Open_Cevita_Wisdom_Tree.bat"
  pause
  exit /b 0
)

%CEVITA_PY% cevita_wisdom_tree.py evolve --seed --cycles 3
call "%~dp0Open_Cevita_Wisdom_Tree.bat"
%CEVITA_PY% self_check.py
%CEVITA_PY% tester_acceptance.py
pause
