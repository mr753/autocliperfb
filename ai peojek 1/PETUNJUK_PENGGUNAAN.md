# Petunjuk Penggunaan: Podcast Auto-Clipper & Social Uploader v2

Sistem ini memotong video YouTube secara otomatis menggunakan AI dan
mengunggahnya ke **Facebook Reels & Instagram Reels**.

## 1. Persiapan Awal (Wajib)

1. **API Keys**: Salin `.env.example` menjadi `.env` **di folder proyek ini**
   (berdampingan dengan `Aiclipper.bat`) dan isi API Key dari Groq, OpenAI,
   atau OpenRouter. Minimal salah satu.
2. **Login Sosmed**: Jalankan `BUKA_LOGIN_SOSMED.bat`.
   - Pilih nomor **2** untuk login Facebook/Instagram (Meta Business Suite).
   - **PENTING**: Selesaikan login di browser yang muncul sampai masuk ke
     dashboard, lalu tekan ENTER di terminal untuk menyimpan sesi.

## 2. Cara Menjalankan

### Cara Paling Cepat
1. Klik dua kali **`Aiclipper.bat`**
2. Masukkan link YouTube saat diminta
3. Tunggu proses pemotongan selesai
4. Jawab `y` untuk upload otomatis ke FB & IG

### Pilihan Lain
| File | Fungsi |
|---|---|
| `Aiclipper.bat` | Launcher utama (klip + upload FB/IG) |
| `KLIP_UPLOAD_FB.bat` | Klip video tanpa pilihan upload |
| `UPLOAD_PILIH_TUJUAN.bat` | Upload manual pilih tujuan |
| `BUKA_LOGIN_SOSMED.bat` | Login/refresh sesi sosial media |

## 3. Komponen Sistem

| File | Fungsi |
|---|---|
| `Aiclipper.bat` | Launcher utama (klip + upload FB/IG) |
| `batch_clipper_fb.py` | Reels: video penuh dipotong berurutan per part (120 dtk) → FB & IG |
| `auto_upload_trigger.py` | Upload otomatis semua klip `upload_*` ke FB/IG |
| `social_uploader.py` | Mesin upload Playwright (Meta) |
| `upload_tracker.py` | Pencatatan sukses upload **per platform** (anti video terlewat) |
| `login_manager.py` / `BUKA_LOGIN_SOSMED.bat` | Pusat login sosial media |
| `upload_pilih_tujuan.py` / `UPLOAD_PILIH_TUJUAN.bat` | Upload manual dengan pilihan tujuan |

## 4. Sistem Anti Video Terlewat (upload otomatis)

- Setiap platform yang berhasil di-upload dicatat **sendiri** di
  `upload_platforms.json`.
- Sebuah part dianggap selesai **hanya jika semua platform tujuan sukses**.
- Jika ada platform yang gagal, program **mencoba ulang otomatis** (maksimal
  3× per sesi). File yang masih belum tuntas **tetap disimpan di folder
  `automasi`** dan dikerjakan lagi pada sesi berikutnya — **tidak ada video
  yang terlewat**, dan platform yang sudah sukses tidak pernah di-upload ulang
  (tidak ada double-post).

## 5. Mendistribusikan / Menjual

1. Isi `.env` Anda, lalu klik **`BUAT_PAKET.bat`**.
2. Hasil zip `paket_dist/AI_Clipper_PAKET_v*.zip` siap dikirim — **tanpa**
   `.venv`, `browser_profiles` (akun Anda!), hasil klip, log, dan `.env`.
3. Pembeli: ekstrak → baca `BACA_DULU.txt` → isi `.env` sendiri →
   jalankan `INSTALL.bat` sekali → `Aiclipper.bat`.
4. Untuk support: minta pembeli menjalankan `cek_instalasi.py` dan kirim
   laporannya.

## 6. Tips & Troubleshooting

- **ImageMagick**: Jika subtitel tidak muncul di video, install
  [ImageMagick](https://imagemagick.org/script/download.php) dan pastikan
  `magick` terdaftar di PATH Windows.
- **Browser Freeze / upload gagal**: cek log di `automation_run.log`.
  Jika penyebabnya login kedaluwarsa, login ulang via `BUKA_LOGIN_SOSMED.bat`.
- **Eror Path**: semua path telah disesuaikan dengan folder
  `C:\Users\Lenovo\(marsel)AI-Projects\poject-clipper`.

---
**Status: Selesai & Siap Pakai!**
