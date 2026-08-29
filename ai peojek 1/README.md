# 🎬 AI Clipper — Podcast Auto-Clipper & Social Uploader

Program CLI untuk memotong video YouTube secara otomatis menggunakan AI dan
mengunggahnya ke **Facebook Reels**.

---

## ✨ Fitur

| Fitur | Keterangan |
|---|---|
| **Auto-Split** | `batch_clipper_fb.py <url>` → video penuh dipotong berurutan (120 dtk/part) |
| **Upload Otomatis** | Part diterbitkan satu per satu ke **FB & IG** secara berurutan |
| **Anti Video Terlewat** | Retry otomatis per platform; file gagal tetap di `automasi/` & dikerjakan lagi sesi berikutnya |
| **Anti Double-Post** | Platform yang sudah sukses tidak pernah di-upload ulang |
| **Pembersihan Otomatis** | File proyek yang 100% ter-upload dibersihkan otomatis |
| **Upload Manual** | Pilih video & tujuan upload secara manual |
| **Telegram Bot** | Notifikasi otomatis + AI Chatbot (tanya tentang program) |

---

## 🚀 Cara Pakai

### Cara Paling Cepat
1. Klik dua kali **`Aiclipper.bat`**
2. Masukkan link YouTube saat diminta
3. Tunggu proses pemotongan selesai
4. Jawab `y` untuk upload otomatis ke FB & IG

### Pilihan Lain
| File | Fungsi |
|---|---|
| `KLIP_UPLOAD_FB.bat` | Klip video tanpa pilihan upload |
| `UPLOAD_PILIH_TUJUAN.bat` | Upload manual pilih tujuan |
| `BUKA_LOGIN_SOSMED.bat` | Login/refresh sesi sosial media |
| `TELEGRAM_BOT.bat` | Jalankan bot Telegram (notifikasi + AI chatbot) |
| `TELEGRAM_BOT_DAEMON.bat` | Jalankan bot Telegram + upload daemon |

---

## 🛠 Instalasi Awal (hanya sekali)

**Cara termudah: klik dua kali `INSTALL.bat`** — otomatis membuat venv,
memasang semua dependensi + Chromium, dan memeriksa instalasi.

Atau manual:
```bat
cd /d "C:\Users\Lenovo\(marsel)AI-Projects\poject-clipper"
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m playwright install chromium
```

API key: salin `.env.example` menjadi `.env` **di folder proyek ini** dan isi
minimal satu kunci (GROQ / OpenAI / OpenRouter).

**Sebelum upload ke sosmed**, pastikan sesi login masih aktif:
jalankan `BUKA_LOGIN_SOSMED.bat` dan login ke platform yang diperlukan.

---

## 🖥 Pemakaian Detail

### Proses untuk IG & FB Reels
1. `batch_clipper_fb.py <url>` — video penuh dipotong berurutan menjadi part
   `fbupload_*` di `automasi/`.
2. Program bertanya apakah ingin upload otomatis ke FB & IG.
3. Jika ya, part diterbitkan satu per satu ke **Facebook**.
4. Setelah 100% part ter-upload, file proyek dibersihkan otomatis.

### Upload Manual
- `UPLOAD_PILIH_TUJUAN.bat`: pilih video dari folder `automasi/`, tentukan
  tujuan (FB saja / IG saja / keduanya), lalu upload.

### Login Sosial Media
- `BUKA_LOGIN_SOSMED.bat`: login ke Facebook.
- **PENTING**: Selesaikan login di browser yang muncul sampai masuk ke
  dashboard, lalu tekan ENTER di terminal untuk menyimpan sesi.

### Telegram Bot (Notifikasi + AI Chatbot)
Bot Telegram berfungsi sebagai:
1. **Notifikasi otomatis** — menerima notifikasi saat upload selesai, error, sesi baru, dll.
2. **AI Chatbot** — menjawab pertanyaan tentang program ini (cara pakai, troubleshooting, dll).

**Cara pakai:**
1. Isi `TELEGRAM_BOT_TOKEN` dan `TELEGRAM_CHAT_ID` di file `.env`
2. Bot otomatis aktif saat menjalankan `Aiclipper.bat`
3. Buka Telegram → kirim pesan apa saja untuk bertanya tentang program

**Commands:**
- `/start` — Sambutan & penjelasan fungsi bot
- `/help` — Bantuan semua commands
- `/status` — Status program singkat
- Pesan biasa → AI Chatbot akan menjawab

**Catatan:** Semua fungsi utama (upload, klip, cleanup, dll) hanya bisa diakses via Web UI atau CMD. Bot Telegram tidak punya tombol remote control.

---

## 📂 Struktur

```
poject-clipper/
├── Aiclipper.bat              ← launcher utama (klip + upload FB/IG + auto-start bot)
├── KLIP_UPLOAD_FB.bat         ← klip tanpa upload
├── UPLOAD_PILIH_TUJUAN.bat    ← upload manual pilih tujuan
├── BUKA_LOGIN_SOSMED.bat      ← login sosial media
├── INSTALL.bat                ← installer satu-kali
├── TELEGRAM_BOT.bat           ← jalankan bot Telegram (notifikasi + AI chatbot)
├── TELEGRAM_BOT_DAEMON.bat    ← jalankan bot Telegram + upload daemon
├── batch_clipper_fb.py        ← CLI IG & FB Reels (video penuh → part)
├── auto_upload_trigger.py     ← CLI upload otomatis (retry + anti-terlewat)
├── social_uploader.py         ← mesin upload Playwright
├── upload_tracker.py          ← pencatatan sukses upload per platform
├── upload_pilih_tujuan.py     ← upload manual pilih tujuan
├── login_manager.py           ← pusat login sosial media
├── resilient_ai.py            ← AI fallback (Groq/OpenAI/OpenRouter)
├── telegram_bot.py            ← bot Telegram (notifikasi + AI chatbot)
├── notifier.py                ← pengirim notifikasi Telegram
├── requirements.txt           ← dependensi Python
├── .env.example               ← contoh API key
├── upload_history.json        ← riwayat part yang sudah di-upload
├── upload_platforms.json      ← riwayat sukses per platform
└── automasi/                  ← hasil klip + done/ (arsip ter-upload)
```

---

## ❓ Troubleshooting

| Masalah | Solusi |
|---|---|
| Upload gagal / log "Cek login" | Jalankan `BUKA_LOGIN_SOSMED.bat`, login ulang, coba lagi |
| Ada part belum ter-upload | Anti-terlewat otomatis: file tetap di `automasi` & di-retry sesi berikutnya |
| Perlu mengubah durasi part | Jalankan: `batch_clipper_fb.py <url> 180` (180 detik per part) |
| Subtitel tidak muncul | Install [ImageMagick](https://imagemagick.org/script/download.php) |
| Telegram bot tidak aktif | Cek `TELEGRAM_BOT_TOKEN` dan `TELEGRAM_CHAT_ID` di `.env` |
| Telegram bot tidak menjawab | Pastikan API key (GROQ/OpenAI/OpenRouter) terisi di `.env` |

---

## 📦 Mendistribusikan / Menjual ke Orang Lain

Program ini bisa dikemas menjadi aplikasi portabel yang **dijual**. Setiap
pembeli tinggal: **download zip → ekstrak → jalankan `INSTALL.bat` sekali →
`Aiclipper.bat`**.

**Cara membuat paket:**
1. Pastikan `.env` Anda terisi (kunci API milik Anda sendiri).
2. Klik **`BUAT_PAKET.bat`** (atau `python buat_paket.py`).
3. Hasil: `paket_dist/AI_Clipper_PAKET_v1.0_<tanggal>.zip` — **bersih** dari
   data pribadi (tanpa `.venv`, `browser_profiles`, hasil klip, log, riwayat,
   dan `.env` berisi kunci API Anda).

**Yang wajib Anda tahu sebelum menjual:**
- Jangan pernah mengirim folder berisi `browser_profiles/` (itu akun login
  Anda) — pembeli login sendiri lewat `BUKA_LOGIN_SOSMED.bat`.
- Pembeli butuh: **Python 3.11/3.12**, **Google Chrome**, koneksi internet,
  dan **API key sendiri** (isi `.env`, contoh di `.env.example`).
- Dependensi (whisper, yt-dlp, moviepy, litellm, dll.) berlisensi terbuka
  (MIT/Apache) — aman dibundel. Penggunaan konten tetap tanggung jawab
  pembeli sesuai hak cipta & kebijakan platform.
- File **`cek_instalasi.py`** adalah alat bantu support: minta pembeli
  menjalankannya dan kirim laporannya jika ada masalah.

File pendukung pengemasan: `INSTALL.bat` (installer sekali-jalan),
`requirements.txt`, `.env.example`, `cek_instalasi.py`, `buat_paket.py`,
`BUAT_PAKET.bat`, `resilient_ai.py` (AI fallback, portabel).
