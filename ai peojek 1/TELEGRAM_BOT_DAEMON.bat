@echo off
title AI Clipper — Telegram Bot + Daemon
echo ============================================================
echo   AI CLIPPER — TELEGRAM BOT + DAEMON
echo   Bot Notifikasi/AI + Upload Daemon
echo ============================================================
echo.
echo   Fitur:
echo   - Notifikasi otomatis dari program
echo   - AI Chatbot (tanya tentang program)
echo   - Upload daemon auto-resume
echo.
echo   Buka Telegram → Kirim pesan untuk bertanya!
echo ============================================================
echo.

:: Pindah ke folder project
cd /d "%~dp0"

:: Jalankan bot + daemon
.venv\Scripts\python.exe telegram_bot.py --daemon

echo.
echo Bot + Daemon dihentikan.
pause
