"""
buat_paket.py — MEMBUAT PAKET DISTRIBUSI (ZIP) AI CLIPPER
==========================================================
Menghasilkan arsip .zip BERSIH yang siap dijual / dikirim ke pelanggan:
  - HANYA file program (kode, web UI, launcher, panduan).
  - TANPA data pribadi Anda: .venv, browser_profiles (akun login Anda!),
    hasil klip, log, riwayat upload, file .env berisi kunci API.
Pelanggan tinggal: ekstrak zip -> jalankan INSTALL.bat sekali -> Aiclipper.bat.

Cara pakai:
  .venv\\Scripts\\python.exe buat_paket.py     (atau klik BUAT_PAKET.bat)
"""

import os
import sys
import zipfile
import datetime

BASE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(BASE, "paket_dist")
ROOT_NAME = "AI_Clipper"
VERSION = "1.0"

# Folder yang TIDAK pernah disertakan (data pribadi / berat / tidak perlu)
EXCLUDE_DIRS = {
    ".venv", "browser_profiles", "automasi", "downloads", "output_clips",
    "cache", "debug_meta", "__pycache__", "paket_dist", "tools",
}
# File yang TIDAK pernah disertakan
EXCLUDE_FILES = {
    "upload_history.json", "job_history.json", "clipper_progress.json",
    "upload_platforms.json", "automation_run.log", "MEMORY.md", ".env",
}
# Ekstensi yang TIDAK pernah disertakan
EXCLUDE_EXT = {".mp4", ".part", ".pyc", ".log", ".tmp", ".zip"}

# Hanya ekstensi/folder tertentu yang ikut (whitelist tambahan)
INCLUDE_ROOT_EXT = {".py", ".bat", ".md", ".txt"}
ALWAYS_INCLUDE_FILES = {"requirements.txt", ".env.example", "resilient_ai.py"}
# Web UI sudah dihapus - program dijalankan langsung dari CLI


def should_include(rel):
    parts = rel.replace("\\", "/").split("/")
    if any(p in EXCLUDE_DIRS for p in parts):
        return False
    name = parts[-1]
    if name in EXCLUDE_FILES:
        return False
    if name.lower().endswith(tuple(EXCLUDE_EXT)):
        return False
    if len(parts) == 1:  # file di root proyek
        if name in ALWAYS_INCLUDE_FILES:
            return True
        return name.lower().endswith(tuple(INCLUDE_ROOT_EXT))
    # webui sudah dihapus - tidak perlu include lagi
    return False


def build_guide():
    return """=================================================================
  AI CLIPPER — CARA INSTALASI (sekali saja)
=================================================================

1) PASTIKAN Python 3.11/3.12 terpasang
   - Jika belum: install dari https://www.python.org/downloads/
   - PENTING: centang "Add Python to PATH" saat instalasi.

2) ISI API KEY
   - Buka file ".env" (di folder ini) dan isi minimal SATU kunci.
   - GROQ_API_KEY paling mudah (gratis): https://console.groq.com/keys

3) JALANKAN INSTALL.bat (sekali saja, 5-15 menit)
   - Membuat venv, memasang semua dependensi + browser otomatis.

4) LOGIN SOSIAL MEDIA
   - Jalankan BUKA_LOGIN_SOSMED.bat
   - Pilih 1 (Facebook Business Suite)
   - Login di browser yang muncul, tekan ENTER setelah selesai.

5) JALANKAN Aiclipper.bat
   - Masukkan link YouTube saat diminta.
   - Program akan memotong video dan menawarkan upload otomatis.

6) PAKAI
   - Aiclipper.bat: klip video YouTube -> upload ke FB/IG.
   - KLIP_UPLOAD_FB.bat: klip langsung tanpa pilihan upload.
   - UPLOAD_PILIH_TUJUAN.bat: upload manual pilih tujuan.

PENTING:
  - Koneksi internet dibutuhkan untuk unduh video, transkripsi AI,
    dan upload ke sosial media.
  - Gunakan sesuai hak Anda atas konten (hak cipta & kebijakan platform).
  - Butuh bantuan? Kirim output "cek_instalasi.py" ke penjual.

=================================================================
"""


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d")
    zip_name = os.path.join(OUT_DIR, f"AI_Clipper_PAKET_v{VERSION}_{stamp}.zip")

    included = []
    skipped = []

    with zipfile.ZipFile(zip_name, "w", zipfile.ZIP_DEFLATED) as zf:
        # Panduan singkat untuk pembeli
        zf.writestr(f"{ROOT_NAME}/BACA_DULU.txt", build_guide())
        included.append("BACA_DULU.txt")

        for root, dirs, files in os.walk(BASE):
            dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
            for fname in files:
                full = os.path.join(root, fname)
                rel = os.path.relpath(full, BASE)
                if should_include(rel):
                    zf.write(full, f"{ROOT_NAME}/{rel}")
                    included.append(rel)
                else:
                    if not fname.startswith("."):
                        skipped.append(rel)

    size_mb = os.path.getsize(zip_name) / (1024 ** 2)
    print("=" * 58)
    print("   PAKET DISTRIBUSI AI CLIPPER")
    print("=" * 58)
    print(f"\n[+] Dibuat: {zip_name}")
    print(f"[+] Ukuran: {size_mb:.1f} MB")
    print(f"[+] File disertakan: {len(included)}")
    print("\n--- Isi paket (file program) ---")
    for f in sorted(included):
        print(f"    {f}")
    print(f"\n[!] TIDAK disertakan (data pribadi Anda): {len(skipped)} item")
    print("    contoh: .venv, browser_profiles, automasi, downloads,")
    print("    output_clips, cache, *.log, *.json riwayat, .env (kunci API)")
    print("\n[>] Langkah penjualan:")
    print("    1. Kirim file zip ini ke pembeli.")
    print("    2. Pembeli: ekstrak -> baca BACA_DULU.txt -> isi .env")
    print("    3. Pembeli: jalankan INSTALL.bat sekali, lalu Aiclipper.bat")
    print("=" * 58)
    return 0


if __name__ == "__main__":
    sys.exit(main())
