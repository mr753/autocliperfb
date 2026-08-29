"""
upload_pilih_tujuan.py
======================
PILIH TUJUAN UPLOAD FACEBOOK — KHUSUS Reels.

Program ini membantu Anda memilih video siap upload dari folder 'automasi',
lalu menentukan platform tujuan secara eksplisit + konfirmasi sebelum upload
dimulai, agar video tidak terkirim ke akun yang salah.

Cara pakai:  klik UPLOAD_PILIH_TUJUAN.bat   (atau)   python upload_pilih_tujuan.py
"""

import asyncio
import os
import sys

from auto_upload_trigger import kill_browser_processes, extract_video_info, load_history
from social_uploader import main_uploader_detailed
import upload_tracker

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
AUTOMATION_DIR = os.path.join(BASE_DIR, "automasi")

MENU_TUJUAN = {
    "1": ("Facebook", ["facebook"]),
}


def list_ready_videos():
    """Ambil daftar file 'fbupload_*.mp4' di folder automasi (siap upload),
    diurutkan per (video_id, part) agar part 2 tampil sebelum part 10."""
    if not os.path.isdir(AUTOMATION_DIR):
        return []
    files = [f for f in os.listdir(AUTOMATION_DIR)
             if f.startswith("fbupload_") and f.endswith(".mp4")]
    files.sort(key=lambda f: (extract_video_info(f)[0] or "",
                              extract_video_info(f)[1] if extract_video_info(f)[1] is not None else 0))
    return files


def build_title_and_desc(filename):
    """Buat judul & deskripsi otomatis dari nama file (sama seperti auto_upload_trigger)."""
    clean = filename.replace(".mp4", "")
    parts = clean.split("_")
    if len(parts) >= 4:
        ai_title = " ".join(parts[3:]).replace("_", " ")
    else:
        ai_title = clean.replace("_", " ")
    title = f"{ai_title.title()} #shorts #podcast"[:95]
    description = (
        "Tonton sampai habis ya! Jangan lupa buat like, komen, dan subscribe channel ini.\n\n"
        "#shorts #podcast #viral #fyp #trending #indonesia"
    )
    return title, description


def choose_destination():
    """Menu pilihan tujuan upload (Meta saja). Mengembalikan daftar target, atau None bila batal."""
    print("\n" + "=" * 55)
    print("   PILIH TUJUAN UPLOAD (META: FB & IG)")
    print("=" * 55)
    for key, (label, _) in MENU_TUJUAN.items():
        print(f"  {key}. {label}")
    print("  0. Batal")
    choice = input("Pilihan (0-3): ").strip()
    if choice == "0":
        return None
    if choice not in MENU_TUJUAN:
        print("[!] Pilihan tidak valid.")
        return None
    label, targets = MENU_TUJUAN[choice]
    print(f"[*] Tujuan dipilih: {label}")
    return targets


async def main():
    kill_browser_processes()

    videos = list_ready_videos()
    if not videos:
        print("[!] Tidak ada file 'fbupload_*.mp4' di folder automasi.")
        print("    Jalankan dulu proses clipping (KLIP_UPLOAD_FB.bat) atau taruh video")
        print("    dengan nama 'fbupload_VIDEOID_PART_JUDUL.mp4' ke folder automasi.")
        return

    print("\n" + "=" * 60)
    print("   DAFTAR VIDEO SIAP UPLOAD (folder automasi)")
    print("=" * 60)
    history = load_history()
    for i, f in enumerate(videos, 1):
        vid, part = extract_video_info(f)
        flag = ""
        if vid and part and part in history.get(vid, []):
            flag = "  [SUDAH DI-UPLOAD]"
        print(f"  {i:2d}. {f}  [Video: {vid}, Part: {part}]{flag}")

    sel = input("\nPilih nomor video (0 = batal): ").strip()
    if not sel.isdigit() or not (1 <= int(sel) <= len(videos)):
        print("Dibatalkan.")
        return
    filename = videos[int(sel) - 1]
    video_path = os.path.join(AUTOMATION_DIR, filename)

    # Peringatan jika part ini sudah pernah di-upload (boleh lanjut jika
    # memang ingin di-upload ulang ke platform Meta yang belum terkirim)
    vid, part = extract_video_info(filename)
    if vid and part and part in history.get(vid, []):
        print(f"\n[!] PERINGATAN: {vid} Part {part} tercatat SUDAH PERNAH DI-UPLOAD.")
        konfirmasi = input("    Tetap upload ke akun tujuan sekarang? (ketik 'tetap' untuk lanjut): ").strip().lower()
        if konfirmasi != "tetap":
            print("Dibatalkan.")
            return

    title, description = build_title_and_desc(filename)
    print(f"\nJudul otomatis: {title}")
    edit = input("Ketik judul baru jika ingin mengganti (Enter = pakai judul di atas): ").strip()
    if edit:
        title = edit[:100]

    targets = choose_destination()
    if not targets:
        print("Dibatalkan.")
        return

    print("\n" + "=" * 60)
    print("   KONFIRMASI UPLOAD")
    print("=" * 60)
    print(f"  File     : {filename}")
    print(f"  Judul    : {title}")
    print(f"  Deskripsi: {description[:60]}...")
    print(f"  Tujuan   : {', '.join(targets)}")
    ok = input("\nMulai upload sekarang? (y/N): ").strip().lower()
    if ok not in ("y", "yes"):
        print("Dibatalkan.")
        return

    results = await main_uploader_detailed(video_path, title, description, targets=targets)

    # Kunci platform yang berhasil di tracker agar alur otomatis TIDAK mengulanginya
    # (anti double-post). Platform yang gagal tetap bisa dicoba ulang nanti.
    for platform, ok in results.items():
        if ok and vid and part:
            upload_tracker.mark_platform_done(vid, part, platform)

    ok_count = sum(1 for v in results.values() if v)
    print("\n" + "=" * 60)
    print(f"✅ HASIL: {ok_count}/{len(targets)} platform berhasil upload.")
    for platform, ok in results.items():
        print(f"    - {platform.upper()}: {'BERHASIL' if ok else 'GAGAL'}")
    if ok_count < len(targets):
        print("⚠️  Platform yang gagal tercatat — file tetap di automasi dan bisa dicoba")
        print("    ulang kapan saja (tidak ada video yang terlewat).")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
