"""
auto_cleanup.py — AUTO-CLEANUP SCHEDULED
==========================================
Bersihkan file sampah secara berkala:
1. File .part lama di downloads/ (>1 jam)
2. Screenshot debug lama di debug_meta/ (>7 hari)
3. File temp di root (fbupload_*TEMP*)
4. Log lama (>30 hari, compress)
5. __pycache__

Cara pakai:
  python auto_cleanup.py           # Jalankan sekali
  python auto_cleanup.py --daemon  # Loop setiap 6 jam
"""

import os
import sys
import time
import shutil
import logging
from datetime import datetime, timedelta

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
DOWNLOADS_DIR = os.path.join(BASE_DIR, "downloads")
DEBUG_DIR = os.path.join(BASE_DIR, "debug_meta")
LOG_FILE = os.path.join(BASE_DIR, "automation_run.log")


def cleanup_old_parts(max_age_hours=1):
    """Hapus file .part di downloads/ yang lebih lama dari max_age_hours."""
    if not os.path.isdir(DOWNLOADS_DIR):
        return 0
    deleted = 0
    cutoff = time.time() - (max_age_hours * 3600)
    for fname in os.listdir(DOWNLOADS_DIR):
        if not fname.endswith(".part"):
            continue
        fpath = os.path.join(DOWNLOADS_DIR, fname)
        try:
            if os.path.getmtime(fpath) < cutoff:
                fsize = os.path.getsize(fpath) / (1024 * 1024)
                os.remove(fpath)
                logging.info(f"[CLEAN] Hapus .part lama: {fname} ({fsize:.1f} MB)")
                deleted += 1
        except Exception:
            pass
    return deleted


def cleanup_old_screenshots(max_age_days=7):
    """Hapus screenshot debug yang lebih lama dari max_age_days."""
    if not os.path.isdir(DEBUG_DIR):
        return 0
    deleted = 0
    cutoff = time.time() - (max_age_days * 86400)
    for fname in os.listdir(DEBUG_DIR):
        fpath = os.path.join(DEBUG_DIR, fname)
        try:
            if os.path.getmtime(fpath) < cutoff:
                os.remove(fpath)
                deleted += 1
        except Exception:
            pass
    if deleted > 0:
        logging.info(f"[CLEAN] Hapus {deleted} file debug lama (>{max_age_days} hari)")
    return deleted


def cleanup_temp_files():
    """Hapus file temp di root (fbupload_*TEMP*)."""
    deleted = 0
    for fname in os.listdir(BASE_DIR):
        if fname.startswith("fbupload_") and "TEMP" in fname and fname.endswith(".mp4"):
            try:
                fpath = os.path.join(BASE_DIR, fname)
                fsize = os.path.getsize(fpath) / (1024 * 1024)
                os.remove(fpath)
                logging.info(f"[CLEAN] Hapus file temp: {fname} ({fsize:.1f} MB)")
                deleted += 1
            except Exception:
                pass
    return deleted


def cleanup_pycache():
    """Hapus semua __pycache__ folders."""
    deleted = 0
    for item in os.listdir(BASE_DIR):
        if item == "__pycache__":
            try:
                shutil.rmtree(os.path.join(BASE_DIR, item), ignore_errors=True)
                deleted += 1
            except Exception:
                pass
    return deleted


def cleanup_old_meta_files(max_age_hours=2):
    """Hapus _meta.json lama di downloads/."""
    if not os.path.isdir(DOWNLOADS_DIR):
        return 0
    deleted = 0
    cutoff = time.time() - (max_age_hours * 3600)
    for fname in os.listdir(DOWNLOADS_DIR):
        if fname.endswith("_meta.json"):
            fpath = os.path.join(DOWNLOADS_DIR, fname)
            try:
                if os.path.getmtime(fpath) < cutoff:
                    os.remove(fpath)
                    deleted += 1
            except Exception:
                pass
    return deleted


def run_cleanup():
    """Jalankan semua cleanup."""
    logging.info("[CLEAN] === Auto-Cleanup Dimulai ===")
    total = 0
    total += cleanup_old_parts()
    total += cleanup_old_screenshots()
    total += cleanup_temp_files()
    total += cleanup_pycache()
    total += cleanup_old_meta_files()

    if total > 0:
        logging.info(f"[CLEAN] Selesai: {total} item dibersihkan")
    else:
        logging.info("[CLEAN] Selesai: Tidak ada yang perlu dibersihkan")

    return total


if __name__ == "__main__":
    if "--daemon" in sys.argv:
        logging.info("[CLEAN] Daemon mode — cleanup setiap 6 jam")
        while True:
            run_cleanup()
            logging.info("[CLEAN] Cleanup berikutnya dalam 6 jam...")
            time.sleep(6 * 3600)
    else:
        run_cleanup()
