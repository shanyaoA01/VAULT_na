@echo off
setlocal
set "PYTHONUTF8=1"
cd /d "%~dp0"

set "PY="
where py >nul 2>nul
if not errorlevel 1 set "PY=py -3"
if not defined PY (
  where python >nul 2>nul
  if not errorlevel 1 set "PY=python"
)
if not defined PY if exist "C:\Program Files\Python313\python.exe" set "PY=C:\Program Files\Python313\python.exe"
if not defined PY if exist "%LOCALAPPDATA%\Programs\Python\Python313\python.exe" set "PY=%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
if not defined PY (
  echo Python 3.9+ was not found. Please install Python and try again.
  pause
  exit /b 1
)

%PY% "%~dp0tools\launch_windows.py" %*
set "CODE=%ERRORLEVEL%"
if not "%CODE%"=="0" (
  echo.
  pause
  exit /b %CODE%
)
ping -n 3 127.0.0.1 >nul
exit /b 0
