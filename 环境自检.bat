@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"
title ZSA Environment Check

set "PY="
where py >nul 2>nul && (
  py -3 -c "import sys" >nul 2>nul && set "PY=py -3"
)
if not defined PY (
  where python >nul 2>nul && (
    python -c "import sys" >nul 2>nul && set "PY=python"
  )
)
if not defined PY (
  for %%D in (
    "%LOCALAPPDATA%\Programs\Python\Python313"
    "%LOCALAPPDATA%\Programs\Python\Python312"
    "%LOCALAPPDATA%\Programs\Python\Python311"
    "%LOCALAPPDATA%\Programs\Python\Python310"
    "C:\Python313" "C:\Python312" "C:\Python311" "C:\Python310" "C:\Python39"
    "C:\Program Files\Python313" "C:\Program Files\Python312" "C:\Program Files\Python311"
  ) do (
    if not defined PY if exist "%%~D\python.exe" set "PY=%%~D\python.exe"
  )
)

if not defined PY (
  echo [ERROR] Python 3.9+ not found. Install it from https://www.python.org/downloads/
  pause
  exit /b 1
)

%PY% launcher.py --check
echo.
echo Report saved to the startup log .txt in this folder.
pause
endlocal
