@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
set "PYTHONIOENCODING=utf-8"
"..\work\venv\Scripts\python.exe" -B -u "judge_api\control.py" stop
pause
