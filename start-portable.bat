@echo off
chcp 65001 >nul
setlocal
title Web2A4 Portable
set "PATH=%~dp0runtime\node;%~dp0runtime\python;%PATH%"
if not exist "%~dp0runtime\python\python.exe" (
  echo Portable runtime is missing. Use start.bat with Python and Node.js installed.
  pause
  exit /b 1
)
echo Starting local console. Keep this window open.
echo Browser: http://127.0.0.1:8765/web
"%~dp0runtime\python\python.exe" "%~dp0server.py"
pause
