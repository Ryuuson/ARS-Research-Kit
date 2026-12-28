@echo off
setlocal
chcp 65001 >nul
pushd "%~dp0..\.."
set "PY=py -3"
%PY% -c "import sys;sys.exit(sys.version_info[:2] < (3,10))" >nul 2>&1
if errorlevel 1 set "PY=python"
%PY% -c "import sys;sys.exit(sys.version_info[:2] < (3,10))" >nul 2>&1
if errorlevel 1 (
  echo 请安装 Python 3.10 或更高版本，推荐 3.12。https://www.python.org/downloads/
  popd
  pause
  exit /b 1
)
%PY% -B -X utf8 install.py install
set "RC=%errorlevel%"
popd
pause
exit /b %RC%
