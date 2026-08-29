@echo off
title UPLOAD ALL AUTO - Facebook
echo ================================================
echo   UPLOAD OTOMATIS SEMUA VIDEO KE FACEBOOK
echo ================================================
echo.

:: Cek virtual environment
if not exist ".venv\Scripts\python.exe" (
    echo [!] Virtual environment belum terbentuk.
    echo     Jalankan INSTALL.bat terlebih dahulu.
    pause
    exit /b 1
)

:: Jalankan upload
".venv\Scripts\python.exe" upload_all_auto.py

echo.
echo ================================================
echo   SELESAI
echo ================================================
pause
