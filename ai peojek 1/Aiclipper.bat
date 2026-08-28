@echo off
cls
title "AI Clipper (poject-clipper) - Klip & Upload Reels FB"

:: Pindah ke folder project agar tidak salah lokasi
cd /d "%~dp0"

:: ===== ANTI-SLEEP: Mencegah Windows sleep saat program berjalan =====
echo [ANTI-SLEEP] Mengaktifkan pencegahan sleep...
powercfg /change standby-timeout-ac 0 >nul 2>&1
powercfg /change standby-timeout-dc 0 >nul 2>&1
powercfg /change hibernate-timeout-ac 0 >nul 2>&1
powercfg /change hibernate-timeout-dc 0 >nul 2>&1
echo [ANTI-SLEEP] Windows Sleep DIMATIKAN - program aman saat laptop terkunci!
echo.

:: ===== TELEGRAM BOT: Auto-start di background =====
:: CATATAN: gunakan 'rem' (bukan '::') untuk komentar di dalam blok if,
:: karena '::' bisa merusak parsing blok if/else di batch.
if exist ".env" (
    findstr /C:"TELEGRAM_BOT_TOKEN=" .env >nul 2>&1
    if not errorlevel 1 (
        rem Bunuh bot Telegram lama yang masih jalan (cegah 409 Conflict saat polling)
        powershell -NoProfile -NonInteractive -Command "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object { $_.CommandLine -like '*telegram_bot*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }" >nul 2>&1
        echo [TELEGRAM] Memulai bot notifikasi + AI chatbot di background...
        start "" /B ".venv\Scripts\python.exe" telegram_bot.py
        timeout /t 2 >nul
        echo [TELEGRAM] Bot aktif! Notifikasi akan masuk otomatis.
        echo.
    ) else (
        echo [TELEGRAM] Bot belum dikonfigurasi ^(isi TELEGRAM_BOT_TOKEN di .env^)
        echo.
    )
) else (
    echo [TELEGRAM] File .env tidak ditemukan.
    echo.
)

:: ===== MAIN PROGRAM =====
echo ===================================================
echo     PROGRAM CLIPPER (poject-clipper)
echo     Khusus Facebook Reels
echo ===================================================
echo.
set /p YT_LINK="Masukkan Link YouTube Anda: "
echo.

echo [+] Sistem Auto-Split Aktif (Tanpa Latensi AI)
echo [+] Menjalankan Program Clipper (batch_clipper_fb.py)...
echo ===================================================

:: Menjalankan program menggunakan Python dari virtual environment
:: 'call' agar Ctrl+C tidak membunuh batch script ini
:: atexit di Python juga menjadi backup untuk mengembalikan sleep
call ".venv\Scripts\python.exe" batch_clipper_fb.py "%YT_LINK%"
set CLIP_EXIT=%ERRORLEVEL%

echo.
echo ===================================================
echo [+] Proses Pemotongan Selesai! (Exit code: %CLIP_EXIT%)
echo ===================================================
echo.

:: Jika clipper error, skip ke cleanup
if %CLIP_EXIT% neq 0 (
    echo [!] Program mengalami error - silakan cek log di atas.
    goto :cleanup
)

echo [PENGINGAT]: Pastikan kamu sudah memperbarui sesi login 
echo             menggunakan BUKA_LOGIN_SOSMED.bat jika cookies kedaluwarsa.
echo.
set /p CHOICE="Ingin upload klip ke Facebook secara otomatis? (y/n): "

if /i "%CHOICE%"=="y" (
    echo.
    echo [+] Memulai Proses Upload ke Facebook...
    echo [+] Pastikan tidak menutup browser yang akan terbuka secara otomatis.
    echo.
    call ".venv\Scripts\python.exe" auto_upload_trigger.py
    set UPLOAD_EXIT=%ERRORLEVEL%
    if %UPLOAD_EXIT% neq 0 (
        echo [!] Upload mengalami error - silakan cek log.
    )
) else (
    echo.
    echo [+] Upload dibatalkan. File klip tersimpan di folder: automasi
)

:cleanup
:: ===== ANTI-SLEEP: KEMBALIKAN SETTING SLEEP (SELALU JALAN) =====
echo.
echo [ANTI-SLEEP] Mengembalikan setting sleep Windows...
powercfg /change standby-timeout-ac 15 >nul 2>&1
powercfg /change standby-timeout-dc 10 >nul 2>&1
powercfg /change hibernate-timeout-ac 15 >nul 2>&1
powercfg /change hibernate-timeout-dc 10 >nul 2>&1
echo [ANTI-SLEEP] Setting sleep dikembalikan ke normal.
echo.
echo ===================================================
echo [+] Sesi Eksekusi Selesai!
echo ===================================================
echo.
pause
