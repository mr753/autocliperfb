@echo off
cls
title Pilih Tujuan Upload - Clipper
:: Pindah ke folder project ini sendiri agar portabel
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [-] ERROR: Virtual Environment ^(.venv^) tidak ditemukan di folder ini!
    pause
    exit /b
)

".venv\Scripts\python.exe" upload_pilih_tujuan.py

pause
