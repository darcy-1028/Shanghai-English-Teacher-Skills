@echo off
setlocal
chcp 65001 >nul
pushd "%~dp0" || exit /b 1
set PYTHONUTF8=1
where py >nul 2>&1
if errorlevel 1 goto python
py -3 -B install.py --target codex
goto done
:python
python -B install.py --target codex
:done
set "rc=%errorlevel%"
if "%rc%"=="1" echo Check Python 3.10+ and the messages above.
popd
pause
exit /b %rc%
