@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"
title ZSA Archive Studio

rem ---- 1) locate a real Python 3 interpreter (skip the Windows Store stub) ----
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
  echo ============================================================
  echo  [ERROR] Python 3.9+ not found on this computer.
  echo ============================================================
  echo  Fix:
  echo   1^) Install Python 3.11 or 3.12 from https://www.python.org/downloads/
  echo   2^) Tick "Add python.exe to PATH" during setup.
  echo   3^) Double-click this file again.
  echo  Details: see the .md readme in this folder.
  echo ============================================================
  echo.
  pause
  exit /b 1
)

echo Using Python: %PY%
echo Starting ZSA Archive Studio ... keep this window open.
echo.
%PY% launcher.py %*
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" (
  echo.
  echo [ERROR] Exit code %RC% - see the startup log .txt in this folder.
  pause
)
endlocal
