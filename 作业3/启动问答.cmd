@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    py -3.11 -m venv .venv
    if errorlevel 1 goto failed
)
set "PY=.venv\Scripts\python.exe"
"%PY%" -c "import pymupdf,numpy,requests,onnxruntime,tokenizers" >nul 2>nul
if errorlevel 1 (
    "%PY%" -m pip install -r requirements.txt
    if errorlevel 1 goto failed
)
"%PY%" launch.py
if errorlevel 1 goto failed
exit /b 0
:failed
echo Please check Python 3.11, network access and the error above.
pause
exit /b 1