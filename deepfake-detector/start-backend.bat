@echo off
echo ============================================
echo  VoiceShield AI - Backend Server
echo ============================================
echo.
cd /d "%~dp0"

REM Check Python venv
if not exist ".venv\Scripts\python.exe" (
    echo [INFO] Creating virtual environment...
    python -m venv .venv
    echo [INFO] Installing dependencies...
    .venv\Scripts\python.exe -m pip install -r server\requirements.txt
)

echo [OK] Starting FastAPI server on http://localhost:8000
echo [OK] API docs available at: http://localhost:8000/docs
echo.
.venv\Scripts\python.exe run.py
