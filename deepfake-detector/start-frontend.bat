@echo off
echo ============================================
echo  VoiceShield AI - Frontend Setup
echo ============================================
echo.

REM Check Node.js
where node >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Node.js not found!
    echo Please install Node.js from: https://nodejs.org/
    echo After installation, re-run this script.
    pause
    exit /b 1
)

echo [OK] Node.js found: 
node --version

echo.
echo Installing dependencies...
cd /d "%~dp0client"
call npm install

echo.
echo ============================================
echo  Starting Frontend Dev Server...
echo ============================================
call npm run dev
