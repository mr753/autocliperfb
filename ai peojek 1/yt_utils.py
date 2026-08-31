"""
yt_utils.py — UTILITAS BERSAMA YouTube (yt-dlp + teks fallback)
===============================================================
Helper yang DIBUTUHKAN oleh batch_clipper_fb.py (program FB/IG) dan
viral_clipper.py (program YouTube/TikTok di folder 'ai projek 2'):

  - download_youtube(url)          -> (path_video, judul, video_id)
  - create_text_clip_fallback(...) -> teks tanpa ImageMagick (pakai Pillow)
  - get_ytdlp_js_options()         -> opsi yt-dlp + runtime JS (node/deno)

Tujuannya agar tiap program hanya berisi SATU algoritma (FB/IG atau
YT/TikTok) tanpa saling mengimpor file algoritma lawan.
"""

import os
import sys
import shutil
import subprocess
from moviepy import ImageClip
from PIL import Image, ImageDraw, ImageFont
import numpy as np


def log(message):
    print(message, file=sys.stderr, flush=True)


# =====================================================================
# JS RUNTIME UNTUK yt-dlp (SOLUSI WARNING "No supported JavaScript runtime")
# =====================================================================
# yt-dlp terbaru butuh runtime JS (deno/node) + remote component EJS agar
# ekstraksi YouTube lengkap (tanpa ini: warning + sebagian format hilang).
# Solusi otomatis: pakai node/deno yang ada; jika tidak ada, unduh Deno
# sekali ke folder tools/.
_JS_RUNTIMES_CACHE = None


def _download_deno(dest):
    """Unduh deno.exe (Windows x64) dari rilis resmi - sekali saja."""
    import socket
    import urllib.request
    import zipfile

    url = ("https://github.com/denoland/deno/releases/latest/download/"
           "deno-x86_64-pc-windows-msvc.zip")
    tmp = dest + ".part.zip"
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    log("[*] JS runtime belum ada - mengunduh Deno (sekali saja, +/- 40 MB)...")
    try:
        # Timeout agar unduhan tidak menggantung job selamanya
        socket.setdefaulttimeout(60)
        urllib.request.urlretrieve(url, tmp)
        with zipfile.ZipFile(tmp) as z:
            z.extract("deno.exe", os.path.dirname(dest))
        os.remove(tmp)
        # Verifikasi binary benar-benar jalan sebelum dipercaya
        subprocess.run([dest, "--version"], capture_output=True, timeout=15)
        log("[+] Deno terpasang di tools/deno.exe")
    except Exception as e:
        log(f"[!] Gagal mengunduh Deno: {e}")
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except Exception:
                pass
        if os.path.exists(dest):
            try:
                os.remove(dest)
            except Exception:
                pass


def _detect_js_runtime():
    """Cari JS runtime untuk yt-dlp. Prioritas: node -> deno (PATH) -> deno tools/."""
    base = os.path.dirname(os.path.abspath(__file__))
    local_deno = os.path.join(base, "tools", "deno.exe")
    try:
        if shutil.which("node"):
            return {"node": {}}
        if shutil.which("deno"):
            return {"deno": {}}
        if os.path.exists(local_deno):
            # Verifikasi binary cached masih valid (hapus bila korup)
            try:
                subprocess.run([local_deno, "--version"],
                               capture_output=True, timeout=15)
            except Exception:
                try:
                    os.remove(local_deno)
                except Exception:
                    pass
        if os.path.exists(local_deno):
            return {"deno": {"path": local_deno}}
        _download_deno(local_deno)
        if os.path.exists(local_deno):
            return {"deno": {"path": local_deno}}
    except Exception as e:
        log(f"[!] Gagal menyiapkan JS runtime: {e}")
    return {}


def get_ytdlp_js_options():
    """
    Opsi yt-dlp agar ekstraksi YouTube modern berjalan penuh:
      - js_runtimes: runtime JS (node/deno) untuk menyelesaikan challenge,
      - remote_components: ['ejs:github'] (penyelesai script challenge, rekomendasi resmi).
    Hasil di-cache agar hanya dideteksi/diunduh sekali per proses.
    """
    global _JS_RUNTIMES_CACHE
    if _JS_RUNTIMES_CACHE is None:
        _JS_RUNTIMES_CACHE = _detect_js_runtime()
    opts = {}
    if _JS_RUNTIMES_CACHE:
        opts["js_runtimes"] = _JS_RUNTIMES_CACHE
        opts["remote_components"] = ["ejs:github"]
    return opts


# =====================================================================
# DOWNLOAD YOUTUBE (RESUME SUPPORTED)
# =====================================================================
def download_youtube(url, output_dir="downloads"):
    import yt_dlp

    if not os.path.exists(output_dir):
        os.makedirs(output_dir)

    log(f"[*] Mengambil informasi video dari YouTube...")
    with yt_dlp.YoutubeDL({'quiet': True, 'socket_timeout': 30,
                           **get_ytdlp_js_options()}) as ydl:
        try:
            info = ydl.extract_info(url, download=False)
            video_id = info['id']
            video_title = info['title']
            log(f"[+] Info video didapat: {video_title} [{video_id}]")
        except Exception as e:
            log(f"[-] Gagal mendapatkan informasi video. Error: {e}")
            sys.exit(1)

    expected_path = os.path.join(output_dir, f"{video_id}.mp4")
    if os.path.exists(expected_path):
        log(f"[=] Video sudah ada: {expected_path}")
        return expected_path, video_title, video_id

    # User agent modern agar YouTube tidak blokir request (403 Forbidden)
    _UA = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    )

    # Progress hook: cetak progress ke stderr dengan newline agar web dashboard
    # tidak menganggap proses macet (tanpa ini, yt-dlp pakai \r yang tidak
    # menghasilkan baris baru -> web UI tidak melihat aktivitas).
    def _progress_hook(d):
        if d['status'] == 'downloading':
            total = d.get('total_bytes') or d.get('total_bytes_estimate') or 0
            downloaded = d.get('downloaded_bytes', 0)
            speed = d.get('speed')
            eta = d.get('eta')
            if total > 0:
                pct = (downloaded / total) * 100
                speed_str = f"{speed/1024/1024:.1f}MiB/s" if speed else "..."
                eta_str = f"ETA {eta//60}:{eta%60:02d}" if eta else "ETA ?"
                log(f"[download] {pct:.1f}% of {total/1024/1024:.1f}MiB at {speed_str} {eta_str}")
        elif d['status'] == 'finished':
            log(f"[download] Selesai mengunduh video.")

    ydl_opts = {
        'format': 'bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/bestvideo[height<=1080]/best[height<=1080]/best',
        'outtmpl': f'{output_dir}/%(id)s.%(ext)s',
        'quiet': True,
        'socket_timeout': 30,
        'http_headers': {'User-Agent': _UA},
        'extractor_args': {'youtube': {'player_client': ['web', 'android']}},
        'geo_bypass': True,
        'nocheckcertificate': True,
        'progress_hooks': [_progress_hook],
        # OPTIMASI: Download fragment paralel & retry lebih agresif
        'concurrent_fragment_downloads': 4,  # Download 4 fragment bersamaan
        'fragment_retries': 5,               # Retry fragment gagal sampai 5x
        'retries': 10,                       # Retry keseluruhan sampai 10x
        'http_chunk_size': 10485760,         # Chunk 10MB untuk transfer lebih efisien
        **get_ytdlp_js_options(),
    }

    log(f"[*] Mengunduh video...")
    # Retry otomatis: koneksi tidak stabil sering memotong download di tengah
    # (yt_dlp.utils.DownloadError: 'X bytes read, Y more expected'). File .part
    # dilanjutkan (continuedl) sehingga percobaan ulang tidak mulai dari nol.
    DOWNLOAD_RETRIES = 3
    last_err = None
    for attempt in range(1, DOWNLOAD_RETRIES + 1):
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=True)
            return os.path.join(output_dir, f"{video_id}.mp4"), info['title'], video_id
        except Exception as e:
            last_err = e
            log(f"[!] Download gagal (percobaan {attempt}/{DOWNLOAD_RETRIES}): {e}")
            if attempt < DOWNLOAD_RETRIES:
                import time as _t
                _t.sleep(10 * attempt)   # jeda makin lama antar percobaan
    log(f"[-] Download video GAGAL setelah {DOWNLOAD_RETRIES} percobaan: {last_err}")
    sys.exit(1)


# =====================================================================
# FALLBACK TEXT RENDERING (TANPA IMAGEMAGICK)
# =====================================================================
def create_text_clip_fallback(text, font_size=50, color='white', stroke_color='black', stroke_width=2, size=None, font_path="C:\\Windows\\Fonts\\arial.ttf"):
    """
    Membuat MoviePy ImageClip berisi teks menggunakan Pillow.
    Berguna jika ImageMagick tidak terinstal.
    """
    try:
        # Load font
        try:
            font = ImageFont.truetype(font_path, font_size)
        except Exception:
            font = ImageFont.load_default()  # type: ignore[assignment]

        # Tentukan lebar maksimal
        max_w = size[0] if size and size[0] else 1000

        # Sederhanakan wrapping teks (Pillow tidak punya auto-wrap yang canggih)
        words = text.split(' ')
        lines = []
        current_line: list[str] = []

        for word in words:
            test_line = ' '.join(current_line + [word])
            # getbbox returns (left, top, right, bottom)
            bbox = font.getbbox(test_line)
            if bbox[2] - bbox[0] <= max_w:
                current_line.append(word)
            else:
                lines.append(' '.join(current_line))
                current_line = [word]
        lines.append(' '.join(current_line))
        wrapped_text = '\n'.join(lines)

        # Hitung ukuran gambar hasil wrapping
        dummy_img = Image.new('RGBA', (1, 1), (0, 0, 0, 0))
        draw = ImageDraw.Draw(dummy_img)
        final_bbox = draw.multiline_textbbox((0, 0), wrapped_text, font=font, stroke_width=stroke_width)

        w = final_bbox[2] - final_bbox[0] + 40  # Padding ekstra
        h = final_bbox[3] - final_bbox[1] + 40

        # Buat gambar transparan
        img = Image.new('RGBA', (int(w), int(h)), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        # Gambar teks dengan stroke
        draw.multiline_text((20, 20), wrapped_text, font=font, fill=color,
                            stroke_width=stroke_width, stroke_fill=stroke_color, align="center")

        # Konversi ke MoviePy ImageClip
        img_np = np.array(img)
        return ImageClip(img_np)
    except Exception as e:
        log(f"[!] Fallback TextClip gagal: {e}")
        return None