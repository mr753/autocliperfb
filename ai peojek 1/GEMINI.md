# Kliper v3.1 - Project Instructions (ECC Standards)

Ini adalah panduan utama untuk proyek Kliper. Setiap perubahan kode atau interaksi harus mematuhi standar berikut.

**📌 ECC Skill**: Prinsip ECC lengkap ada di `.agents/skills/ecc-standards/skill.md` — otomatis dimuat oleh Freebuff setiap kali aktif.

## 🛠 Tech Stack & Environment
- **Bahasa**: Python 3.12 (Virtual Env: `.venv`)
- **Library Utama**: `MoviePy` (Video Editing), `Playwright` (Async Automation), `Whisper` (Transkripsi), `yt-dlp` (Downloader).
- **OS**: Windows (Path menggunakan backslash `\\` atau forward slash `/` yang konsisten).

## 📜 Coding Standards (ECC-Native)
- **Conventional Commits**: Gunakan prefix `feat:`, `fix:`, `refactor:`, `docs:`, `chore:`.
- **Atomic Operations**: Fungsi harus kecil, fokus pada satu tugas (SRP).
- **Fallback Logic**: Selalu sediakan fallback (misal: `create_text_clip_fallback` jika ImageMagick tidak ada).
- **Async First**: Untuk otomasi browser (Playwright), gunakan `async/await`.
- **Safe Persistence**: Simpan progres di `clipper_progress.json` dan log di `automation_run.log`.

## 📂 Project Structure
- `viral_clipper.py`: Logika utama pemotongan video & AI extraction.
- `yt_uploader.py`: Pengunggah YouTube (Playwright).
- `social_uploader.py`: Pengunggah FB/IG/TikTok.
- `browser_profiles/`: Sesi login browser (JANGAN DIHAPUS).
- `automasi/`: Folder output untuk video siap upload.

## 🛡 Security & Reliability
- **Secrets**: Jangan pernah hardcode API Key atau kredensial. Gunakan `.env` jika perlu.
- **Browser Context**: Gunakan `launch_persistent_context` untuk menjaga sesi login.
- **Selector Robustness**: Gunakan multi-strategy selectors (ID, Text, CSS) karena UI YouTube sering berubah.

## 🚀 Workflow
1. **Plan**: Jelaskan strategi sebelum mengubah file besar.
2. **Reproduce**: Untuk bug fix, pastikan masalah bisa direproduksi.
3. **Verify**: Jalankan script pengetesan atau verifikasi manual sebelum finalisasi.

---
*Instruksi ini dimuat otomatis oleh Gemini CLI.*
