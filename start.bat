@echo off
chcp 65001 >nul
setlocal
title Web to A4 Word - Local Console
set "PY=python"
where python >nul 2>&1
if errorlevel 1 (
  echo Python was not found. Install Python 3.11 or newer, or use the portable ZIP.
  pause
  exit /b 1
)
echo Starting local console, browser will open automatically...
echo Keep this window open. Close it to stop the service.
echo.
"%PY%" "%~dp0server.py"
pause
