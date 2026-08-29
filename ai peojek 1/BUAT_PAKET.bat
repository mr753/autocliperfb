@echo off
title AI Clipper - Buat Paket Distribusi (ZIP)
:: Berpindah ke folder proyek ini sendiri agar portabel
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [-] Virtual Environment tidak ditemukan. Jalankan INSTALL.bat dulu.
    pause
    exit /b
)

".venv\Scripts\python.exe" buat_paket.py

echo.
pause
