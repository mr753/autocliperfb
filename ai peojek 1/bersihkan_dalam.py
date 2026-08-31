"""
bersihkan_dalam.py — PEMBERSIHAN MENDALAM (HAPUS VIDEO SUMBER YANG SELESAI)
============================================================================
Bersihkan SEMUA sampah + video sumber yang sudah 100% ter-upload.

AMAN: Hanya menghapus video sumber jika SELURUH part sudah ter-upload
      (tercatat di upload_history.json). Video yang masih proses TIDAK disentuh.

Cara pakai:
  python bersihkan_dalam.py              (preview dulu - tidak hapus apa-apa)
  python bersihkan_dalam.py --delete     (eksekusi hapus beneran)
"""

import os
import sys
import json
import shutil

# Console Windows default cp1252 tidak bisa menampilkan emoji
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    except Exception:
        pass

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
HISTORY_FILE = os.path.join(BASE_DIR, "upload_history.json")
PROGRESS_FILE = os.path.join(BASE_DIR, "clipper_progress.json")
REGISTRY_FILE = os.path.join(BASE_DIR, "clip_registry.json")


def load_json(path, default=None):
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return default if default is not None else {}


def load_history():
    return load_json(HISTORY_FILE, {})


def load_progress():
    return load_json(PROGRESS_FILE, {})


def load_registry():
    data = load_json(REGISTRY_FILE, {"projects": {}})
    return data.get("projects", {})


def main():
    delete_mode = "--delete" in sys.argv
    history = load_history()
    progress = load_progress()
    registry = load_registry()

    print("=" * 60)
    if delete_mode:
        print("  PEMBERSIHAN MENDALAM (MODE HAPUS AKTIF)")
    else:
        print("  PEMBERSIHAN MENDALAM (MODE PREVIEW)")
        print("  (Tidak ada file yang dihapus. Tambah --delete untuk eksekusi)")
    print("=" * 60)

    total_freed = 0

    # ================================================================
    # BAGIAN 1: Hapus sampah teknis (sama seperti BERSIHKAN.bat)
    # ================================================================
    print("\n--- SAMPAH TEKNIS ---")

    # 1a. File .part di downloads/
    part_files = []
    downloads_dir = os.path.join(BASE_DIR, "downloads")
    if os.path.isdir(downloads_dir):
        for fname in os.listdir(downloads_dir):
            if fname.endswith(".part"):
                fpath = os.path.join(downloads_dir, fname)
                fsize = os.path.getsize(fpath)
                part_files.append((fpath, fname, fsize))
    if part_files:
        print(f"\n  File .part ({len(part_files)} file):")
        for fpath, fname, fsize in part_files:
            print(f"    - {fname} ({fsize / (1024*1024):.1f} MB)")
            total_freed += fsize
            if delete_mode:
                try:
                    os.remove(fpath)
                except Exception:
                    pass
    else:
        print("\n  File .part: (kosong)")

    # 1b. File _meta.json di downloads/
    meta_files = []
    if os.path.isdir(downloads_dir):
        for fname in os.listdir(downloads_dir):
            if fname.endswith("_meta.json"):
                fpath = os.path.join(downloads_dir, fname)
                fsize = os.path.getsize(fpath)
                meta_files.append((fpath, fname, fsize))
    if meta_files:
        print(f"\n  File _meta.json ({len(meta_files)} file):")
        for fpath, fname, fsize in meta_files:
            print(f"    - {fname}")
            total_freed += fsize
            if delete_mode:
                try:
                    os.remove(fpath)
                except Exception:
                    pass

    # 1c. Folder debug_meta/
    debug_dir = os.path.join(BASE_DIR, "debug_meta")
    debug_count = 0
    debug_size = 0
    if os.path.isdir(debug_dir):
        for fname in os.listdir(debug_dir):
            fpath = os.path.join(debug_dir, fname)
            debug_size += os.path.getsize(fpath)
            debug_count += 1
    if debug_count:
        print(f"\n  debug_meta/: {debug_count} file ({debug_size / (1024*1024):.1f} MB)")
        total_freed += debug_size
        if delete_mode:
            try:
                for fname in os.listdir(debug_dir):
                    os.remove(os.path.join(debug_dir, fname))
            except Exception:
                pass

    # 1d. Folder output_clips/
    clips_dir = os.path.join(BASE_DIR, "output_clips")
    clips_size = 0
    if os.path.isdir(clips_dir):
        for root, dirs, files in os.walk(clips_dir):
            for f in files:
                clips_size += os.path.getsize(os.path.join(root, f))
    if clips_size:
        print(f"\n  output_clips/: {clips_size / (1024*1024):.1f} MB")
        total_freed += clips_size
        if delete_mode:
            try:
                shutil.rmtree(clips_dir)
                os.makedirs(clips_dir, exist_ok=True)
            except Exception:
                pass

    # 1e. File temp di root
    temp_files = []
    for fname in os.listdir(BASE_DIR):
        if fname.startswith("fbupload_") and "TEMP" in fname and fname.endswith(".mp4"):
            fpath = os.path.join(BASE_DIR, fname)
            fsize = os.path.getsize(fpath)
            temp_files.append((fpath, fname, fsize))
    if temp_files:
        print(f"\n  File temp di root ({len(temp_files)} file):")
        for fpath, fname, fsize in temp_files:
            print(f"    - {fname} ({fsize / (1024*1024):.1f} MB)")
            total_freed += fsize
            if delete_mode:
                try:
                    os.remove(fpath)
                except Exception:
                    pass

    # 1f. Cache transcriptions
    trans_dir = os.path.join(BASE_DIR, "cache", "transcriptions")
    trans_size = 0
    if os.path.isdir(trans_dir):
        for fname in os.listdir(trans_dir):
            trans_size += os.path.getsize(os.path.join(trans_dir, fname))
    if trans_size:
        print(f"\n  cache/transcriptions/: {trans_size / (1024*1024):.1f} MB")
        total_freed += trans_size
        if delete_mode:
            try:
                for fname in os.listdir(trans_dir):
                    os.remove(os.path.join(trans_dir, fname))
            except Exception:
                pass

    # 1g. __pycache__
    pycache_dir = os.path.join(BASE_DIR, "__pycache__")
    if os.path.isdir(pycache_dir):
        print("\n  __pycache__/: ada")
        if delete_mode:
            try:
                shutil.rmtree(pycache_dir)
            except Exception:
                pass

    # ================================================================
    # BAGIAN 2: Video sumber yang sudah SELESAI di-upload
    # ================================================================
    print("\n--- VIDEO SUMBER (downloads/) ---")

    # Kumpulkan semua video_id yang sudah 100% selesai
    completed_ids = set()
    for vid, parts_uploaded in history.items():
        if not parts_uploaded:
            continue
        # Cek apakah ada progress entry
        expected = progress.get(vid, {}).get("last_part", 0)
        if expected > 0:
            # Ada progress entry: selesai jika jumlah upload >= expected
            if len(parts_uploaded) >= expected:
                completed_ids.add(vid)
        else:
            # Tidak ada progress entry (upload manual / workflow lain):
            # Selesai jika semua part 1..N ada secara berurutan
            sorted_parts = sorted(parts_uploaded)
            if sorted_parts == list(range(1, len(sorted_parts) + 1)):
                completed_ids.add(vid)

    # List semua video di downloads/
    video_files = []
    if os.path.isdir(downloads_dir):
        for fname in os.listdir(downloads_dir):
            if fname.endswith(".mp4") and not fname.endswith(".part"):
                fpath = os.path.join(downloads_dir, fname)
                fsize = os.path.getsize(fpath)
                vid = fname.replace(".mp4", "")
                is_complete = vid in completed_ids
                video_files.append((fpath, fname, fsize, vid, is_complete))

    if video_files:
        for fpath, fname, fsize, vid, is_complete in video_files:
            if is_complete:
                parts_count = len(history.get(vid, []))
                expected = progress.get(vid, {}).get("last_part", 0)
                print(f"\n  [OK] {fname} ({fsize / (1024*1024):.0f} MB)")
                print(f"       Parts: {parts_count}/{expected} uploaded")
                total_freed += fsize
                if delete_mode:
                    try:
                        os.remove(fpath)
                        # Hapus juga meta file terkait
                        meta_path = os.path.join(downloads_dir, f"{vid}_meta.json")
                        if os.path.exists(meta_path):
                            os.remove(meta_path)
                        print(f"       -> DIHAPUS")
                    except Exception:
                        print(f"       -> GAGAL HAPUS")
            else:
                parts_count = len(history.get(vid, []))
                expected = progress.get(vid, {}).get("last_part", "?")
                print(f"\n  [--] {fname} ({fsize / (1024*1024):.0f} MB)")
                print(f"       Parts: {parts_count}/{expected} uploaded (MASIH PROSES)")
    else:
        print("\n  (tidak ada video)")

    # ================================================================
    # RINGKASAN
    # ================================================================
    print("\n" + "=" * 60)
    if delete_mode:
        print(f"  SELESAI! Total ruang dibebaskan: {total_freed / (1024**2):.1f} MB")
    else:
        print(f"  Total yang bisa dibebaskan: {total_freed / (1024**2):.1f} MB")
        print(f"\n  Untuk mengeksekusi, jalankan:")
        print(f"    python bersihkan_dalam.py --delete")
    print("=" * 60)


if __name__ == "__main__":
    main()
