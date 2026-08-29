"""
clip_queue.py — ANTRIAN KLIP SHORTS (RATING VIRAL) + REGISTRY PROYEK
====================================================================
Penyimpanan ringan (JSON, stdlib murni) yang menghubungkan mesin klip
(viral_clipper.py / batch_clipper_fb.py) dengan web dashboard:

  1. clip_queue.json   — antrian klip Shorts yang SUDAH dinilai (rating viral
                         0-100) oleh AI/heuristic. Dari sini pengguna memilih
                         klip mana yang mau di-upload ke YouTube Shorts / TikTok.
  2. clip_registry.json— video_id -> {url, kind, title, created}. Dipakai web
                         untuk menemukan LINK SUMBER proyek (mis. saat tombol
                         "Lanjutkan Reels" di tab Pemulihan) walau job lama
                         sudah tidak ada di riwayat job.

Kedua file ditulis secara atomik (temp + os.replace) agar tidak korup saat
server/CLI berhenti mendadak. Tidak mengubah alur program lain.
"""

import json
import os
import time

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
QUEUE_FILE = os.path.join(BASE_DIR, "clip_queue.json")
REGISTRY_FILE = os.path.join(BASE_DIR, "clip_registry.json")
MAX_QUEUE = 300  # batas item antrian agar file tidak membengkak


# ---------------------------------------------------------------------------
# Baca/tulis JSON atomik
# ---------------------------------------------------------------------------
def _load_json(path, default):
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return data
        except Exception:
            pass
    return default


def _save_json(path, data):
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        os.replace(tmp, path)
    except Exception as e:
        print(f"[clip_queue] Gagal menyimpan {os.path.basename(path)}: {e}")


# ---------------------------------------------------------------------------
# ANTRIAN KLIP SHORTS (rating viral)
# ---------------------------------------------------------------------------
def load_queue():
    """Daftar item antrian: list of dict {name, video_id, part, title,
    score, source_url, created}. Item terbaru di akhir list."""
    data = _load_json(QUEUE_FILE, {"items": []})
    items = data.get("items", [])
    return [it for it in items if isinstance(it, dict) and it.get("name")]


def save_queue(items):
    _save_json(QUEUE_FILE, {"items": items[-MAX_QUEUE:]})


def upsert_short(name, video_id, part, title, score, source_url):
    """Tambahkan/segarkan 1 klip Shorts ke antrian (kunci = nama file).
    Mengembalikan item yang tersimpan."""
    items = load_queue()
    entry = {
        "name": name,
        "video_id": video_id,
        "part": int(part) if part else 0,
        "title": (title or "").strip() or name,
        "score": max(0, min(100, int(round(score or 0)))),
        "source_url": source_url or "",
        "created": time.time(),
    }
    for i, it in enumerate(items):
        if it.get("name") == name:
            items[i] = entry
            save_queue(items)
            return entry
    items.append(entry)
    save_queue(items)
    return entry


def remove_from_queue(names):
    """Hapus item antrian berdasarkan nama file. names bisa str atau list.
    Mengembalikan jumlah yang dihapus."""
    if isinstance(names, str):
        names = [names]
    names = set(names or [])
    items = load_queue()
    kept = [it for it in items if it.get("name") not in names]
    removed = len(items) - len(kept)
    if removed:
        save_queue(kept)
    return removed


def clear_queue():
    save_queue([])


# ---------------------------------------------------------------------------
# REGISTRY PROYEK (video_id -> sumber)
# ---------------------------------------------------------------------------
def load_registry():
    return _load_json(REGISTRY_FILE, {"projects": {}})


def register_project(video_id, kind, url, title):
    """Simpan/kunci informasi proyek: video_id -> {url, kind, title, created}.
    Dipanggil oleh viral_clipper (shorts) dan batch_clipper_fb (reels)."""
    if not video_id:
        return
    reg = load_registry()
    projects = reg.setdefault("projects", {})
    existing = projects.get(video_id, {})
    entry = {
        "url": url or existing.get("url", ""),
        "kind": kind or existing.get("kind", ""),
        "title": (title or "").strip() or existing.get("title", ""),
        "created": existing.get("created", time.time()),
    }
    projects[video_id] = entry
    _save_json(REGISTRY_FILE, reg)


def get_project(video_id):
    reg = load_registry()
    return reg.get("projects", {}).get(video_id) or None
