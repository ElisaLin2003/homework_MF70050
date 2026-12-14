@echo off
setlocal
cd /d "%~dp0"
if not exist "..\work\venv\Scripts\pythonw.exe" (
  echo Please keep outputs and work together.
  pause
  exit /b 1
)
start "" /b "..\work\venv\Scripts\pythonw.exe" -B "judge_api\control.py" copy
