@echo off
chcp 65001 >nul
setlocal
set "PY=python"
where python >nul 2>&1
if errorlevel 1 (
  echo Python was not found. Install Python 3.11 or newer, or use the portable ZIP.
  pause
  exit /b 1
)
if "%~1"=="" (
  echo Usage: web2docx.bat URL-or-local.html [-o output.docx]
  echo Example: web2docx.bat "http://www.qnyzh.cn/jcjyx/xwzx/xbdt/202612/t20261224_91236521.html"
  echo Output goes to the out folder, using the A4 reference template.
  pause
  exit /b 0
)
"%PY%" "%~dp0web2docx.py" %*
if errorlevel 1 pause
