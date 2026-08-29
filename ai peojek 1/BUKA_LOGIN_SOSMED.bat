@echo off
cls
title Pusat Login Sosial Media - Automation
:: Pindah ke folder project ini sendiri agar portabel (tidak bergantung path hardcoded)
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [-] ERROR: Virtual Environment ^(.venv^) tidak ditemukan di folder ini!
    pause
    exit /b
)

".venv\Scripts\python.exe" login_manager.py

pause