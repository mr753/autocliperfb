"""
batch_clipper_fb.py — MODE KHUSUS FB (VIDEO PENUH PER PART)
=============================================================
Berbeda dari viral_clipper.py (yang mencari momen viral untuk YouTube),
mode ini memotong SATU video YouTube menjadi part-part BERURUTAN dari awal
sampai akhir, dengan rasio video ASLI.

- Bagian kosong di atas & bawah frame diisi teks: nomor part + judul singkat
  video, dan di bawah ditulis SUMBER = NAMA CHANNEL YouTube (aman hak cipta).
- Link sumber video SELALU ditulis di deskripsi saat upload.
- Judul, deskripsi, hashtag lengkap, dan nomor part dibuat OTOMATIS.
- Upload ke Facebook SATU PER SATU hingga semua part ter-upload.

Cara pakai:
  python batch_clipper_fb.py <youtube_url>             (part default 800 detik / 13:20 menit)
  python batch_clipper_fb.py <youtube_url> 180         (part 180 detik)
Atau klik KLIP_UPLOAD_FB.bat
"""

import asyncio
import math
import os
import re
import shutil
import sys
import time
import subprocess
from concurrent.futures import ProcessPoolExecutor, as_completed

# Aktifkan anti-sleep agar program tetap jalan walau laptop terkunci/ditinggal
try:
    import keep_awake
except ImportError:
    pass

# Console Windows default cp1252 tidak bisa menampilkan emoji (mis. 🧹) ->
# UnicodeEncodeError saat dijalankan manual dari CLI. Paksa UTF-8 agar aman.
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    except Exception:
        pass

import numpy as np
import yt_dlp
from moviepy import VideoFileClip, CompositeVideoClip, ImageClip

from yt_utils import (download_youtube, create_text_clip_fallback,
                      get_ytdlp_js_options)
from social_uploader import main_uploader_detailed
from auto_upload_trigger import (save_to_history, load_history, DONE_DIR,
                                 kill_browser_processes)
import upload_tracker

# Antrian klip Shorts + registry proyek utk web dashboard
import clip_queue

# Aktifkan anti-sleep di awal program
try:
    keep_awake.enable()
except Exception:
    pass

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
AUTOMASI_DIR = os.path.join(BASE_DIR, "automasi")

DURASI_PART_DEFAULT = 800  # detik per part (13:20 menit — optimal untuk Facebook Reels)
JEDA_ANTAR_UPLOAD = 20     # detik antara satu upload dengan berikutnya
DURASI_MIN_SPLIT = 1220    # detik (20 menit 20 detik) — jika video KURANG dari ini, upload FULL tanpa split
CANVAS_W, CANVAS_H = 1080, 1920  # kanvas vertikal
AREA_VIDEO_MAKS_H = 1480         # tinggi maks area video (sisakan atas/bawah utk teks)

# Platform tujuan upload part FB
META_TARGETS = ["facebook"]

# Hashtag lengkap untuk Facebook Reels agar menjangkau lebih banyak penonton
# Tips: gunakan campuran hashtag populer + niche untuk reach maksimal
HASHTAGS_META = (
    "#podcast #reels #viral #fyp #foryou #foryoupage #trending "
    "#reelsfb #reelsvideo #explore #indonesia #konten "
    "#hiburan #podcastindonesia #viralreels #trendingreels "
    "#fbreels #facebookreels #watch #facebookviral #reelsindonesia "
    "#podcastviral #trendingnow #viral2026 #fbreelsindonesia "
    "#komedi #kocak #seru #lucu #motivasi #inspirasi "
    "#shortsviral #reelstrending #populer #viralhariini "
    "#kontenviral #facebookvideo #reelsfyp #viralreelsindonesia"
)


# ---------------------------------------------------------------------------
# Utilitas teks & judul
# ---------------------------------------------------------------------------
def short_title(video_title, max_len=60):
    """Judul singkat untuk ditampilkan di frame dan dipakai di metadata upload."""
    t = (video_title or "").strip()
    return t if len(t) <= max_len else t[:max_len].rsplit(' ', 1)[0]


def clean_for_filename(text, max_len=40):
    """Bersihkan teks agar aman dijadikan nama file Windows."""
    clean = re.sub(r'[\\/*?:"<>|]', '', text)
    clean = re.sub(r'\s+', '_', clean).strip('_')
    return clean[:max_len] or "video"


def get_youtube_channel_name(url, timeout=45):
    """
    Ambil NAMA CHANNEL YouTube dari link sumber (metadata yt-dlp).
    Dipakai untuk teks bawah video ("Sumber: {nama channel}").
    Mengembalikan string kosong jika gagal ATAU jika yt-dlp tidak merespon
    dalam `timeout` detik (pencegah job macet selamanya di web/CLI).
    """
    def _fetch():
        with yt_dlp.YoutubeDL({'quiet': True, 'noplaylist': True,
                               'socket_timeout': 30,
                               **get_ytdlp_js_options()}) as ydl:
            info = ydl.extract_info(url, download=False)
            return (info.get('channel') or info.get('uploader') or '').strip()

    import threading
    result = {}

    def _worker():
        try:
            result['value'] = _fetch()
        except Exception as e:
            result['error'] = str(e)

    t = threading.Thread(target=_worker, daemon=True)
    t.start()
    t.join(timeout)
    if t.is_alive():
        print(f"[!] Mengambil nama channel terlalu lama (> {timeout} dtk) — "
              "dilewati (pakai URL sebagai sumber).")
        return ""
    if 'error' in result:
        print(f"[-] Gagal mengambil nama channel: {result['error']}")
        return ""
    return result.get('value', '')


def build_title_and_description(video_title, part_index, total_parts, source_url, channel_name="", full_video=False):
    """
    Judul & deskripsi otomatis yang menarik untuk Facebook Reels.
    - Jika full_video=True: judul tanpa "Part X" (video utuh).
    - Jika full_video=False: judul + nomor part.
    - Link sumber SELALU ditulis di deskripsi.
    """
    base = short_title(video_title, 60)
    sumber = f"{channel_name} - {source_url}" if channel_name else source_url

    # Deskripsi yang menarik untuk Facebook Reels
    if full_video or total_parts <= 1:
        title = f"{base}"[:95]
        description = (
            f"🎬 {base}\n\n"
            f"👇 Tonton video ini sampai habis!\n"
            f"Pastikan kamu sudah follow agar tidak ketinggalan konten seru lainnya!\n\n"
            f"💬 Kasih tau pendapatmu di kolom komentar!\n"
            f"📤 Share ke teman-teman kamu yang butuh hiburan!\n\n"
            f"🎥 Sumber: {sumber}\n\n"
            f"{HASHTAGS_META}"
        )
    else:
        title = f"{base} - Part {part_index}"[:95]
        description = (
            f"🎬 {base} (Part {part_index}/{total_parts})\n\n"
            f"👇 Tonton part ini sampai habis!\n"
            f"Bagian sebelumnya dan selanjutnya ada di profil ini ya!\n\n"
            f"💬 Kasih tau pendapatmu di kolom komentar!\n"
            f"📤 Share ke teman-teman kamu yang butuh hiburan!\n\n"
            f"🎥 Sumber: {sumber}\n\n"
            f"{HASHTAGS_META}"
        )
    return title, description


# ---------------------------------------------------------------------------
# Rendering satu part
# ---------------------------------------------------------------------------
def _test_encoder(codec, preset):
    """
    Uji encoder secara nyata dengan test encode 1 frame.
    Mengembalikan True jika encoder benar-benar bisa berjalan.
    Ini mencegah false-positive: encoder terdaftar di ffmpeg tapi
    runtime-nya tidak tersedia (mis. h264_nvenc tanpa CUDA/nvcuda.dll).
    """
    try:
        cmd = [
            'ffmpeg', '-y',
            '-f', 'lavfi', '-i', 'color=black:size=64x64:rate=1:duration=1',
            '-vframes', '1',
            '-c:v', codec,
        ]
        if preset:
            cmd += ['-preset', preset]
        cmd += ['-f', 'null', '-']
        result = subprocess.run(cmd, capture_output=True, timeout=15)
        return result.returncode == 0
    except Exception:
        return False


def _detect_hardware_encoding():
    """
    Deteksi hardware encoding (NVENC/QuickSync) yang BENAR-BENAR bisa berjalan.
    Tidak cukup cek daftar nama encoder — harus tes encode nyata agar tidak
    gagal saat runtime (mis. h264_nvenc ada di daftar tapi nvcuda.dll tidak ada).
    """
    try:
        result = subprocess.run(
            ['ffmpeg', '-encoders'],
            capture_output=True, text=True, timeout=10
        )
        encoders = result.stdout

        if 'h264_nvenc' in encoders:
            if _test_encoder('h264_nvenc', 'p4'):
                print("[HW] Menggunakan NVIDIA NVENC (h264_nvenc)")
                return 'h264_nvenc', 'p4'
            print("[HW] h264_nvenc terdaftar tapi CUDA tidak tersedia — fallback ke CPU")

        if 'h264_qsv' in encoders:
            if _test_encoder('h264_qsv', 'veryfast'):
                print("[HW] Menggunakan Intel QuickSync (h264_qsv)")
                return 'h264_qsv', 'veryfast'
            print("[HW] h264_qsv terdaftar tapi tidak bisa berjalan — fallback ke CPU")

    except Exception:
        pass

    print("[HW] Menggunakan software encoding (libx264 ultrafast)")
    return 'libx264', 'ultrafast'  # Fallback software encoding


# Cache hardware encoding detection
_HW_CODEC = None
_HW_PRESET = None


def get_hw_encoder():
    global _HW_CODEC, _HW_PRESET
    if _HW_CODEC is None:
        _HW_CODEC, _HW_PRESET = _detect_hardware_encoding()
    return _HW_CODEC, _HW_PRESET


def make_background(size, color=(16, 16, 24), duration=None):
    """Latar belakang polos gelap (tanpa ImageMagick)."""
    arr = np.zeros((size[1], size[0], 3), dtype=np.uint8)
    arr[:, :] = color
    return ImageClip(arr).with_duration(duration)


def _part_file_is_corrupt(path, min_ok_bytes=1_000_000):
    """Deteksi file part korup: 0 byte atau jauh lebih kecil dari ukuran wajar
    (hasil render terpotong/disk penuh). Part 120 dtk sehat biasanya 8-11 MB;
    file 19 KB seperti kasus PSnzp5B-nwY pasti korup dan hanya menyebabkan
    timeout berulang di Meta. Mengembalikan True jika korup/hilang."""
    try:
        size = os.path.getsize(path)
    except OSError:
        return True
    return size <= 0 or size < min_ok_bytes


# Cache untuk text clips (dibuat sekali, dipakai berulang)
_text_clip_cache: dict[tuple, object] = {}


def get_cached_text_clip(text, font_size, color, stroke_color, stroke_width, size):
    """Ambil text clip dari cache atau buat baru."""
    key = (text, font_size, color, stroke_color, stroke_width, tuple(size) if size else None)
    if key not in _text_clip_cache:
        _text_clip_cache[key] = create_text_clip_fallback(
            text, font_size=font_size, color=color, stroke_color=stroke_color,
            stroke_width=stroke_width, size=size
        )
    return _text_clip_cache[key]


def ffmpeg_fast_copy(video_path, start_time, duration, out_path):
    """Copy video segment menggunakan ffmpeg (tanpa re-encode, sangat cepat)."""
    cmd = [
        'ffmpeg', '-y',
        '-ss', str(start_time),
        '-i', video_path,
        '-t', str(duration),
        '-c', 'copy',
        '-avoid_negative_ts', 'make_zero',
        out_path
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, timeout=300)
        return result.returncode == 0 and os.path.exists(out_path)
    except Exception:
        return False


def render_part(video_path, video_title, source_url, part_index, total_parts,
                part_duration, out_path, channel_name=""):
    """
    Potong 1 segmen dari video sumber, komposisi ke kanvas vertikal:
      - video asli (rasio asli) di tengah,
      - teks PART + judul singkat di area atas,
      - teks SUMBER (NAMA CHANNEL YouTube) di area bawah (aman hak cipta).
    Mengembalikan True jika berhasil dirender.
    """
    start = (part_index - 1) * part_duration
    end = start + part_duration

    with VideoFileClip(video_path) as video:
        if start >= video.duration:
            return False
        end = min(end, video.duration)

        clip = video.subclipped(start, end)
        dur = clip.duration
        if dur <= 0:
            return False

        komponen = [make_background((CANVAS_W, CANVAS_H), duration=dur)]

        # Video asli: rasio asli, muat dalam area tengah tanpa dipotong
        w, h = clip.size
        scale = min(CANVAS_W / w, AREA_VIDEO_MAKS_H / h)
        new_w = max(1, int(w * scale))
        new_h = max(1, int(h * scale))
        vclip = clip.resized(width=new_w, height=new_h)
        pos_y = 160 + (AREA_VIDEO_MAKS_H - new_h) // 2
        komponen.append(vclip.with_position(('center', pos_y)).with_duration(dur))

        # Teks atas: nomor part + judul singkat (dari cache)
        txt_label = get_cached_text_clip(
            f"PART {part_index} / {total_parts}",
            font_size=66, color='yellow', stroke_color='black', stroke_width=3,
            size=(950, None),
        )
        if txt_label:
            komponen.append(txt_label.with_position(('center', 70)).with_duration(dur))

        txt_title = get_cached_text_clip(
            short_title(video_title, 70),
            font_size=38, color='white', stroke_color='black', stroke_width=2,
            size=(950, None),
        )
        if txt_title:
            komponen.append(txt_title.with_position(('center', 180)).with_duration(dur))

        # Teks bawah: SUMBER = NAMA CHANNEL YouTube (aman hak cipta);
        # link sumber tetap ditulis di deskripsi saat upload.
        nama_sumber = channel_name if channel_name else source_url
        txt_src = get_cached_text_clip(
            f"Sumber: {nama_sumber}",
            font_size=32, color='#dddddd', stroke_color='black', stroke_width=2,
            size=(950, None),
        )
        if txt_src:
            komponen.append(txt_src.with_position(('center', 1780)).with_duration(dur))

        final = CompositeVideoClip(komponen)
        
        # Gunakan hardware encoding jika tersedia
        hw_codec, hw_preset = get_hw_encoder()
        
        # Tentukan temp audio file di folder yang SAMA dengan output agar
        # tidak tabrakan antar parallel workers dan tidak berserakan di root.
        out_dir = os.path.dirname(os.path.abspath(out_path))
        out_base = os.path.splitext(os.path.basename(out_path))[0]
        temp_audio = os.path.join(out_dir, f"{out_base}_TEMP_audio.mp4")
        
        try:
            final.write_videofile(out_path, codec=hw_codec, audio_codec="aac",
                                  fps=30, preset=hw_preset,
                                  threads=8, logger="bar",
                                  temp_audiofile=temp_audio)
        finally:
            # Bersihkan temp audio jika masih tersisa (crash/exception)
            try:
                if os.path.exists(temp_audio):
                    os.remove(temp_audio)
            except Exception:
                pass
    return True


def _render_part_worker(args):
    """Worker function untuk parallel rendering."""
    (video_path, video_title, source_url, part_index, total_parts,
     part_duration, out_path, channel_name) = args
    try:
        ok = render_part(video_path, video_title, source_url, part_index,
                         total_parts, part_duration, out_path, channel_name)
        return (part_index, ok, out_path)
    except Exception as e:
        import traceback
        print(f"[!] Error rendering part {part_index}: {e}")
        print(traceback.format_exc())
        return (part_index, False, out_path)


# ---------------------------------------------------------------------------
# Konfirmasi upload (mendukung mode non-interaktif dari web dashboard)
# ---------------------------------------------------------------------------
def resolve_upload_confirm():
    """
    Tentukan jawaban konfirmasi upload ke FB.
      - Jika env KLIP_AUTO_UPLOAD diset (y/n) -> dipakai LANGSUNG tanpa prompt.
        (Digunakan web dashboard: di web tidak bisa diketik y/n di CMD.)
      - Jika tidak diset -> prompt interaktif seperti biasa (pemakaian manual).
    """
    auto = os.environ.get("KLIP_AUTO_UPLOAD", "").strip().lower()
    if auto in ("y", "yes", "1", "true"):
        return "y"
    if auto in ("n", "no", "0", "false"):
        return "n"
    return input("Mulai upload ke FB sekarang? (y/N): ").strip().lower()


# ---------------------------------------------------------------------------
# Pembersihan otomatis proyek yang selesai 100%
# ---------------------------------------------------------------------------
def cleanup_fb_project(video_id):
    """
    Bersihkan file proyek FB/IG setelah SEMUA part video_id berhasil ter-upload (100%).
    Hanya menghapus file milik video_id ini — TIDAK mengubah alur upload FB/IG:
      - part yang sudah ter-upload di automasi/done/ (+ duplikat tertinggal di automasi/)
      - video sumber hasil download di downloads/{video_id}.mp4
      - cache transkripsi & klip viral terkait video_id (jika ada)
      - metadata cache (_meta.json) di downloads/
      - debug_meta/ (screenshot & text debug)
    RIWAYAT upload (upload_history.json) TIDAK dihapus -> mencegah upload ganda.
    """
    freed = 0
    deleted = []

    def _hapus(path, is_dir=False):
        nonlocal freed, deleted
        try:
            if is_dir:
                if os.path.isdir(path):
                    shutil.rmtree(path)
                    deleted.append(path)
                return
            if os.path.isfile(path):
                freed += os.path.getsize(path)
                os.remove(path)
                deleted.append(path)
        except Exception as e:
            print(f"[-] Gagal menghapus {path}: {e}")

    try:
        # 1. Part di automasi/done/ — SELALU aman (hanya berisi part yang sudah ter-upload)
        done_folder = os.path.join(AUTOMASI_DIR, "done")
        if os.path.isdir(done_folder):
            for name in os.listdir(done_folder):
                if name.startswith(f"fbupload_{video_id}_") and name.endswith(".mp4"):
                    _hapus(os.path.join(done_folder, name))

        # 1b. Duplikat tertinggal di automasi/ — HANYA jika part-nya tercatat di riwayat
        #     (file yang belum pernah ter-upload TIDAK disentuh agar tidak kehilangan data)
        hist = set(load_history().get(video_id, []))
        if os.path.isdir(AUTOMASI_DIR):
            for name in os.listdir(AUTOMASI_DIR):
                if name.startswith(f"fbupload_{video_id}_") and name.endswith(".mp4"):
                    # Ekstrak part_no dari nama file (format baru maupun lama)
                    try:
                        after_id = name.split(f"fbupload_{video_id}_")[1]
                        part_no = int(after_id.split("_")[0].split(".")[0])
                    except Exception:
                        part_no = -1
                    if part_no in hist:
                        _hapus(os.path.join(AUTOMASI_DIR, name))

        # 2. Video sumber hasil download (paling memakan ruang)
        _hapus(os.path.join(BASE_DIR, "downloads", f"{video_id}.mp4"))

        # 3. Cache transkripsi Whisper & folder klip viral (jika ada)
        _hapus(os.path.join(BASE_DIR, "cache", "transcriptions",
                            f"transcription_{video_id}.json"))
        _hapus(os.path.join(BASE_DIR, "output_clips", video_id), is_dir=True)

        # 4. Metadata cache (_meta.json) di downloads/
        _hapus(os.path.join(BASE_DIR, "downloads", f"{video_id}_meta.json"))
    except Exception as e:
        print(f"[-] Error saat pembersihan proyek {video_id}: {e}")

    # ================================================================
    # BERSIHKAN SAMPAH TEKNIS (berlaku untuk SEMUA proyek)
    # ================================================================
    try:
        downloads_dir = os.path.join(BASE_DIR, "downloads")
        if os.path.isdir(downloads_dir):
            for fname in os.listdir(downloads_dir):
                # 5. Hapus file .part (download tidak lengkap)
                if fname.endswith(".part"):
                    try:
                        fpath = os.path.join(downloads_dir, fname)
                        freed += os.path.getsize(fpath)
                        os.remove(fpath)
                        deleted.append(fpath)
                    except Exception:
                        pass
                # 6. Hapus file _meta.json (metadata cache)
                elif fname.endswith("_meta.json"):
                    try:
                        fpath = os.path.join(downloads_dir, fname)
                        freed += os.path.getsize(fpath)
                        os.remove(fpath)
                        deleted.append(fpath)
                    except Exception:
                        pass

        # 7. Hapus folder debug_meta/ (screenshot & text debug)
        debug_dir = os.path.join(BASE_DIR, "debug_meta")
        if os.path.isdir(debug_dir):
            debug_files = os.listdir(debug_dir)
            if debug_files:
                for fname in debug_files:
                    try:
                        fpath = os.path.join(debug_dir, fname)
                        freed += os.path.getsize(fpath)
                        os.remove(fpath)
                    except Exception:
                        pass
                deleted.append(f"debug_meta ({len(debug_files)} files)")

        # 8. Hapus file temp fbupload_*TEMP* di root (hasil render gagal)
        for fname in os.listdir(BASE_DIR):
            if fname.startswith("fbupload_") and "TEMP" in fname and fname.endswith(".mp4"):
                try:
                    fpath = os.path.join(BASE_DIR, fname)
                    freed += os.path.getsize(fpath)
                    os.remove(fpath)
                    deleted.append(fpath)
                except Exception:
                    pass

        # 9. Bersihkan __pycache__
        pycache_dir = os.path.join(BASE_DIR, "__pycache__")
        if os.path.isdir(pycache_dir):
            shutil.rmtree(pycache_dir, ignore_errors=True)
            deleted.append("__pycache__")
    except Exception as e:
        print(f"[-] Error saat pembersihan sampah teknis: {e}")

    if deleted:
        print("\n" + "=" * 60)
        print(f"[CLEAN] Proyek {video_id} SELESAI 100% - pembersihan otomatis:")
        for d in deleted:
            name = os.path.basename(d) if os.path.isfile(d) else d
            print(f"   - Hapus: {name}")
        print(f"   [SAVE] Ruang dibebaskan: {freed / (1024 ** 2):.1f} MB")
        print("   (Riwayat upload dipertahankan agar tidak pernah ter-upload ganda.)")
        print("=" * 60)
    else:
        print(f"\n[=] Proyek {video_id} sudah bersih (tidak ada file tersisa).")


# ---------------------------------------------------------------------------
# Upload berurutan ke FB
# ---------------------------------------------------------------------------
async def upload_all(rendered, video_id, video_title, source_url, total_parts,
                     channel_name="", full_video=False):
    done_dir = DONE_DIR
    if not os.path.exists(done_dir):
        os.makedirs(done_dir)

    history = load_history()
    success_count = 0
    failed = []

    for i, (part_index, dest_name, dest_path) in enumerate(rendered):
        # Proteksi file korup (0 byte / ukuran abnormal) yang tersisa dari sesi
        # lama — file rusak TIDAK bisa diproses Meta dan hanya menyebabkan timeout.
        if _part_file_is_corrupt(dest_path):
            print(f"[!] Part {part_index} hilang/korup — dilewati (tidak di-upload).")
            failed.append(part_index)
            try:
                if os.path.exists(dest_path):
                    os.remove(dest_path)
            except Exception:
                pass
            continue
        if part_index in history.get(video_id, []):
            print(f"[=] Part {part_index} sudah pernah di-upload. Dilewati.")
            try:
                os.rename(dest_path, os.path.join(done_dir, dest_name))
            except Exception:
                pass
            continue

        # ANTI VIDEO TERLEWAT: hanya platform Meta yang BELUM berhasil dijalankan
        # (yang sudah sukses tetap terkunci -> tidak pernah double-post).
        pending = upload_tracker.get_pending_targets(video_id, part_index, META_TARGETS)
        if not pending:
            print(f"[=] Part {part_index} sudah tercatat sukses di semua platform Meta. Dilewati.")
            # Amankan ke riwayat juga (jika belum) agar tidak dianggap pending lagi
            if part_index not in history.get(video_id, []):
                save_to_history(video_id, part_index)
                history.setdefault(video_id, []).append(part_index)
            try:
                os.rename(dest_path, os.path.join(done_dir, dest_name))
            except Exception:
                pass
            continue

        title, description = build_title_and_description(
            video_title, part_index, total_parts, source_url, channel_name,
            full_video=full_video
        )
        print(f"\n--- Upload Part {part_index}/{total_parts} ke {', '.join(pending).upper()} ---")
        print(f"    Judul: {title}")

        ok = False
        try:
            results = await main_uploader_detailed(dest_path, title, description,
                                                   targets=pending)
            for platform, res in results.items():
                if res:
                    upload_tracker.mark_platform_done(video_id, part_index, platform)
                    print(f"    [OK] {platform.upper()} ter-upload.")
                else:
                    print(f"    [X] {platform.upper()} GAGAL — akan dicoba ulang pada sesi berikutnya.")
            ok = upload_tracker.is_fully_done(video_id, part_index, META_TARGETS)
        except Exception as e:
            print(f"[-] Error upload part {part_index}: {e}")
            ok = False

        if ok:
            success_count += 1
            save_to_history(video_id, part_index)
            history.setdefault(video_id, []).append(part_index)
            try:
                os.rename(dest_path, os.path.join(done_dir, dest_name))
            except Exception:
                pass
            print(f"[OK] Part {part_index} ter-upload lengkap (FB).")
        else:
            failed.append(part_index)
            print(f"[X] Part {part_index} belum tuntas — file tetap di automasi dan akan "
                  f"dicoba ulang otomatis pada sesi berikutnya (hanya platform tersisa).")
            print("\n[STOP] Sesi DIHENTIKAN agar urutan part di FB tetap berurutan.")
            print(f"   Part {part_index + 1} ke atas menunggu sampai part {part_index} berhasil.")
            print("   Jalankan ulang program ini untuk melanjutkan otomatis dari part yang gagal.")
            break

        if i < len(rendered) - 1:
            print(f"[*] Jeda {JEDA_ANTAR_UPLOAD} detik sebelum part berikutnya...")
            await asyncio.sleep(JEDA_ANTAR_UPLOAD)

    print("\n" + "=" * 60)
    print(f"HASIL: {success_count} part ter-upload.")
    if failed:
        print(f"GAGAL ({len(failed)}): part {failed}")
    print("=" * 60)

    # Pembersihan otomatis HANYA jika proyek benar-benar 100% selesai:
    # 1) ada part yang diproses (jangan bersihkan jika tidak ada part), DAN
    # 2) tidak ada part yang GAGAL upload, DAN
    # 3) SEMUA part yang diharapkan sudah tercatat di riwayat (len(history) >= total_parts)
    #    -> melindungi jika ada part yang gagal di-RENDER (video sumber tetap disimpan).
    if rendered and not failed and len(history.get(video_id, [])) >= total_parts:
        cleanup_fb_project(video_id)
    else:
        print("\n[=] Proyek belum 100% (ada part gagal / belum lengkap) — pembersihan DILEWATI"
              " agar part bisa dicoba ulang pada sesi berikutnya.")


# ---------------------------------------------------------------------------
# Alur utama
# ---------------------------------------------------------------------------
def main():
    if len(sys.argv) < 2:
        print("Usage: python batch_clipper_fb.py <youtube_url> [durasi_part_detik]")
        print("Example: python batch_clipper_fb.py https://www.youtube.com/watch?v=XXXX")
        sys.exit(1)

    source_url = sys.argv[1]
    part_duration = DURASI_PART_DEFAULT
    if len(sys.argv) >= 3:
        try:
            part_duration = max(10, int(sys.argv[2]))
        except ValueError:
            pass

    print("=" * 60)
    print("   KLIP BATCH KHUSUS FB (video penuh -> part berurutan)")
    print("=" * 60)

    # 1. Unduh (atau pakai cache) video YouTube
    video_path, video_title, video_id = download_youtube(source_url)

    # 1b. Ambil nama channel YouTube untuk teks bawah video (sumber)
    channel_name = get_youtube_channel_name(source_url)

    # 1c. Kunci sumber proyek di registry agar web bisa menemukan link aslinya
    clip_queue.register_project(video_id, "reels", source_url, video_title)

    # 2. Hitung jumlah part dari durasi total
    # Cek cache metadata untuk memastikan total_parts KONSISTEN antar sesi
    meta_cache_path = os.path.join(BASE_DIR, "downloads", f"{video_id}_meta.json")
    cached_meta = None
    if os.path.exists(meta_cache_path):
        try:
            import json as _json
            with open(meta_cache_path, "r", encoding="utf-8") as f:
                cached_meta = _json.load(f)
        except Exception:
            cached_meta = None

    with VideoFileClip(video_path) as v:
        total_duration = v.duration

    # LOGIKA SPLITTING BARU:
    # - Jika durasi video < 20 menit 20 detik (1220 detik) → upload FULL (1 part, tanpa split)
    # - Jika durasi video >= 20 menit 20 detik → split menjadi part-part
    upload_full_video = total_duration < DURASI_MIN_SPLIT

    if upload_full_video:
        total_parts = 1
        print(f"[*] Video pendek ({total_duration:.1f} dtk < {DURASI_MIN_SPLIT} dtk) → upload FULL tanpa split.")
    elif cached_meta and cached_meta.get("part_duration") == part_duration:
        total_parts = cached_meta["total_parts"]
        print(f"[*] Menggunakan cached: {total_parts} part (durasi cached: {cached_meta.get('duration', '?')}s)")
    else:
        total_parts = max(1, math.ceil(total_duration / part_duration))
        # Part terakhir yang sangat pendek (sisa < 30% durasi part) digabung ke part
        # sebelumnya.
        if total_parts > 1:
            sisa = total_duration - (total_parts - 1) * part_duration
            if sisa < part_duration * 0.3:
                total_parts -= 1
                print(f"[*] Part terakhir terlalu pendek ({sisa:.1f} dtk) — digabung, jadi {total_parts} part.")

    # Simpan cache metadata
    try:
        import json as _json
        meta_data = {
            "video_id": video_id,
            "title": video_title,
            "duration": total_duration,
            "total_parts": total_parts,
            "part_duration": part_duration if not upload_full_video else total_duration,
            "upload_full": upload_full_video,
            "created": time.time(),
        }
        os.makedirs(os.path.dirname(meta_cache_path), exist_ok=True)
        with open(meta_cache_path, "w", encoding="utf-8") as f:
            _json.dump(meta_data, f, indent=2, ensure_ascii=False)
        print(f"[*] Cache metadata tersimpan: {meta_cache_path}")
    except Exception as e:
        print(f"[!] Gagal menyimpan cache metadata: {e}")

    print(f"[*] Video : {video_title}")
    if upload_full_video:
        print(f"[*] Durasi: {total_duration / 60:.1f} menit -> UPLOAD FULL (tanpa split)")
    else:
        print(f"[*] Durasi: {total_duration / 60:.1f} menit -> {total_parts} part @ {part_duration}s")
    print(f"[*] Sumber: {source_url}")
    print(f"[*] Channel: {channel_name or '(tidak diketahui)'}")

    if not os.path.exists(AUTOMASI_DIR):
        os.makedirs(AUTOMASI_DIR)

    # 2b. Bersihkan file ORPHANED (nama lama dengan video_id sama tapi judul berbeda)
    # Ini terjadi jika judul YouTube berubah antar sesi → file lama menumpuk.
    history = load_history()
    if os.path.isdir(AUTOMASI_DIR):
        for name in os.listdir(AUTOMASI_DIR):
            if not name.startswith(f"fbupload_{video_id}_") or not name.endswith(".mp4"):
                continue
            # Format baru: fbupload_{id}_{part}.mp4 (exact 2 underscore setelah id)
            # Format lama: fbupload_{id}_{part}_{judul}.mp4 (3+ underscore setelah id)
            after_id = name.split(f"fbupload_{video_id}_")[1]
            parts = after_id.split("_")
            if len(parts) < 1:
                continue
            try:
                part_no = int(parts[0].split(".")[0])
            except ValueError:
                continue
            # Jika ini file lama (punya judul di nama) DAN part sudah di-upload → hapus
            is_old_format = len(parts) > 1 and not parts[1].startswith("mp4")
            if is_old_format and part_no in history.get(video_id, []):
                print(f"[CLEAN] Menghapus file lama (orphaned): {name}")
                try:
                    os.remove(os.path.join(AUTOMASI_DIR, name))
                except Exception:
                    pass

    # 3. Render / siapkan file untuk upload
    rendered = []

    if upload_full_video:
        # Mode FULL VIDEO: upload tanpa split — salin langsung dari video sumber
        dest_name = f"fbupload_{video_id}_1.mp4"
        dest_path = os.path.join(AUTOMASI_DIR, dest_name)
        if os.path.exists(dest_path) and _part_file_is_corrupt(dest_path):
            try:
                os.remove(dest_path)
            except Exception:
                pass
        if not os.path.exists(dest_path):
            print(f"[*] Menyalin video full untuk upload (durasi {total_duration:.1f}s)...")
            shutil.copy2(video_path, dest_path)
            print(f"[OK] Video full disalin ke: {dest_path}")
        if not _part_file_is_corrupt(dest_path):
            rendered.append((1, dest_name, dest_path))
        else:
            print(f"[-] File full video korup — dilewati.")
    else:
        # Mode SPLIT: render tiap part (skip yang sudah ada -> resume otomatis)
        # Kumpulkan part yang perlu di-render
        parts_to_render = []
        parts_existing = []
        
        for part_index in range(1, total_parts + 1):
            dest_name = f"fbupload_{video_id}_{part_index}.mp4"
            dest_path = os.path.join(AUTOMASI_DIR, dest_name)
            
            if os.path.exists(dest_path) and _part_file_is_corrupt(dest_path):
                print(f"[!] Part {part_index} korup (ukuran tidak wajar) — dihapus & dirender ulang.")
                try:
                    os.remove(dest_path)
                except Exception:
                    pass
            
            if not os.path.exists(dest_path):
                t0 = (part_index - 1) * part_duration
                t1 = min(part_index * part_duration, total_duration)
                print(f"[*] Part {part_index} perlu di-render ({t0:.0f}s - {t1:.0f}s)")
                parts_to_render.append((
                    video_path, video_title, source_url, part_index,
                    total_parts, part_duration, dest_path, channel_name
                ))
            else:
                print(f"[=] Part {part_index} sudah ada (skip rendering)")
                parts_existing.append((part_index, dest_name, dest_path))
        
        # Render paralel jika ada part yang perlu di-render
        if parts_to_render:
            # Batasi max 2 worker paralel — rendering video sangat berat di RAM/GPU.
            # Lebih dari 2 worker berisiko crash jika RAM terbatas.
            num_workers = min(len(parts_to_render), min(os.cpu_count() or 4, 2))
            print(f"\n[*] MERENDER {len(parts_to_render)} part secara paralel (workers: {num_workers})")
            t_render_start = time.time()
            
            with ProcessPoolExecutor(max_workers=num_workers) as executor:
                futures = {executor.submit(_render_part_worker, args): args for args in parts_to_render}
                
                for future in as_completed(futures):
                    part_index, ok, out_path = future.result()
                    if ok:
                        print(f"[OK] Part {part_index} selesai dirender")
                    else:
                        print(f"[-] Gagal merender part {part_index}")
            
            t_render_elapsed = time.time() - t_render_start
            print(f"[OK] Semua part selesai dirender ({t_render_elapsed:.1f} detik)")
        
        # Kumpulkan semua part yang siap
        for part_index in range(1, total_parts + 1):
            dest_name = f"fbupload_{video_id}_{part_index}.mp4"
            dest_path = os.path.join(AUTOMASI_DIR, dest_name)
            
            if _part_file_is_corrupt(dest_path):
                print(f"[!] Part {part_index} tetap korup — dilewati (tidak akan di-upload).")
                try:
                    os.remove(dest_path)
                except Exception:
                    pass
                continue
            
            rendered.append((part_index, dest_name, dest_path))

    print(f"\n[+] Selesai: {len(rendered)} part siap upload "
          f"(tersimpan di folder automasi/).")

    # 3b. Kirim notifikasi Telegram — render selesai, siap upload
    try:
        from notifier import notify_render_complete
        notify_render_complete(video_id, video_title, channel_name, len(rendered), source_url)
    except Exception:
        pass  # Notifikasi optional — jangan ganggu alur utama

    # 4. Konfirmasi & upload otomatis ke FB satu per satu
    print("\n" + "=" * 60)
    print("   UPLOAD OTOMATIS KE FACEBOOK (SATU PER SATU)")
    print("=" * 60)
    # Bersihkan browser lama yang mungkin mengunci profil (cegah gagal buka browser)
    kill_browser_processes()
    confirm = resolve_upload_confirm()
    if confirm not in ("y", "yes"):
        print("\nDibatalkan. Part tersimpan di folder automasi/ (awalan 'fbupload_' —")
        print("tidak akan ikut ter-upload ke YouTube oleh auto_upload_trigger).")
        print("Jalankan ulang program ini nanti untuk melanjutkan secara otomatis.")
        return

    asyncio.run(upload_all(rendered, video_id, video_title, source_url, total_parts,
                           channel_name, full_video=upload_full_video))


if __name__ == "__main__":
    main()
