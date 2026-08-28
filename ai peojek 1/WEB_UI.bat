@echo off
cls
title "AI Clipper — Web Dashboard"
cd /d "%~dp0"

echo ===================================================
echo   AI CLIPPER — WEB DASHBOARD
echo   Buka browser: http://localhost:5000
echo   Tekan Ctrl+C untuk berhenti
echo ===================================================
echo.

:: Install flask + socketio jika belum ada
rem CATATAN: gunakan 'rem' (bukan '::') untuk komentar di dalam blok if
".venv\Scripts\python.exe" -c "import flask" >nul 2>&1
if errorlevel 1 (
    rem Gunakan 'rem' untuk komentar agar tidak merusak parsing blok if
    echo [INSTALL] Menginstall Flask + SocketIO...
    ".venv\Scripts\pip.exe" install flask flask-socketio --quiet
    echo.
)

:: Jalankan web server
echo [START] Memulai Web Dashboard...
echo.
".venv\Scripts\python.exe" web.py

pause
