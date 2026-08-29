@echo off
cls
title Klip & Upload Facebook (Video Penuh per Part) - Clipper
:: Pindah ke folder project ini sendiri agar portabel
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [-] ERROR: Virtual Environment ^(.venv^) tidak ditemukan di folder ini!
    pause
    exit /b
)

echo.
echo ============================================================
echo   KLIP BATCH FB - Video Penuh Dipotong per Part ^(800 detik default^)
echo   Sumber video ditulis di bawah frame ^(aman hak cipta^)
echo   Upload otomatis ke Facebook satu per satu
echo ============================================================
echo.
set /p URL_LINK=Masukkan link YouTube: 
if "%URL_LINK%"=="" (
    echo.
    echo [-] Link kosong. Program dibatalkan.
    pause
    exit /b
)

".venv\Scripts\python.exe" batch_clipper_fb.py "%URL_LINK%"

pause
