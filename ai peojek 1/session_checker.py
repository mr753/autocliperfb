"""
session_checker.py — CEK KESEHATAN SESI LOGIN FACEBOOK
============================================================
Cek apakah sesi Facebook masih aktif sebelum mulai upload.
Jika tidak aktif, beri peringatan jelas agar user login ulang.

Cara pakai:
  python session_checker.py          # Cek Facebook
  python session_checker.py facebook # Cek Facebook saja
"""

import asyncio
import os
import sys
import json
import logging

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    except Exception:
        pass

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROFILES_DIR = os.path.join(BASE_DIR, "browser_profiles")
META_COMPOSER_URL = "https://business.facebook.com/latest/reels_composer"
META_HOME_URL = "https://business.facebook.com/latest/home"

# Status file untuk Web UI
STATUS_FILE = os.path.join(BASE_DIR, "session_status.json")


def _save_status(statuses):
    """Simpan status sesi ke file JSON agar Web UI bisa baca."""
    try:
        with open(STATUS_FILE, "w", encoding="utf-8") as f:
            json.dump({
                "platforms": statuses,
                "checked_at": __import__("time").time()
            }, f, indent=2)
    except Exception:
        pass


def _looks_like_login(page):
    """Cek apakah halaman adalah login/checkpoint."""
    try:
        url = page.url.lower()
        if any(s in url for s in ("login", "checkpoint", "unsupportedbrowser", "blocked")):
            return True
    except Exception:
        pass
    return False


async def check_meta_session(profile_name="FBautomation"):
    """
    Cek sesi Facebook tanpa upload.
    Kembalikan dict: {ok: bool, reason: str, url: str}
    """
    profile_dir = os.path.join(PROFILES_DIR, profile_name)
    if not os.path.exists(profile_dir):
        return {"ok": False, "reason": "Profil tidak ditemukan", "url": ""}

    result = {"ok": False, "reason": "", "url": ""}

    try:
        from playwright.async_api import async_playwright
        from browser_launcher import launch_profile_browser
    except ImportError as e:
        return {"ok": False, "reason": f"Dependency tidak lengkap: {e}", "url": ""}

    async with async_playwright() as p:
        context = None
        try:
            context, page, label = await launch_profile_browser(p, profile_dir)
            logging.info(f"[SESSION] Membuka composer via {label}...")

            await page.goto(META_COMPOSER_URL, wait_until="domcontentloaded", timeout=60000)
            await asyncio.sleep(8)

            url = page.url
            result["url"] = url

            # Cek redirect ke login
            if _looks_like_login(page):
                result["reason"] = "Redirect ke halaman login — sesi expired"
                return result

            # Cek apakah ada input upload (composer aktif)
            has_uploader = False
            try:
                loc = page.locator("input[type='file']")
                if await loc.count() > 0:
                    has_uploader = True
            except Exception:
                pass

            # Cek tombol upload alternatif
            if not has_uploader:
                try:
                    for t in ("Tambahkan Video", "Add Video"):
                        loc = page.get_by_text(t, exact=True)
                        if await loc.count() > 0:
                            el = loc.first
                            if await el.is_visible():
                                has_uploader = True
                                break
                except Exception:
                    pass

            if has_uploader:
                result["ok"] = True
                result["reason"] = "Sesi aktif — composer siap"
            else:
                # Cek teks login di body
                try:
                    body = await page.evaluate(
                        "() => document.body ? document.body.innerText.slice(0, 500) : ''"
                    )
                    body_lower = body.lower()
                    if any(k in body_lower for k in ("log in", "masuk", "password", "kata sandi")):
                        result["reason"] = "Halaman login terdeteksi — sesi expired"
                    else:
                        result["reason"] = "Composer tidak terdeteksi — mungkin perlu login ulang"
                except Exception:
                    result["reason"] = "Tidak bisa membaca halaman"

        except Exception as e:
            result["reason"] = f"Error: {e}"
        finally:
            if context:
                try:
                    await context.close()
                except Exception:
                    pass

    return result


async def check_all_sessions():
    """Cek semua platform dan return status."""
    statuses = {}

    # Facebook / Meta Business Suite
    logging.info("[SESSION] === Mengecek sesi Facebook ===")
    fb_result = await check_meta_session("FBautomation")
    statuses["facebook"] = fb_result
    status_icon = "✅" if fb_result["ok"] else "❌"
    logging.info(f"[SESSION] Facebook: {status_icon} {fb_result['reason']}")

    _save_status(statuses)
    return statuses


def get_session_status():
    """Baca status sesi dari file (untuk Web UI)."""
    if os.path.exists(STATUS_FILE):
        try:
            with open(STATUS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"platforms": {}, "checked_at": 0}


if __name__ == "__main__":
    platform = sys.argv[1] if len(sys.argv) > 1 else "all"

    if platform in ("all", "facebook", "fb"):
        results = {"facebook": asyncio.run(check_meta_session("FBautomation"))}
    else:
        print(f"Platform tidak dikenal: {platform}")
        print("Penggunaan: python session_checker.py [all|facebook]")
        sys.exit(1)

    print("\n" + "=" * 50)
    print("   HASIL CEK SESI LOGIN")
    print("=" * 50)
    all_ok = True
    for name, result in results.items():
        icon = "✅" if result["ok"] else "❌"
        print(f"  {icon} {name.upper():12s}: {result['reason']}")
        if not result["ok"]:
            all_ok = False

    if all_ok:
        print("\n  Semua sesi AKTIF — siap upload!")
    else:
        print("\n  ⚠️ Ada sesi yang EXPIRED — jalankan BUKA_LOGIN_SOSMED.bat")

    _save_status(results)
