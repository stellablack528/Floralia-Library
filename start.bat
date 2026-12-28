@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
if defined FLORALIA_PYTHON goto configured
if exist ".venv\Scripts\python.exe" (
  set "FLORALIA_PYTHON=%CD%\.venv\Scripts\python.exe"
  goto configured
)
py -3.12 -c "import sys" >nul 2>&1
if not errorlevel 1 (
  py -3.12 -X utf8 scripts\start_full.py %*
  exit /b
)
python -c "import sys" >nul 2>&1
if not errorlevel 1 (
  python -X utf8 scripts\start_full.py %*
  exit /b
)
chcp 65001 >nul
echo 未找到 Python。请安装 Python 3.12，或把 FLORALIA_PYTHON 设为 Python 可执行文件路径。
exit /b 1
:configured
"%FLORALIA_PYTHON%" -X utf8 scripts\start_full.py %*
exit /b %ERRORLEVEL%
