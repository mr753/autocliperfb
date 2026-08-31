"""
cek_instalasi.py — PEMERIKSA INSTALASI AI CLIPPER
==================================================
Menjalankan semua pemeriksaan yang diperlukan program, lalu mencetak laporan
[OK] / [WARN] / [ERROR]. Dipakai oleh INSTALL.bat dan untuk bantuan/support
pelanggan (jika ada yang error, minta kirim output laporan ini).

Cara pakai:
  .venv\\Scripts\\python.exe cek_instalasi.py
"""

import os
import sys
import shutil
import importlib

# Paksa UTF-8 agar aman dari UnicodeEncodeError di console Windows cp1252
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    except Exception:
        pass

BASE = os.path.dirname(os.path.abspath(__file__))
OK = 0
WARN = 0
ERR = 0


def report(kind, label, detail=""):
    global OK, WARN, ERR
    icon = {"OK": "[OK]   ", "WARN": "[WARN] ", "ERR": "[ERROR]"}[kind]
    print(f"  {icon} {label}" + (f" - {detail}" if detail else ""))
    if kind == "OK":
        OK += 1
    elif kind == "WARN":
        WARN += 1
    else:
        ERR += 1


def main():
    print("=" * 58)
    print("   PEMERIKSA INSTALASI AI CLIPPER")
    print("=" * 58)

    # 1. Python
    print("\n[1] Python")
    ver = sys.version_info
    if ver >= (3, 10) and ver < (3, 14):
        report("OK", "Python", f"{sys.version.split()[0]}")
    else:
        report("ERR", "Versi Python", f"{sys.version.split()[0]} (disarankan 3.11/3.12)")

    # 2. Paket inti
    print("\n[2] Paket Python (dari venv proyek)")
    for pkg in ("moviepy", "yt_dlp", "whisper", "torch", "playwright",
                "PIL", "numpy", "litellm", "dotenv"):
        try:
            mod = importlib.import_module(pkg)
            ver_mod = getattr(mod, "__version__", "?")
            report("OK", pkg, str(ver_mod))
        except ImportError:
            report("ERR", pkg, "belum terpasang — jalankan INSTALL.bat")

    # 3. AI + API key
    print("\n[3] AI (resilient_ai) & API key")
    try:
        sys.path.insert(0, BASE)
        import resilient_ai  # noqa: F401
        report("OK", "resilient_ai.py", "ditemukan di folder proyek")
    except ImportError as e:
        report("ERR", "resilient_ai.py", f"gagal diimpor ({e})")

    env_proj = os.path.join(BASE, ".env")
    env_home = os.path.join(os.path.expanduser("~"), ".env")
    keys = {}
    for env_path in (env_proj, env_home):
        if os.path.exists(env_path):
            try:
                with open(env_path, encoding="utf-8") as f:
                    for line in f:
                        line = line.strip()
                        if line and not line.startswith("#") and "=" in line:
                            k, v = line.split("=", 1)
                            if v.strip():
                                keys[k.strip()] = v.strip()
            except Exception:
                pass
    has_any = any(k in keys for k in ("GROQ_API_KEY", "OPENAI_API_KEY", "OPENROUTER_API_KEY"))
    if has_any:
        present = [k for k in ("GROQ_API_KEY", "OPENAI_API_KEY", "OPENROUTER_API_KEY") if k in keys]
        report("OK", "API key", ", ".join(present) + " (di " + ("folder proyek" if os.path.exists(env_proj) else "home") + ")")
    else:
        report("ERR", "API key", "tidak ada — buat file .env dari .env.example dan isi minimal satu kunci")

    # 4. Browser
    print("\n[4] Browser")
    chrome_candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
    ]
    chrome_found = any(os.path.isfile(p) for p in chrome_candidates) or shutil.which("chrome")
    if chrome_found:
        report("OK", "Google Chrome", "ditemukan (direkomendasikan utk upload)")
    else:
        report("WARN", "Google Chrome", "tidak ditemukan — akan fallback ke Chromium Playwright")

    pw_browsers = os.path.join(os.path.expanduser("~"), "AppData", "Local", "ms-playwright")
    if os.path.isdir(pw_browsers) and os.listdir(pw_browsers):
        report("OK", "Chromium Playwright", "terpasang (fallback)")
    else:
        report("WARN", "Chromium Playwright", "belum — jalankan: .venv\\Scripts\\python.exe -m playwright install chromium")

    # 5. JS runtime utk yt-dlp (node / deno)
    print("\n[5] Runtime JS (yt-dlp)")
    if shutil.which("node"):
        report("OK", "Node.js", "ditemukan")
    elif shutil.which("deno"):
        report("OK", "Deno", "ditemukan")
    elif os.path.isfile(os.path.join(BASE, "tools", "deno.exe")):
        report("OK", "Deno (tools/)", "ditemukan")
    else:
        report("WARN", "Node/Deno", "belum ada — program akan mengunduh Deno otomatis saat pertama dipakai")

    # 6. ffmpeg (via imageio-ffmpeg)
    print("\n[6] ffmpeg")
    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        report("OK", "ffmpeg", os.path.basename(exe))
    except Exception as e:
        report("WARN", "ffmpeg", f"belum siap ({e}) — akan diunduh otomatis oleh moviepy")

    # 7. File penting proyek
    print("\n[7] Berkas inti proyek")
    needed = ("Aiclipper.bat", "batch_clipper_fb.py", "auto_upload_trigger.py",
              "social_uploader.py", "login_manager.py")
    missing = [f for f in needed if not os.path.exists(os.path.join(BASE, f))]
    if missing:
        report("ERR", "Berkas inti", "hilang: " + ", ".join(missing))
    else:
        report("OK", "Berkas inti", f"{len(needed)}/{len(needed)} ada")

    print("\n" + "=" * 58)
    if ERR == 0 and WARN == 0:
        print(f"   HASIL: {OK} OK - semua siap! Jalankan Aiclipper.bat")
    elif ERR == 0:
        print(f"   HASIL: {OK} OK, {WARN} PERINGATAN - program tetap bisa dipakai, tapi perhatikan catatan WARN.")
    else:
        print(f"   HASIL: {OK} OK, {WARN} WARN, {ERR} ERROR - perbaiki bagian ERROR dulu (jalankan INSTALL.bat).")
    print("=" * 58)
    return 0 if ERR == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
