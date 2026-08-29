@echo off
setlocal
title AI Clipper - Instalasi (sekali saja)
:: Berpindah ke folder proyek ini sendiri agar portabel
cd /d "%~dp0"

echo ============================================================
echo    AI CLIPPER - INSTALLER  (cukup jalankan SEKALI)
echo ============================================================
echo.
echo  Proses ini: cek Python -^> buat venv -^> pasang dependensi
echo  (5-15 menit pertama kali) -^> pasang Chromium -^> verifikasi.
echo.

:: 1) Cari Python (python, lalu py -3)
set "PYCMD="
where python >nul 2>nul && set "PYCMD=python"
if not defined PYCMD (
    py -3 --version >nul 2>nul && set "PYCMD=py -3"
)
if not defined PYCMD (
    echo.
    echo  [!] Python tidak ditemukan di komputer ini.
    echo      Install dulu Python 3.11 atau 3.12 dari:
    echo          https://www.python.org/downloads/
    echo      PENTING: centang "Add Python to PATH" saat instalasi.
    echo.
    echo      Setelah Python terpasang, jalankan INSTALL.bat lagi.
    echo.
    pause
    exit /b 1
)
echo  [OK] Python ditemukan: 
%PYCMD% --version

:: 2) Buat virtual environment bila belum ada
if not exist ".venv\Scripts\python.exe" (
    echo.
    echo  [*] Membuat virtual environment (.venv)...
    %PYCMD% -m venv .venv
    if errorlevel 1 (
        echo  [-] Gagal membuat venv. Coba jalankan lagi sebagai Administrator.
        pause
        exit /b 1
    )
) else (
    echo  [=] .venv sudah ada, dipakai ulang.
)

set "VPY=%~dp0.venv\Scripts\python.exe"

:: 3) Upgrade pip + torch CPU (lebih ringan dari versi CUDA) + dependensi
echo.
echo  [*] Meng-upgrade pip...
"%VPY%" -m pip install --upgrade pip >nul 2>nul

echo  [*] Memasang PyTorch (versi CPU, hemat bandwidth)...
"%VPY%" -m pip install torch --index-url https://download.pytorch.org/whl/cpu
if errorlevel 1 (
    echo  [!] Gagal memasang torch dari server resmi. Mencoba via PyPI biasa...
    "%VPY%" -m pip install torch
)

echo  [*] Memasang dependensi inti dari requirements.txt...
"%VPY%" -m pip install -r requirements.txt
if errorlevel 1 (
    echo.
    echo  [-] Instalasi dependensi GAGAL. Cek koneksi internet, lalu coba lagi.
    pause
    exit /b 1
)

:: 4) Chromium Playwright (fallback bila Google Chrome tidak terpasang)
echo.
echo  [*] Memasang Chromium Playwright (fallback browser)...
"%VPY%" -m playwright install chromium
if errorlevel 1 (
    echo  [!] Peringatan: Chromium gagal dipasang.
    echo      Program tetap bisa dipakai jika Google Chrome sudah terpasang.
)

:: 5) Buat file .env dari contoh bila belum ada
if not exist ".env" (
    if exist ".env.example" (
        copy /y ".env.example" ".env" >nul
        echo.
        echo  [*] File .env dibuat dari .env.example
        echo      PENTING: buka file .env dan isi minimal SATU API key:
        echo      (GROQ_API_KEY paling mudah - gratis di console.groq.com/keys)
        echo.
    )
)

:: 6) Verifikasi
echo.
echo  ============================================================
echo   MEMERIKSA INSTALASI...
echo  ============================================================
"%VPY%" cek_instalasi.py
set RC=%errorlevel%

echo.
if "%RC%"=="0" (
    echo.
    echo  [SELESAI] INSTALASI BERHASIL!
    echo     Jalankan  Aiclipper.bat  untuk menjalankan program.
) else (
    echo.
    echo  [!] Ada ERROR di atas. Perbaiki sesuai catatan [ERROR],
    echo      lalu jalankan INSTALL.bat lagi.
)
echo.
pause
endlocal
