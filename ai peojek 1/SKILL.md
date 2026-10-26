# SKILL: Kliper Automation Expert

Skill ini memberikan pengetahuan mendalam tentang cara memelihara dan mengembangkan proyek Kliper.

## 🎥 Video Editing (MoviePy)
- Gunakan `CompositeVideoClip` untuk overlay teks.
- Selalu periksa durasi klip agar tidak melebihi 60 detik (Standar Shorts/TikTok).
- Pastikan audio disinkronkan dengan transkripsi Whisper.

## 🤖 AI Interaction
- Prompt untuk pemotongan video harus meminta JSON output.
- Gunakan `Regex JSON Extraction` untuk memproses jawaban AI agar tahan terhadap noise teks.

## 🌐 Browser Automation (Playwright)
- **Wait Strategies**: Gunakan `wait_until="domcontentloaded"` dan `wait_for_selector`.
- **Anti-Bot**: Gunakan profile asli dari `browser_profiles/` untuk menghindari tantangan verifikasi Google.
- **Upload Logic**: 
    1. Klik Create/Upload.
    2. Input file.
    3. Isi Metadata (Title, Desc).
    4. Set Audience (Not for kids).
    5. Navigasi ke Visibility -> Public.

## 🛠 Troubleshooting
- **Browser Freeze**: Pastikan tidak ada blocking call di main thread; gunakan `asyncio`.
- **Selector Fail**: Update selector di `yt_uploader.py` berdasarkan struktur HTML terbaru YouTube Studio.

## 📱 Telegram Bot (Notifikasi + AI Chatbot)
- **Fungsi**: Bot hanya untuk notifikasi otomatis + AI chatbot (bukan remote control).
- **File**: `telegram_bot.py` (bot utama), `notifier.py` (pengirim notifikasi).
- **Auto-start**: Bot otomatis aktif saat `Aiclipper.bat` dijalankan (start di background).
- **AI Chatbot**: Menggunakan `resilient_ai.py` dengan knowledge base dari README.md, MEMORY.md, SKILL.md, GEMINI.md.
- **Commands**: `/start`, `/help`, `/status`, atau pesan biasa untuk AI chatbot.
- **Setup**: Isi `TELEGRAM_BOT_TOKEN` dan `TELEGRAM_CHAT_ID` di `.env`.
- **Penting**: Semua fungsi utama (upload, klip, cleanup) hanya via Web UI/CMD. Bot TIDAK punya tombol remote control.

## 📈 Git & Documentation
- Update `MEMORY.md` setiap akhir sesi dengan ringkasan perubahan.
- Gunakan pesan commit yang deskriptif sesuai standar ECC.
- **ECC Standards**: Lihat `.agents/skills/ecc-standards/skill.md` untuk prinsip lengkap.
