"""
upload_tracker.py — PELACAK UPLOAD PER-PLATFORM
==============================================
Catat platform mana saja yang SUDAH berhasil meng-upload sebuah part.

Mengapa perlu:
  Sebelumnya program menganggap upload "sukses" cukup jika YouTube berhasil —
  akibatnya jika FB/IG/TikTok gagal, part tetap ditandai selesai dan dipindah
  ke folder 'done', sehingga video TIDAK PERNAH ter-upload ke platform lain
  (video terlewat permanen).

Dengan tracker ini:
  - Setiap platform yang benar-benar berhasil di-upload dicatat sendiri.
  - Saat retry, hanya platform yang BELUM berhasil yang dikerjakan ulang
    (tidak pernah double-post ke platform yang sudah sukses).
  - Sebuah part dianggap selesai hanya jika SEMUA platform tujuan sukses.

Format file (upload_platforms.json):
  {
    "<video_id>_<part>": { "youtube": true, "facebook": true },
    ...
  }

TIDAK mengubah alur kerja program — hanya menambah lapisan pencatatan yang
dipanggil oleh auto_upload_trigger / batch_clipper_fb / upload_pilih_tujuan.
"""

import json
import os
from typing import Any

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PLATFORM_FILE = os.path.join(BASE_DIR, "upload_platforms.json")


def load_platforms() -> dict[str, dict[str, bool]]:
    """Baca seluruh catatan platform. Mengembalikan dict {vid_part: {platform: bool}}."""
    if os.path.exists(PLATFORM_FILE):
        try:
            with open(PLATFORM_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return data
        except Exception:
            pass
    return {}


def _save(platforms: dict[str, dict[str, bool]]) -> None:
    """Tulis catatan platform secara atomik (file temp + replace) agar tidak korup."""
    tmp = PLATFORM_FILE + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(platforms, f, indent=2, ensure_ascii=False)
        os.replace(tmp, PLATFORM_FILE)
    except Exception as e:
        print(f"[upload_tracker] Gagal menyimpan catatan platform: {e}")
        # Bersihkan file temp yang mungkin tertinggal
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except Exception:
            pass


def part_key(video_id: str, part_number: int) -> str:
    return f"{video_id}_{part_number}"


def get_done_platforms(video_id: str, part_number: int) -> set[str]:
    """Platform yang sudah tercatat sukses untuk part ini (set)."""
    return set(load_platforms().get(part_key(video_id, part_number), {}))


def mark_platform_done(video_id: str, part_number: int, platform: str) -> None:
    """Tandai satu platform berhasil meng-upload part ini."""
    if not video_id or not platform:
        return
    platforms = load_platforms()
    key = part_key(video_id, part_number)
    entry = platforms.setdefault(key, {})
    if entry.get(platform):
        return  # sudah tercatat
    entry[platform] = True
    _save(platforms)


def mark_platforms_done(video_id: str, part_number: int, platform_list: list[str]) -> None:
    for p in platform_list:
        mark_platform_done(video_id, part_number, p)


def get_pending_targets(video_id: str, part_number: int, all_targets: list[str]) -> list[str]:
    """Daftar platform tujuan yang BELUM berhasil di-upload untuk part ini."""
    if not all_targets:
        return []
    done = get_done_platforms(video_id, part_number)
    return [t for t in all_targets if t not in done]


def is_fully_done(video_id: str, part_number: int, all_targets: list[str]) -> bool:
    """True jika SEMUA platform tujuan sudah tercatat sukses untuk part ini."""
    return not get_pending_targets(video_id, part_number, all_targets)


def summarize(video_id: str) -> dict[str, list[int]]:
    """Ringkasan per video: berapa part yang selesai penuh / sebagian."""
    platforms = load_platforms()
    prefix = f"{video_id}_"
    parts_done: list[int] = []
    parts_partial: list[int] = []
    for key, entry in platforms.items():
        if key.startswith(prefix):
            try:
                part = int(key[len(prefix):])
            except ValueError:
                continue
            if entry:
                parts_done.append(part)
    return {"parts_done": sorted(parts_done)}
