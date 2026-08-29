@echo off
title AI Clipper — Telegram Bot
echo ============================================================
echo   AI CLIPPER — TELEGRAM BOT
echo   Notifikasi + AI Chatbot
echo ============================================================
echo.
echo   Fitur:
echo   - Notifikasi otomatis (upload, error, sesi baru)
echo   - AI Chatbot (tanya tentang program)
echo.
echo   Pastikan .env sudah diisi:
echo     TELEGRAM_BOT_TOKEN=your_token
echo     TELEGRAM_CHAT_ID=your_chat_id
echo.
echo   Kirim pesan apa saja untuk bertanya tentang program!
echo ============================================================
echo.

:: Pindah ke folder project
cd /d "%~dp0"

:: Jalankan bot
.venv\Scripts\python.exe telegram_bot.py

echo.
echo Bot dihentikan.
pause
