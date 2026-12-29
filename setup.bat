@echo off
chcp 65001 >nul
setlocal
title Web2A4 Setup
where python >nul 2>&1
if errorlevel 1 (
  echo Python was not found. Install Python 3.11 or newer first.
  pause
  exit /b 1
)
where node >nul 2>&1
if errorlevel 1 (
  echo Node.js was not found. Install Node.js 20 or newer first.
  pause
  exit /b 1
)
python -m pip install -r "%~dp0requirements.txt"
if errorlevel 1 goto failed
pushd "%~dp0browser-tools"
call npm install
if errorlevel 1 goto failed
popd
if not exist "%~dp0tools\pandoc-3.15\pandoc.exe" (
  echo.
  echo Pandoc was not found. Word conversion needs tools\pandoc-3.15\pandoc.exe.
  echo The portable ZIP already includes Pandoc.
)
echo.
echo Setup completed. Run start.bat to launch.
pause
exit /b 0
:failed
popd
echo.
echo Setup failed. Please check the messages above.
pause
exit /b 1
