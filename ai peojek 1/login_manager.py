import asyncio
import os
import subprocess
import sys
from playwright.async_api import async_playwright
from browser_launcher import (
    launch_profile_browser,
    navigate_with_fallback,
    host_resolves,
)

# Konfigurasi Folder Profil
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROFILES_DIR = os.path.join(BASE_DIR, "browser_profiles")

# Program ini mendukung login Facebook & Multi-Account (via folder profil).
platforms = {
    "1": {
        "name": "Facebook Business Suite",
        "url": "https://business.facebook.com/latest/reels_composer",
        "folder": "FBautomation",
        "urls": [
            "https://business.facebook.com/latest/reels_composer",
            "https://www.facebook.com/login",
            "https://www.facebook.com",
        ],
    },
}

# Struktur untuk Multi-Account: User bisa menambahkan folder profil baru di sini.
# Contoh: "2": {"name": "FB Account 2", "folder": "FBautomation_2", ...}



def kill_browser_processes():
    """
    Membunuh proses Chrome/Chromium yang MASIH MENGUNCI folder browser_profiles milik program ini.
    AMAN: Hanya menyentuh browser yang memakai profil automasi,
    TIDAK menyentuh Chrome pribadi pengguna yang sedang dipakai browsing.
    """
    try:
        ps_script = (
            "Get-CimInstance Win32_Process -Filter \"Name='chrome.exe'\" | "
            "Where-Object { $_.CommandLine -like '*browser_profiles*' } | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
        )
        subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_script],
                       capture_output=True, timeout=30)
        subprocess.run(["taskkill", "/F", "/IM", "chromedriver.exe", "/T"], capture_output=True)
        print("[*] Proses browser lama (profil automasi saja) telah dibersihkan.")
    except Exception:
        pass


def cleanup_profile_lock(user_data_dir):
    """
    Hapus file kunci (SingletonLock/SingletonCookie/SingletonSocket) sisa crash sebelumnya.
    Tanpa ini, Chrome kadang tidak bisa membuka window baru untuk login.
    """
    for lock in ("SingletonLock", "SingletonCookie", "SingletonSocket"):
        lock_path = os.path.join(user_data_dir, lock)
        try:
            if os.path.exists(lock_path):
                os.remove(lock_path)
                print(f"[*] File lock lama dihapus: {lock}")
        except Exception:
            pass


# Fungsi pembantu untuk membaca input terminal tanpa membekukan Asyncio (Non-blocking)
async def async_input(prompt: str) -> str:
    print(prompt, end='', flush=True)
    return await asyncio.to_thread(sys.stdin.readline)


async def run_login(choice):
    platform = platforms.get(choice)
    if not platform:
        print("[-] Pilihan tidak valid.")
        return

    user_data_dir = os.path.join(PROFILES_DIR, platform["folder"])  # type: ignore[call-overload]
    if not os.path.exists(user_data_dir):
        os.makedirs(user_data_dir)

    print("\n" + "=" * 60)
    print(f"      MODE LOGIN MANUAL: {platform['name'].upper()}")  # type: ignore[attr-defined]
    print("=" * 60)
    print(f"[*] Lokasi Profil: {user_data_dir}")
    print("\n[PETUNJUK]:")
    print("1. Silakan login manual di jendela browser yang terbuka.")
    print("2. Jika muncul verifikasi (OTP/Checkpoint/Captcha), selesaikan prosesnya.")
    print("3. Setelah masuk ke halaman utama/dashboard, jangan tutup browsernya.")
    print("4. Kembali ke sini dan tekan ENTER untuk menyimpan sesi.")
    print("=" * 60)

    # 1. Pembersihan sebelum membuka browser:
    #    - Bunuh browser lama yang masih mengunci profil (penyebab browser tidak bisa dibuka)
    #    - Hapus file lock sisa crash
    kill_browser_processes()
    await asyncio.sleep(1)  # Beri waktu Windows melepas handle file setelah proses dibunuh
    cleanup_profile_lock(user_data_dir)

    # 1b. Cek DNS Facebook: penyebab utama halaman login FB tidak pernah terbuka
    #     adalah DNS sistem mesin ini yang GAGAL me-resolve www.facebook.com.
    if choice == "1":
        if not host_resolves("www.facebook.com"):
            print("\n" + "-" * 60)
            print("[!] PERINGATAN DNS DETEKSI MESIN:")
            print("    Mesin ini TIDAK bisa me-resolve www.facebook.com.")
            print("    Ini BUKAN masalah program/browser, tapi DNS sistem/ISP")
            print("    yang memblokir domain tersebut.")
            print("\n    Solusi yang sudah diterapkan otomatis oleh program:")
            print("    - Secure DNS (DNS-over-HTTPS) diaktifkan PERMANEN untuk Chrome,")
            print("      sehingga www.facebook.com di-resolve lewat Google/Cloudflare.")
            print("\n    Jika MASIH gagal, perbaiki DNS sistem:")
            print("      1) Ganti DNS ke 8.8.8.8 / 1.1.1.1 di pengaturan jaringan Windows, atau")
            print("      2) Periksa apakah firewall/antivirus memblokir facebook.com.")
            print("-" * 60)

    try:
        async with async_playwright() as p:
            # 2. Buka browser dengan profil persisten.
            #    Utamakan Google Chrome ASLI (bukan Chromium bawaan Playwright) karena
            #    Meta/Facebook memblokir Chromium bawaan -> halaman login tidak pernah termuat.
            #    Secure DNS (DNS-over-HTTPS) ikut diaktifkan otomatis di sini.
            try:
                context, page, browser_label = await launch_profile_browser(p, user_data_dir)
                print(f"[+] Browser dibuka: {browser_label}")
            except Exception as e:
                print("[-] GAGAL membuka browser!")
                print(f"    Error: {e}")
                print("\n[!] Kemungkinan penyebab & solusi:")
                print("    1. Browser Playwright belum terinstall -> jalankan di folder proyek:")
                print(r'       ".venv\Scripts\python.exe" -m playwright install chromium')
                print("    2. Coba tutup semua jendela Chrome automasi lalu jalankan ulang program ini.")
                return

            # 3. Buka halaman login. Jika halaman kosong (blank), otomatis coba alamat cadangan.
            print(f"[*] Membuka halaman login {platform['name']}...")
            loaded_url = await navigate_with_fallback(page, platform["urls"])
            if not loaded_url:
                print("\n[!] Semua alamat tampak kosong/blank otomatis.")
                print("[*] Browser tetap terbuka — silakan KETIK MANUAL alamat login di address bar")
                print("    (misal: facebook.com) lalu selesaikan login di sana.")

            # 4. Tunggu user selesai login (browser TETAP terbuka walau navigasi awal gagal)
            try:
                await async_input("\n[!] JANGAN TUTUP BROWSER! Tekan ENTER di sini jika sudah selesai login...")
            except KeyboardInterrupt:
                print("\n[!] Proses dibatalkan pengguna.")

            # 5. Tutup secara aman untuk memastikan cookies tersimpan dengan benar
            try:
                cookies = await context.cookies()
                await context.close()
                print(f"\n[+] BERHASIL: Sesi {platform['name']} telah diperbarui dan disimpan!")
                print(f"    ({len(cookies)} cookie tersimpan untuk profil ini)")
            except Exception:
                print(f"\n[!] Browser ditutup manual sebelum disave, namun beberapa data sesi mungkin tetap tersimpan.")
    except Exception as e:
        print(f"\n[-] Terjadi kesalahan tak terduga selama proses login: {e}")
    # CATATAN: Secure DNS (DNS-over-HTTPS) sengaja TIDAK dimatikan setelah sesi,
    # karena DNS sistem mesin ini tidak bisa me-resolve www.facebook.com.
    # Dengan tetap aktif, Chrome pribadi pun ikut terbantu membuka Facebook.


def reset_profile():
    """
    Reset profil browser untuk platform tertentu (BACKUP dulu, tidak dihapus).
    Berguna jika sesi lama "terkontaminasi"/tidak bisa login — profil baru yang
    bersih akan dibuat otomatis pada login berikutnya.
    """
    print("\n===================================================")
    print("      RESET PROFIL LOGIN (data lama dibackup)")
    print("===================================================")
    print("Pilih profil yang akan di-reset:")
    for key, val in platforms.items():
        print(f"{key}. {val['name']}")
    print("0. Batal")

    sel = input("Masukkan pilihan (0-1): ").strip()
    if sel == "0" or sel not in platforms:
        print("Batal.")
        return

    from datetime import datetime

    platform = platforms[sel]
    folder = os.path.join(PROFILES_DIR, platform["folder"])  # type: ignore[call-overload]
    if not os.path.exists(folder):
        print("[i] Profil belum pernah dibuat. Tidak ada yang di-reset.")
        return

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup = os.path.join(PROFILES_DIR, platform["folder"] + f"_backup_{stamp}")  # type: ignore[operator]
    os.rename(folder, backup)
    print(f"[OK] Profil lama dipindah ke: {backup}")
    print("[*] Profil bersih akan dibuat otomatis saat Anda login berikutnya.")


def main():
    # Dukungan pemanggilan langsung per-platform dari web dashboard:
    #   python login_manager.py 1   -> langsung buka login Facebook
    #   python login_manager.py 3   -> langsung menu reset profil
    if len(sys.argv) > 1 and sys.argv[1].strip() in platforms:
        asyncio.run(run_login(sys.argv[1].strip()))
        input("\nTekan Enter untuk menutup jendela ini...")
        return
    if len(sys.argv) > 1 and sys.argv[1].strip() == "3":
        reset_profile()
        input("\nTekan Enter untuk menutup jendela ini...")
        return
    while True:
        os.system('cls' if os.name == 'nt' else 'clear')
        print("===================================================")
        print("      SISTEM LOGIN FACEBOOK")
        print("===================================================")
        print("Pilih platform untuk Login/Update Sesi:")
        for key, val in platforms.items():
            print(f"{key}. {val['name']}")
        print("3. Reset profil login (backup & mulai bersih)")
        print("0. Keluar")
        print("===================================================")

        try:
            choice = input("Masukkan pilihan (0-2): ")
        except (EOFError, KeyboardInterrupt):
            break

        if choice == "0":
            break
        elif choice == "3":
            reset_profile()
            input("\nTekan Enter untuk kembali ke menu...")
        elif choice in platforms:
            asyncio.run(run_login(choice))
            input("\nTekan Enter untuk kembali ke menu...")
        else:
            print("Pilihan salah, coba lagi.")
            import time
            time.sleep(1)


if __name__ == "__main__":
    main()
