"""
upload_all_auto.py — UPLOAD OTOMATIS TANPA INPUT
==================================================
Upload SEMUA video di folder 'automasi/' ke Facebook secara otomatis.
Tidak ada prompt interaktif — langsung jalan.

Cara pakai:
  python upload_all_auto.py
  atau klik UPLOAD_ALL_AUTO.bat
"""

import asyncio
import os
import sys
import json
import time

# Console Windows default cp1252 tidak bisa menampilkan emoji
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    except Exception:
        pass

try:
    import keep_awake
    keep_awake.enable()
except Exception:
    pass

from auto_upload_trigger import extract_video_info, load_history, kill_browser_processes
from social_uploader import main_uploader_detailed
import upload_tracker

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
AUTOMASI_DIR = os.path.join(BASE_DIR, "automasi")
HISTORY_FILE = os.path.join(BASE_DIR, "upload_history.json")
JEDA_ANTAR_UPLOAD = 20  # detik antara upload


def get_pending_videos():
    """Ambil daftar video yang BELUM di-upload ke Facebook."""
    if not os.path.isdir(AUTOMASI_DIR):
        return []

    history = load_history()
    files = sorted([
        f for f in os.listdir(AUTOMASI_DIR)
        if f.startswith("fbupload_") and f.endswith(".mp4")
    ], key=lambda f: (
        extract_video_info(f)[0] or "",
        extract_video_info(f)[1] if extract_video_info(f)[1] is not None else 0
    ))

    pending = []
    for f in files:
        vid, part = extract_video_info(f)
        if vid and part and part not in history.get(vid, []):
            # Cek juga apakah sudah tercatat sukses di semua platform
            if not upload_tracker.is_fully_done(vid, part, ["facebook"]):
                fpath = os.path.join(AUTOMASI_DIR, f)
                size_mb = os.path.getsize(fpath) / (1024 * 1024)
                pending.append((f, vid, part, fpath, size_mb))
    return pending


def build_title_and_desc(video_title, part_index, total_parts=1, full_video=True):
    """Buat judul & deskripsi otomatis."""
    base = (video_title or "Video").strip()[:60]
    if full_video or total_parts <= 1:
        title = f"{base}"[:95]
    else:
        title = f"{base} - Part {part_index}"[:95]

    description = (
        f"Konten menarik untuk Anda!\n\n"
        f"Tonton sampai habis ya! Jangan lupa like, komen, dan follow.\n\n"
        f"#reels #viral #fyp #trending #indonesia #konten #podcast #reelsfb"
    )
    return title, description


async def upload_single(filename, filepath, video_id, part_no):
    """Upload satu video ke Facebook."""
    # Cari info dari metadata cache jika ada
    meta_cache = os.path.join(BASE_DIR, "downloads", f"{video_id}_meta.json")
    video_title = f"Video {video_id}"
    total_parts = 1
    if os.path.exists(meta_cache):
        try:
            with open(meta_cache, "r", encoding="utf-8") as f:
                meta = json.load(f)
            video_title = meta.get("title", video_title)
            total_parts = meta.get("total_parts", 1)
        except Exception:
            pass

    full_video = (total_parts <= 1)
    title, description = build_title_and_desc(video_title, part_no, total_parts, full_video)

    print(f"\n{'='*60}")
    print(f"  UPLOAD: {filename}")
    print(f"  Video ID : {video_id}")
    print(f"  Part     : {part_no}/{total_parts}")
    print(f"  Judul    : {title}")
    print(f"  Ukuran   : {os.path.getsize(filepath) / (1024*1024):.1f} MB")
    print(f"{'='*60}")

    try:
        results = await main_uploader_detailed(filepath, title, description, targets=["facebook"])
        for platform, ok in results.items():
            if ok:
                upload_tracker.mark_platform_done(video_id, part_no, platform)
                print(f"  [OK] {platform.upper()} berhasil!")
            else:
                print(f"  [X] {platform.upper()} GAGAL!")
        return results
    except Exception as e:
        print(f"  [ERROR] {e}")
        return {"facebook": False}


async def main():
    print("=" * 60)
    print("  UPLOAD OTOMATIS — SEMUA VIDEO DI FOLDER automasi/")
    print("=" * 60)

    # Bersihkan browser lama
    kill_browser_processes()

    # Cari video yang belum di-upload
    pending = get_pending_videos()

    if not pending:
        print("\n[=] Tidak ada video yang perlu di-upload.")
        print("    Semua video di automasi/ sudah ter-upload.")
        return

    print(f"\n[*] Ditemukan {len(pending)} video siap upload:\n")
    for i, (f, vid, part, fpath, size_mb) in enumerate(pending, 1):
        print(f"  {i}. {f}  [Part {part}]  ({size_mb:.1f} MB)")

    print(f"\n[*] Mulai upload otomatis ke Facebook...")
    print(f"[*] Jeda antar upload: {JEDA_ANTAR_UPLOAD} detik\n")

    success = 0
    failed = 0
    failed_list = []

    for i, (filename, vid, part, fpath, size_mb) in enumerate(pending):
        results = await upload_single(filename, fpath, vid, part)

        if results.get("facebook"):
            success += 1
        else:
            failed += 1
            failed_list.append(filename)

        # Jeda antar upload (kecuali yang terakhir)
        if i < len(pending) - 1:
            print(f"\n[*] Jeda {JEDA_ANTAR_UPLOAD} detik sebelum upload berikutnya...")
            await asyncio.sleep(JEDA_ANTAR_UPLOAD)

    # Ringkasan
    print("\n" + "=" * 60)
    print("  RINGKASAN UPLOAD")
    print("=" * 60)
    print(f"  Berhasil : {success}")
    print(f"  Gagal    : {failed}")
    if failed_list:
        print(f"\n  Video gagal:")
        for f in failed_list:
            print(f"    - {f}")
    print("=" * 60)

    if success > 0:
        print("\n[OK] Upload selesai! Video akan muncul di Facebook dalam beberapa menit.")


if __name__ == "__main__":
    asyncio.run(main())
