# Project Memory: Podcast Clipper v3.1 (Synchronized with Central Login)
**Last Updated: August 28, 2026**

## 1. Ringkasan Pencapaian Sesi Ini
Sesi ini berfokus pada sinkronisasi alur kerja antara penggunaan manual (CMD) dan otomatisasi (n8n), serta memperkuat sistem login agar tahan lama dan bebas dari bug pembekuan (freeze).

### Program & Script yang Dibuat/Diperbarui:
* **`program_5_login_pusat.py` (Baru)**: Sistem pusat login sosial media v1.1. Menggunakan `asyncio.to_thread` untuk mencegah browser freeze saat menunggu input terminal, serta otomatisasi anti double-tab.
* **`viral_clipper.py`**: Mesin utama pemotong video. Diperbarui dengan Regex JSON Extraction agar lebih kuat saat membaca jawaban dari AI (Groq/OpenAI).
* **`yt_uploader.py`**: Script pengunggah YouTube. Diperbarui dengan Bulletproof Navigation System (multi-strategy selectors, Smart Waiting, dan Auto-Scroll).
* **`auto_upload_trigger.py`**: Jembatan otomatis yang diperkuat dengan Conflict Handling (Auto-overwrite file lama di folder done).

## 2. Struktur Proyek Aktif
**Folder Utama**: `C:\Users\Lenovo\(marsel)AI-Projects\poject-clipper`
- `.venv/`: Virtual Environment (Python 3.12).
- `browser_profiles/`: Menyimpan sesi login (YT, FB, IG) -> Dikelola oleh Program 5.
- `automasi/`: Folder penampung video siap upload.
- `automasi/done/`: Folder arsip video yang sudah sukses diupload.
- `downloads/`: Folder penyimpanan video original dari YouTube.
- `output_clips/`: Folder hasil potongan video.

## 3. Catatan Teknis Penting
* **Browser Context**: Program 5 menggunakan `launch_persistent_context` untuk menjaga agar Google tidak mendeteksi bot dan meminta login ulang setiap saat.
* **Selector UI**: YouTube Studio sering melakukan update UI. Jika upload gagal di tahap Visibilitas, periksa selector di `yt_uploader.py`.

## 3b. Perbaikan Upload Meta (FB/IG) — 10 Agu 2026
Masalah: `upload_meta_reels` gagal total (log: "Gagal memuat Reels Composer. Cek login!") karena selector generik/rapuh + tanpa diagnosa.

Perbaikan di `social_uploader.py`:
- **Interaksi robust**: fallback account chooser & banner consent, klik "Buat Reel" bila composer belum terbuka, deteksi redirect login/checkpoint.
- **Tunggu proses**: `_wait_video_ready` menunggu tombol Share aktif / tidak ada sinyal pemrosesan sebelum isi caption & publish (mencegah klik terlalu dini).
- **Caption & tombol**: pencari editor caption multi-selector dengan skor (placeholder/aria-label + ukuran), klik tombol Share/Next multi-bahasa (ID/EN), konfirmasi terbit.
- **Tujuan akun**: pilihan FB saja / IG saja / keduanya kini dipetakan & dicoba dikontrol; jika tidak terkontrol, screenshot + peringatan jelas.
- **Anti double-post**: jika Share/Next sudah diklik, dianggap sukses (part tidak di-retry).
- **Diagnosa**: setiap kegagalan menyimpan screenshot + dump teks di `debug_meta/`; mode baru `python social_uploader.py --probe` untuk inspeksi composer tanpa upload.

**TEMUAN PROBE (10 Agu 2026)**: Sesi login FB MASIH AKTIF (tidak redirect login). Composer terbaru TIDAK punya `input[type='file']` sejak awal — area "Media" hanya tombol **"Tambahkan Video"** yang memicu file chooser. Klik tombol tsb (lalu `chooser.set_files`) = cara upload yang benar; mencari input di DOM selalu gagal (inilah akar error "Gagal memuat Reels Composer. Cek login!"). Tombol lain: "Posting ke" (dropdown tujuan akun), "Berikutnya", "Bagikan", editor caption "Deskripsi".

**ALUR PUBLISH YANG TERVERIFIKASI (tes nyata Part 22, 10 Agu 2026)**: klik "Bagikan" (bar atas) membuka panel konfirmasi; tombol publish SESUNGGUHNYA adalah "Bagikan" PALING BAWAH panel ("Bagikan sekarang" hanya opsi radio penjadwalan). Setelah klik, muncul dialog sukses "Reel sedang diproses" (video terkirim & akan diterbitkan) — tombol "Selesai" menutupnya. `_click_share_flow` memakai logika: jika jumlah tombol 'Bagikan'/'Share' >= 2 (panel terbuka), klik yang paling bawah. Part 22 telah ditandai di `upload_history.json` dan dipindah ke `automasi/done/` agar tidak ganda.

## 3c. Penyesuaian Output Klip FB/IG — 10 Agu 2026 (`batch_clipper_fb.py`)
- **Durasi part default dinaikkan** 90 -> 120 detik agar jumlah part lebih sedikit (bisa di-override argumen CLI ke-2).
- **Hashtag diperbanyak** (`HASHTAGS_META`): #podcast #reels #viral #fyp #foryou #foryoupage #trending #reelsinstagram #reelsvideo #explore #indonesia #konten #hiburan #podcastindonesia #viralreels #trendingreels.
- **Sumber = NAMA CHANNEL YouTube**: helper `get_youtube_channel_name()` (yt-dlp `info['channel']`/`uploader`) → teks bawah video kini "Sumber: {Nama Channel}" (bukan URL). Link sumber tetap ditulis di DESKRIPSI saat upload (`Sumber video: {channel} — {url}`). Jika nama channel gagal diambil, fallback ke URL di teks bawah.

## 3d. Pembersihan Otomatis Proyek FB/IG 100% — 10 Agu 2026 (`batch_clipper_fb.py`)
- Fungsi `cleanup_fb_project(video_id)`: di akhir `upload_all`, jika proyek SELESAI 100% (semua part ter-upload, tidak ada yang gagal, dan `len(history) >= total_parts`), hapus otomatis: part `fbupload_*` di `automasi/done/`, duplikat di `automasi/` (HANYA yang nomor part-nya ada di `upload_history.json`), video sumber `downloads/{id}.mp4`, transkripsi `cache/transcriptions/transcription_{id}.json`, dan folder `output_clips/{id}`.
- **Alur upload FB/IG TIDAK diubah** — hanya ditambahkan setelah loop upload selesai. `upload_history.json` TETAP dipertahankan (cegah upload ganda).
- **Keamanan**: part yang gagal render → video sumber tetap disimpan; file di `automasi/` yang belum pernah ter-upload tidak disentuh. Print memakai ASCII (`[CLEAN]`, `[SAVE]`) karena emoji Unicode error di console Windows cp1252.

## 3e. [DIHAPUS] AI Clipper Web Dashboard — 10 Agu 2026
- **Web UI sudah dihapus** karena menyebabkan masalah upload (video tidak berurutan, tidak terupload dengan baik). Program sekarang dijalankan langsung dari CLI melalui `Aiclipper.bat`.

## 3f. Fix Warning yt-dlp "No supported JavaScript runtime" — 10 Agu 2026
- **Gejala**: log web/CLI menampilkan `WARNING: [youtube] No supported JavaScript runtime could be found...` (yt-dlp 2026.03.17 — ekstraksi tanpa JS runtime deprecated; sebagian format bisa hilang).
- **Solusi otomatis** di `viral_clipper.py`: helper `get_ytdlp_js_options()` (cache per-proses) → deteksi runtime dengan prioritas **node → deno (PATH) → `tools/deno.exe`**; jika tidak ada sama sekali, **unduh Deno otomatis sekali** (`_download_deno`, rilis resmi GitHub, zip diekstrak ke `tools/deno.exe`). Opsi dikembalikan: `js_runtimes` (format dict terbaru: `{'node': {}}` / `{'deno': {'path': ...}}`) + `remote_components: ['ejs:github']` (rekomendasi resmi yt-dlp).
- Diterapkan via `**get_ytdlp_js_options()` di: `download_youtube` (2 panggilan) + `get_youtube_channel_name` (batch_clipper_fb). TERVERIFIKASI live: node v24 terdeteksi → nol warning, 37 format.
- CATATAN: format Python param `js_runtimes` di yt-dlp BARU adalah **dict** {runtime: {config}} (bukan list!) — `ValueError: Invalid js_runtimes format` jika list.

## 3g. [DIHAPUS] Riwayat Job Permanen Dashboard Web — 10 Agu 2026
- **Web UI sudah dihapus**. Riwayat upload tetap tersimpan di `upload_history.json` dan `upload_platforms.json`.

## 3h. [DIHAPUS] Fix Prompt y/n di Web (mode reels) — 10 Agu 2026
- **Web UI sudah dihapus**. Prompt y/n di CMD berfungsi normal.

---

## 4. Pembersihan (Cleanup)
File-file berikut telah dihapus karena sudah digantikan oleh sistem baru:
- `BUKA_LOGIN_YOUTUBE.bat` & `login_youtube.py` (Digantikan oleh Program 5)
- `program_4...` (Versi lama yang menyebabkan browser freeze/blocking)
- `clip_video.py` (Logic sudah masuk ke viral_clipper)
- `test_logic.py`, `test_moviepy.py`, dan file debug lainnya.

## 3i. [DIHAPUS] Sistem Kerja TERPISAH per Platform + Web — 13 Agu 2026
- **Web UI sudah dihapus** karena menyebabkan masalah upload. Program dijalankan langsung dari CLI.
- **FB & IG** = `batch_clipper_fb.py` (video penuh → part berurutan, diterbitkan 1 per 1) — TIDAK berubah.
- **Alur CLI manual** (`batch_clipper_fb.py`, `auto_upload_trigger.py`, `social_uploader.py`, `login_manager.py`) tetap sama.

## 3j. Refactor Telegram Bot: Notifikasi + AI Chatbot — 28 Agu 2026
- **Telegram bot diubah** dari remote control (tombol interaktif) menjadi **notifikasi + AI chatbot**.
- **Semua fungsi utama** (upload, klip, cleanup, login, dll) hanya bisa diakses via **Web UI** dan **CMD**.
- **Bot Telegram** sekarang hanya berfungsi sebagai:
  1. **Notifikasi otomatis** — menerima notifikasi dari program (upload selesai, error, sesi baru, daemon crash)
  2. **AI Chatbot Admin** — menjawab pertanyaan pengguna tentang program ini
- **Cara kerja AI Chatbot**:
  - Bot memuat pengetahuan proyek dari `README.md`, `MEMORY.md`, `SKILL.md`, `GEMINI.md`
  - Menggunakan `resilient_ai.py` (Groq/OpenAI/OpenRouter fallback) untuk menjawab pertanyaan
  - Pengguna bisa bertanya: cara pakai, troubleshooting, fitur program, dll
  - Bot akan menjawab dalam Bahasa Indonesia yang ramah
- **Auto-start**: Bot otomatis aktif saat `Aiclipper.bat` dijalankan (start di background)
- **Commands yang tersedia**:
  - `/start` — Sambutan & penjelasan fungsi bot
  - `/help` — Bantuan semua commands
  - `/status` — Status program singkat (file pending, daemon state)
  - Pesan biasa → AI Chatbot akan menjawab
- **Yang dihapus**:
  - Tombol interaktif (upload, cleanup, daemon stop, login check, log viewer, file viewer)
  - Semua remote control functions
- **File yang diubah**:
  - `telegram_bot.py` — rewrite total (remote control → chatbot)
  - `Aiclipper.bat` — tambah auto-start telegram bot di background
  - `TELEGRAM_BOT.bat` — update deskripsi
  - `TELEGRAM_BOT_DAEMON.bat` — update deskripsi
- **notifier.py** TIDAK diubah — tetap bekerja secara independen untuk mengirim notifikasi

---
**Status Sesi (28 Ags 2026): Tuntas & Sinkron. Sistem login jauh lebih stabil dan aman. Telegram bot menjadi asisten AI + notifikasi.**

---

## 3k. Fokus Facebook-Only + Perbaikan Splitting & Chrome Upload — 29 Agu 2026

### Ringkasan Perubahan:
Program difokuskan HANYA ke Facebook (Instagram dihapus). Perbaikan splitting logika, Chrome auto-open, dan hashtag.

### File yang Diubah:
- **`batch_clipper_fb.py`**: 
  - Hapus semua referensi Instagram (META_TARGETS tetap `['facebook']`)
  - Logika splitting BARU: video < 2:50 menit (170 detik) → upload FULL (1 part, tanpa split)
  - Video >= 2:50 menit → split seperti biasa (120 detik/part)
  - `DURASI_MIN_SPLIT = 170` (2:50 menit)
  - Hashtag diperbanyak: tambah `#fbreels #facebookreels #watch #facebookviral #reelsindonesia #podcastviral #trendingnow #viral2026 #fbreelsindonesia #komedi #kocak #seru #lucu #motivasi #inspirasi #shortsviral #reelstrending #populer #viralhariini #kontenviral #facebookvideo #reelsfyp #viralreelsindonesia`
  - `build_title_and_description()` mendukung `full_video=True` (judul tanpa "Part X")
  - `upload_all()` menerima parameter `full_video`
  - Mode full video: salin langsung dari video sumber (tidak render komposisi)
- **`social_uploader.py`**: Hapus semua referensi Instagram, platform hanya `facebook`
- **`browser_launcher.py`**: Perbaiki error handling Chrome open — tambah logging yang lebih jelas saat Chrome gagal/b berhasil terbuka
- **`auto_upload_trigger.py`**: Sudah HANYA Facebook (UPLOAD_TARGETS = ["facebook"])
- **`login_manager.py`**: Hapus opsi Instagram dari menu, hanya Facebook Business Suite
- **`session_checker.py`**: Hapus pengecekan Instagram, hanya Facebook
- **`upload_pilih_tujuan.py`**: Hanya Facebook sebagai tujuan
- **`smart_retry.py`**: Hapus platform multiplier Instagram
- **`web_ui_helper.py`**: Hapus Instagram dari login status check
- **`telegram_bot.py`**: Update deskripsi (hapus Instagram)
- **`tests_runner.py`**: Hapus referensi Instagram dari test
- **`upload_platforms.json`**: Bersihkan semua entry — hapus field "instagram" dari semua data
- **`README.md`**: Update dokumentasi ke Facebook-only
- **`KLIP_UPLOAD_FB.bat`**: Update judul/deskripsi (hapus Instagram)

### File yang Dihapus:
- `ANTI_SLEEP.bat` — redundan, program utama sudah handle anti-sleep
- `RESTORE_SLEEP.bat` — redundan, program utama sudah handle restore sleep
- `WEB_UI.bat` — Web UI sudah dihapus (menyebabkan masalah upload)
- `fbupload_4Rw03dcxfWk_1TEMP_MPY_wvf_snd.mp4` — file temp sampah

### Cara Kerja Splitting Baru:
- **Video < 20:20 menit (1220 detik)**: Upload FULL tanpa split. File disalin langsung dari video sumber.
- **Video >= 20:20 menit**: Split menjadi part-part (800 detik/part default). Part terakhir < 30% digabung.
- Cache metadata menyimpan flag `upload_full` agar konsisten antar sesi.

---
**Status Sesi (29 Ags 2026): Program fokus Facebook-only. Splitting diperbaiki. Chrome auto-open diperkuat. Hashtag diperbanyak untuk reach lebih luas.**

---

## 3l. Integrasi ECC (Entity Control Center) — 30 Agu 2026

### Ringkasan:
ECC (Entity Control Center) diintegrasikan ke dalam Freebuff sebagai acuan permanen. Setiap kali Freebuff aktif, prinsip ECC akan otomatis dimuat.

### File yang Dibuat/Diubah:
- **`.agents/skills/ecc-standards/skill.md`** (Baru): Skill ECC lengkap dengan 7 prinsip utama:
  1. **Plan** - Perencanaan sebelum coding
  2. **Test** - Pengujian sebelum dan sesudah perubahan
  3. **Implement** - Implementasi minimal & efektif
  4. **Review** - Peninjauan ulang kode
  5. **Verify** - Verifikasi dengan test & typecheck
  6. **Remember** - Mencatat perubahan di MEMORY.md
  7. **Improve** - Peningkatan terus-menerus

- **`GEMINI.md`**: Ditambahkan referensi ke ECC skill baru
- **`SKILL.md`**: Ditambahkan referensi ke ECC skill baru

### Prinsip ECC yang Diterapkan:
- **Conventional Commits**: feat:, fix:, refactor:, docs:, chore:
- **Minimal Changes**: Edit file existing, perubahan paling sedikit
- **Research First**: Cek library & dokumentasi sebelum coding
- **Fallback Logic**: Selalu sediakan backup plan
- **Security Awareness**: Jangan hardcode secrets, validasi input
- **Documentation**: Update MEMORY.md setiap akhir sesi

### Cara Kerja:
1. Freebuff aktif → otomatis load `.agents/skills/ecc-standards/skill.md`
2. Setiap interaksi coding mengikuti siklus Plan→Test→Implement→Review→Verify→Remember→Improve
3. Standar ini berlaku permanen untuk semua sesi coding

---

**Status Sesi (30 Ags 2026): ECC terintegrasi. Freebuff otomatis mengikuti prinsip ECC setiap kali aktif.**

---

## 3m. Auto Mode: Hapus Semua Prompt y/n — 30 Agu 2026

### Ringkasan:
`Aiclipper.bat` dimodifikasi agar berjalan **100% otomatis** tanpa ada prompt y/n atau konfirmasi apa pun.

### Perubahan:
- **`Aiclipper.bat`**:
  - Set environment variable `KLIP_AUTO_UPLOAD=y` sebelum menjalankan Python
  - Hapus prompt `"Ingin upload klip ke Facebook secara otomatis? (y/n): "`
  - Upload langsung berjalan otomatis setelah clipping selesai
  - Tambahkan info `[AUTO MODE]` di console

### Cara Kerja:
1. User jalankan `Aiclipper.bat`
2. Input link YouTube
3. Program langsung clip + upload **TANPA PROMPT y/n**
4. Semua proses berjalan otomatis sampai selesai 100%

### Catatan:
- Environment variable `KLIP_AUTO_UPLOAD=y` dikenali oleh `batch_clipper_fb.py` di fungsi `resolve_upload_confirm()`
- Jika ingin kembali ke mode manual, hapus baris `set KLIP_AUTO_UPLOAD=y` dari `Aiclipper.bat`

---

**Status Sesi (30 Ags 2026): Aiclipper.bat berjalan 100% otomatis tanpa prompt y/n.**

---

## 3n. Integrasi mypy Type Checker (ECC Principle 5: Verify) — 1 Sep 2026

### Ringkasan:
`mypy` diintegrasikan ke proyek untuk type checking Python sesuai ECC Principle 5 (Verify). Semua 13 file utama lolos typecheck tanpa error.

### File yang Dibuat/Diubah:
- **`mypy.ini` (Baru)**: Konfigurasi mypy dengan pengaturan:
  - `python_version = 3.12`
  - `check_untyped_defs = True`
  - `ignore_missing_imports = True` (untuk library tanpa type stubs)
  - `warn_redundant_casts = True`, `warn_unused_ignores = True`
  - Ignore sections untuk: moviepy, yt_dlp, playwright, whisper, openai, litellm, flask, numpy, PIL, keep_awake
- **`requirements.txt`**: Tambah `mypy` sebagai dependency
- **`telegram_bot.py`**: Fix bug — `send_message()` sekarang menerima parameter `silent` (sebelumnya crash saat dipanggil dengan `silent=True`)
- **`session_stats.py`**: Tambah type annotations untuk `error_counts` dan `platform_failures`
- **`notifier.py`**: Tambah type annotation untuk `_env_cache`
- **`batch_clipper_fb.py`**: Tambah type annotation untuk `_text_clip_cache`
- **`yt_utils.py`**: Tambah type annotations untuk `current_line`
- **`auto_cleanup.py`, `telegram_bot.py`, `social_uploader.py`, `auto_upload_trigger.py`, `session_checker.py`, `batch_clipper_fb.py`**: Tambah `# type: ignore[union-attr]` untuk pattern `reconfigure()` yang aman di runtime
- **`login_manager.py`**: Tambah `# type: ignore` untuk dict type inference issues

### Bug Fix:
- **`telegram_bot.py`**: `send_message(text, silent=True)` — sebelumnya crash karena `silent` bukan parameter yang dikenal. Sekarang parameter `silent` diteruskan sebagai `disable_notification` ke Telegram API.

### Hasil Typecheck:
```
$ python -m mypy *.py
Success: no issues found in 13 source files
```

### Verifikasi:
- ✅ mypy: 0 errors (13 files checked)
- ✅ Unit tests: 6/6 PASS (1.2s)
- ✅ Tidak ada regression

---

**Status Sesi (1 Sep 2026): mypy terintegrasi. 13 file utama lolos typecheck. Bug telegram_bot.py diperbaiki.**