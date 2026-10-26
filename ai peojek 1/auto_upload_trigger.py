import os
import sys
import json
import asyncio
import logging
import re
import shutil
import time
import upload_tracker
from social_uploader import main_uploader_detailed
from session_checker import check_all_sessions
from session_stats import SessionStats
from smart_retry import get_smart_retry
from notifier import notify_upload_complete, notify_error, notify_daemon_crash, notify_session_start, is_configured as telegram_configured
from auto_cleanup import run_cleanup as auto_cleanup_run

# Aktifkan anti-sleep agar program tetap jalan walau laptop terkunci/ditinggal
try:
    import keep_awake
    keep_awake.enable()
except ImportError:
    pass

# Console Windows default cp1252 tidak bisa menampilkan emoji -> UnicodeEncodeError
# saat dijalankan manual dari CLI. Paksa UTF-8 agar log aman.
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    except Exception:
        pass

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
AUTOMATION_DIR = os.path.join(BASE_DIR, "automasi")
HISTORY_FILE = os.path.join(BASE_DIR, "upload_history.json")
LOG_FILE = os.path.join(BASE_DIR, "automation_run.log")

# Konfigurasi Logging (pakai path absolut agar FileHandler tidak memicu ResourceWarning)
_log_handler = logging.FileHandler(LOG_FILE, mode="a", encoding="utf-8")
_log_handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
logging.root.setLevel(logging.INFO)
logging.root.addHandler(_log_handler)
logging.root.addHandler(logging.StreamHandler(sys.stdout))
DONE_DIR = os.path.join(AUTOMATION_DIR, "done")

# =====================================================================
# KONFIGURASI TUJUAN UPLOAD OTOMATIS
# Program ini KHUSUS Facebook Reels.
# YouTube/TikTok adalah urusan program terpisah: 'ai projek 2'.
#   "facebook"  -> Facebook Reels
# =====================================================================
UPLOAD_TARGETS = ["facebook"]

# =====================================================================
# ANTI VIDEO TERLEWAT: retry otomatis per part
# =====================================================================
UPLOAD_RETRIES = 3    # jumlah percobaan upload per part dalam satu sesi
RETRY_BACKOFF_BASE = 15  # detik jeda awal (exponential backoff)

# Error permanen yang TIDAK perlu retry (login expired, dll)
PERMANENT_ERRORS = [
    "login expired",
    "session expired",
    "not logged in",
    "authentication",
    "unauthorized",
    "video too long",
    "file size exceeded",
]


def is_permanent_error(error_msg):
    """Cek apakah error bersifat permanen (tidak perlu retry)."""
    if not error_msg:
        return False
    msg_lower = str(error_msg).lower()
    return any(err in msg_lower for err in PERMANENT_ERRORS)


def get_retry_delay(attempt):
    """Hitung jeda retry dengan exponential backoff.
    Attempt 1: 15s, Attempt 2: 30s, Attempt 3: 60s"""
    return RETRY_BACKOFF_BASE * (2 ** (attempt - 1))


def log_pending(filename, pending):
    if pending:
        logging.info(f"[!] {filename} — platform tersisa: {', '.join(pending)}")
    else:
        logging.info(f"[OK] {filename} — semua platform selesai.")

def load_history():
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}

def save_to_history(video_id, part_number):
    history = load_history()
    if video_id not in history:
        history[video_id] = []
    
    if part_number not in history[video_id]:
        history[video_id].append(part_number)
        history[video_id].sort()  # simpan urut agar riwayat rapi & konsisten
        try:
            with open(HISTORY_FILE, "w", encoding="utf-8") as f:
                json.dump(history, f, indent=4)
            logging.info(f"Database Diperbarui: {video_id} Part {part_number} resmi dikunci.")
        except Exception as e:
            logging.error(f"Gagal memperbarui database riwayat: {e}")

def extract_video_info(filename):
    # Format BARU: fbupload_VIDEOID_PART.mp4 (stabil, tanpa judul)
    # Format LAMA: fbupload_VIDEOID_PART_TITLE.mp4 (kompatibilitas backward)
    # video_id YouTube biasanya 11 karakter, tapi bisa 6-12 karakter
    # (mis. short URL ID). Pola {6,12} fleksibel sehingga semua video_id
    # ter-extract tanpa salah tangkap angka di bagian lain nama file.
    match = re.search(r'fbupload_([A-Za-z0-9_-]{6,12})_(\d+)', filename)
    if match:
        return match.group(1), int(match.group(2))
    return None, None

# =================================================================
# FUNGSI BARU: AUTO-TRASH CLEANER (PENGHAPUS SAMPAH PROYEK)
# =================================================================
def clean_used_project_files(specific_video_id=None):
    """
    Memeriksa folder utama 'automasi'. Jika sudah tidak ada file 'fbupload_' untuk video_id tertentu,
    artinya seluruh part dari film tersebut sukses di-upload. 
    Lakukan pembersihan video mentah di 'downloads' dan cache di 'output_clips'.
    
    JUGA membersihkan sampah teknis:
      - File .part (download tidak lengkap) di downloads/
      - File _meta.json (metadata cache) di downloads/
      - Folder debug_meta/ (screenshot & text debug)
      - File temp fbupload_*TEMP* di root (hasil render gagal)
      - __pycache__/ folder
    """
    try:
        history = load_history()
        progress = {}
        progress_path = os.path.join(BASE_DIR, "clipper_progress.json")
        if os.path.exists(progress_path):
            with open(progress_path, "r", encoding="utf-8") as f:
                progress = json.load(f)

        # Jika specific_video_id diberikan, fokus bersihkan ID tersebut saja
        ids_to_check = [specific_video_id] if specific_video_id else list(progress.keys())

        for vid in ids_to_check:
            if not vid: continue
            
            # Cek apakah masih ada file yang harus diupload untuk ID ini di folder automasi
            remaining_for_id = [f for f in os.listdir(AUTOMATION_DIR) if f.startswith(f"fbupload_{vid}_")]
            
            if not remaining_for_id:
                # Cek apakah semua part yang tercatat di progress sudah ada di history
                total_parts_expected = progress.get(vid, {}).get("last_part", 0)
                total_parts_uploaded = len(history.get(vid, []))
                
                if total_parts_uploaded >= total_parts_expected and total_parts_expected > 0:
                    logging.info(f"[AUTO-TRASH] Proyek {vid} terdeteksi SELESAI ({total_parts_uploaded}/{total_parts_expected} part).")
                    
                    # 1. Cek ukuran file mentah di downloads (LOGIKA PROYEK RAKSASA)
                    raw_video = os.path.join(BASE_DIR, "downloads", f"{vid}.mp4")
                    
                    if os.path.exists(raw_video):
                        file_size_gb = os.path.getsize(raw_video) / (1024**3)
                        # Proteksi: Jika proyek besar, pastikan sudah cukup banyak part (misal > 10) atau memang sudah beres
                        if file_size_gb >= 1.0 and total_parts_uploaded < 10:
                            logging.info(f"[PROYEK RAKSASA] {vid}.mp4 ({file_size_gb:.2f} GB) proteksi aktif: Data disimpan.")
                        else:
                            logging.info(f"[AUTO-TRASH] Menghapus video mentah: {vid}.mp4")
                            os.remove(raw_video)
                    
                    # 2. Hapus cache potongan di output_clips
                    cache_dir = os.path.join(BASE_DIR, "output_clips", vid)
                    if os.path.exists(cache_dir):
                        logging.info(f"[AUTO-TRASH] Menghapus folder cache klip: {vid}")
                        shutil.rmtree(cache_dir)
                    
                    # 3. Hapus transkripsi di cache/transcriptions
                    trans_file = os.path.join(BASE_DIR, "cache", "transcriptions", f"transcription_{vid}.json")
                    if os.path.exists(trans_file):
                        os.remove(trans_file)

                    # 4. Hapus metadata cache video (_meta.json)
                    meta_file = os.path.join(BASE_DIR, "downloads", f"{vid}_meta.json")
                    if os.path.exists(meta_file):
                        os.remove(meta_file)

        # ================================================================
        # BERSIHKAN SAMPAH TEKNIS (berlaku untuk SEMUA proyek)
        # ================================================================
        downloads_dir = os.path.join(BASE_DIR, "downloads")
        if os.path.isdir(downloads_dir):
            for fname in os.listdir(downloads_dir):
                # 5. Hapus file .part (download tidak lengkap)
                if fname.endswith(".part"):
                    try:
                        fpath = os.path.join(downloads_dir, fname)
                        fsize = os.path.getsize(fpath) / (1024 * 1024)
                        os.remove(fpath)
                        logging.info(f"[CLEAN] Hapus .part: {fname} ({fsize:.1f} MB)")
                    except Exception:
                        pass
                # 6. Hapus file _meta.json (metadata cache)
                elif fname.endswith("_meta.json"):
                    try:
                        os.remove(os.path.join(downloads_dir, fname))
                        logging.info(f"[CLEAN] Hapus meta cache: {fname}")
                    except Exception:
                        pass

        # 7. Hapus folder debug_meta/ (screenshot & text debug)
        debug_dir = os.path.join(BASE_DIR, "debug_meta")
        if os.path.isdir(debug_dir):
            debug_files = os.listdir(debug_dir)
            if debug_files:
                for fname in debug_files:
                    try:
                        os.remove(os.path.join(debug_dir, fname))
                    except Exception:
                        pass
                logging.info(f"[CLEAN] Hapus {len(debug_files)} file debug_meta")

        # 8. Hapus file temp fbupload_*TEMP* di root (hasil render gagal)
        for fname in os.listdir(BASE_DIR):
            if fname.startswith("fbupload_") and "TEMP" in fname and fname.endswith(".mp4"):
                try:
                    fpath = os.path.join(BASE_DIR, fname)
                    fsize = os.path.getsize(fpath) / (1024 * 1024)
                    os.remove(fpath)
                    logging.info(f"[CLEAN] Hapus file temp: {fname} ({fsize:.1f} MB)")
                except Exception:
                    pass

        # 9. Bersihkan __pycache__
        pycache_dir = os.path.join(BASE_DIR, "__pycache__")
        if os.path.isdir(pycache_dir):
            shutil.rmtree(pycache_dir, ignore_errors=True)
            logging.info("[CLEAN] Hapus __pycache__")

        # Terakhir, bersihkan folder DONE jika benar-benar kosong
        remaining_all = [f for f in os.listdir(AUTOMATION_DIR) if f.startswith("fbupload_") and f.endswith(".mp4")]
        if not remaining_all and os.path.exists(DONE_DIR):
            logging.info(f"[AUTO-TRASH] Membersihkan folder arsip '{DONE_DIR}'...")
            shutil.rmtree(DONE_DIR)
            os.makedirs(DONE_DIR)
            logging.info("[SUKSES BERSIH] Seluruh sampah telah dibersihkan!")

    except Exception as e:
        logging.error(f"Gagal menjalankan pembersihan otomatis: {e}")

def kill_browser_processes():
    """
    Membunuh proses browser yang mungkin mengunci profil automasi (Penting untuk Windows).
    AMAN: Hanya membunuh Chrome yang memakai folder browser_profiles milik program ini,
    TIDAK menyentuh Chrome pribadi pengguna yang sedang dipakai browsing.
    """
    try:
        import subprocess

        # PowerShell: cari chrome.exe yang command line-nya memuat 'browser_profiles' (milik program ini),
        # lalu matikan. Pola substring sederhana agar aman dari masalah escaping backslash di -like.
        ps_script = (
            "Get-CimInstance Win32_Process -Filter \"Name='chrome.exe'\" | "
            "Where-Object { $_.CommandLine -like '*browser_profiles*' } | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
        )
        subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_script],
                       capture_output=True, timeout=30)

        # Driver lama (jika ada) — ini hanya chromedriver, tidak menyentuh Chrome pribadi
        subprocess.run(["taskkill", "/F", "/IM", "chromedriver.exe", "/T"], capture_output=True)
        logging.info("🧹 [CLEANUP] Proses browser lama (profil automasi saja) telah dibersihkan. Chrome pribadi tetap aman.")
    except Exception:
        pass

async def main():
    # Pembersihan awal sebelum mulai
    kill_browser_processes()

    # === SESSION HEALTH CHECK ===
    logging.info("[SESSION] Mengecek kesehatan sesi login...")
    session_results = await check_all_sessions()
    any_expired = any(not r.get("ok", False) for r in session_results.values())
    if any_expired:
        logging.error("[SESSION] ⚠️ Ada sesi yang EXPIRED!")
        for name, result in session_results.items():
            if not result.get("ok", False):
                logging.error(f"  ❌ {name.upper()}: {result.get('reason', 'Unknown')}")
        logging.error("[SESSION] Jalankan BUKA_LOGIN_SOSMED.bat untuk login ulang.")
        logging.error("[SESSION] Upload tetap dijalankan (mungkin ada yang berhasil).")
        if telegram_configured():
            notify_error("Sesi Login Expired", ", ".join(
                f"{n}: {r.get('reason', '?')}" for n, r in session_results.items() if not r.get("ok")
            ))
    else:
        logging.info("[SESSION] ✅ Semua sesi AKTIF — siap upload!")

    # === INISIALISASI STATISTIK ===
    stats = SessionStats()
    stats.start_session()
    smart_retry = get_smart_retry()
    session_start_time = time.time()

    if not os.path.exists(AUTOMATION_DIR):
        logging.error(f"Folder automasi tidak ditemukan: {AUTOMATION_DIR}")
        return

    if not os.path.exists(DONE_DIR):
        os.makedirs(DONE_DIR)

    all_files = [f for f in os.listdir(AUTOMATION_DIR) if f.startswith("fbupload_") and f.endswith(".mp4")]
    
    if not all_files:
        logging.info("==================================================================")
        logging.info("[SYSTEM STOP] Folder automasi KOSONG.")
        logging.info("==================================================================")
        return

    history = load_history()
    files_to_upload = []
    seen_parts_this_run = set()

    for filename in all_files:
        video_path = os.path.join(AUTOMATION_DIR, filename)
        if not os.path.exists(video_path):
            continue
            
        file_size = os.path.getsize(video_path)
        if file_size == 0:
            continue

        video_id, part_num = extract_video_info(filename)
        
        if part_num is None or video_id is None:
            logging.warning(f"File diabaikan: {filename} tidak memiliki format penamaan yang benar (fbupload_ID_PART_...).")
            continue

        video_history = history.get(video_id, [])
        if part_num in video_history:
            logging.info(f"🛡️ [BLOKIR MUTLAK] File {filename} ditolak! Karena {video_id} Part {part_num} SUDAH PERNAH DI-UPLOAD.")
            try:
                os.rename(video_path, os.path.join(DONE_DIR, filename))
            except Exception:
                pass
            continue
            
        session_key = f"{video_id}_{part_num}"
        if session_key in seen_parts_this_run:
            logging.info(f"🛡️ [BLOKIR SESI] File {filename} ditolak! Part {part_num} duplikat dalam sesi ini.")
            try:
                os.rename(video_path, os.path.join(DONE_DIR, filename))
            except Exception:
                pass
            continue
            
        seen_parts_this_run.add(session_key)
        files_to_upload.append((video_id, part_num, filename, video_path))

    if not files_to_upload:
        logging.info("==================================================================")
        logging.info("[SYSTEM STOP] Tidak ada Part baru untuk di-upload.")
        logging.info("==================================================================")
        return

    # Urutkan per VIDEO lalu per PART agar part dari satu video tidak
    # tercampur dengan video lain (sebelumnya hanya urut per part, sehingga
    # video A part 1, video B part 1, video A part 2, ... — tidak berurutan).
    files_to_upload.sort(key=lambda x: (x[0], x[1]))

    logging.info(f"Berhasil menyusun {len(files_to_upload)} video untuk di-upload.")
    for idx, (v_id, p_num, fname, _) in enumerate(files_to_upload, 1):
        logging.info(f"  [{idx}] -> {fname} (Video: {v_id}, Part: {p_num})")

    for vid, part_num, filename, video_path in files_to_upload:
        clean_name = filename.replace(".mp4", "")
        parts = clean_name.split("_")
        
        if len(parts) >= 4:
            ai_title_extracted = " ".join(parts[3:]).replace("_", " ")
        else:
            ai_title_extracted = clean_name.replace("_", " ")

        title = f"{ai_title_extracted.title()} #shorts #podcast"[:95]
        description = (
            f"Tonton sampai habis ya! Jangan lupa buat like, komen, dan subscribe channel ini.\n\n"
            f"#shorts #podcast #viral #fyp #trending #indonesia"
        )

        logging.info(f"Menjalankan otomatisasi upload untuk: {filename}")

        # ANTI VIDEO TERLEWAT: hanya platform yang BELUM berhasil yang dikerjakan.
        # Jika part sudah tercatat sukses di semua platform -> pindahkan langsung.
        pending = upload_tracker.get_pending_targets(vid, part_num, UPLOAD_TARGETS)
        if not pending:
            logging.info(f"🛡️ [SELESAI PENUH] {filename} sudah tercatat sukses di semua platform. Diamankan ke 'done'.")
            save_to_history(vid, part_num)
            try:
                os.rename(video_path, os.path.join(DONE_DIR, filename))
            except Exception:
                pass
            continue

        success_all = False
        permanent_fail = False
        last_error = None
        for attempt in range(1, UPLOAD_RETRIES + 1):
            if attempt > 1:
                # SMART RETRY: jeda cerdas berdasarkan error & waktu
                retry_delay = smart_retry.get_delay(attempt - 1, last_error, pending[0] if pending else "facebook")
                delay_text = smart_retry.get_delay_text(retry_delay)
                recommendation = smart_retry.get_recommendation(last_error, pending[0] if pending else "facebook", attempt - 1)
                logging.info(f"🔄 [RETRY {attempt - 1}/{UPLOAD_RETRIES - 1}] {filename} — "
                             f"platform tersisa: {', '.join(pending)} (jeda {delay_text})")
                if recommendation:
                    logging.warning(f"  {recommendation}")
                await asyncio.sleep(retry_delay)

            try:
                results = await main_uploader_detailed(video_path, title, description,
                                                       targets=pending)
            except Exception as e:
                error_msg = str(e)
                last_error = error_msg
                if is_permanent_error(error_msg):
                    logging.error(f"  [X] Error PERMANEN (tidak retry): {e}")
                    permanent_fail = True
                    stats.record_attempt(filename, "all", False, error_msg)
                    if telegram_configured():
                        notify_error("Upload Gagal Permanent", f"{filename}: {error_msg}")
                    break
                logging.error(f"  [!] Error teknis saat upload {filename}: {e} "
                              f"— dianggap gagal untuk percobaan ini.")
                results = {}

            # Catat hasil per platform
            for platform, ok in results.items():
                if ok:
                    logging.info(f"  [+] {platform.upper()}: BERHASIL")
                    upload_tracker.mark_platform_done(vid, part_num, platform)
                    stats.record_attempt(filename, platform, True)
                else:
                    logging.error(f"  [X] {platform.upper()}: GAGAL")
                    stats.record_attempt(filename, platform, False, last_error)

            pending = upload_tracker.get_pending_targets(vid, part_num, UPLOAD_TARGETS)
            if not pending:
                success_all = True
                stats.record_part_done(filename, True)
                break

        # Jika error permanen, tandai semua platform gagal agar tidak retry lagi
        if permanent_fail:
            for platform in pending:
                logging.warning(f"  [!] {platform.upper()}: dilewati (error permanen)")

        try:
            if success_all:
                logging.info(f"Siklus upload sukses untuk: {filename}")
                save_to_history(vid, part_num)
                
                dest_path = os.path.join(DONE_DIR, filename)
                if os.path.exists(dest_path):
                    os.remove(dest_path)
                
                os.rename(video_path, dest_path)
                logging.info(f"File {filename} sukses diamankan ke folder 'done'.")
                
                clean_used_project_files(vid)

                logging.info("Sistem beristirahat pelan selama 45 detik...")
                await asyncio.sleep(45)
            else:
                logging.error(f"⚠️ [GAGAL] Upload {filename} belum tuntas — platform tersisa: "
                              f"{', '.join(pending)}. File TETAP di folder automasi dan akan "
                              f"dicoba ulang otomatis pada sesi berikutnya (tidak ada video yang terlewat).")
                await asyncio.sleep(10)
                
        except Exception as e:
            logging.critical(f"Terjadi masalah fatal saat memproses file {filename}: {str(e)}")
            await asyncio.sleep(10)
            continue

    # === SELESAI — SIMPAN STATISTIK ===
    session_info = stats.end_session()
    duration_min = round((time.time() - session_start_time) / 60, 1) if session_start_time else 0

    logging.info("==================================================================")
    logging.info("[FINISH] Sesi upload siklus ini selesai.")
    if session_info:
        logging.info(f"  Durasi: {duration_min} menit")
        logging.info(f"  Total part: {session_info['total_parts']}")
        logging.info(f"  Sukses: {session_info['success_parts']}")
        logging.info(f"  Gagal: {session_info['failed_parts']}")
    clean_used_project_files()

    # === NOTIFIKASI TELEGRAM ===
    if telegram_configured() and session_info:
        # Ambil metadata video pertama yang diproses untuk notifikasi
        video_meta = {}
        if files_to_upload:
            first_vid = files_to_upload[0][0]  # video_id dari file pertama
            meta_path = os.path.join(BASE_DIR, "downloads", f"{first_vid}_meta.json")
            if os.path.exists(meta_path):
                try:
                    with open(meta_path, "r", encoding="utf-8") as f:
                        video_meta = json.load(f)
                except Exception:
                    pass

        notify_upload_complete(
            session_info['total_parts'],
            session_info['success_parts'],
            session_info['failed_parts'],
            duration_min,
            video_id=video_meta.get('video_id'),
            video_title=video_meta.get('title'),
            channel_name=None,  # channel_name tidak ada di meta cache
            source_url=None
        )

    logging.info("==================================================================")

async def daemon_loop(daemon_interval=60):
    """
    MODE DAEMON: loop tanpa henti.
    - Jalankan sesi upload (main())
    - Jika ada file tersisa / error, tunggu lalu coba lagi
    - Jika folder kosong, tunggu sampai ada file baru
    - Jika crash/exception, log error lalu restart otomatis
    """
    logging.info("=" * 60)
    logging.info("  DAEMON MODE — Auto-resume aktif")
    logging.info(f"  Interval pengecekan: {daemon_interval} detik")
    logging.info("  Tekan Ctrl+C untuk berhenti")
    logging.info("=" * 60)

    # Tulis status daemon ke file agar Web UI bisa cek
    status_file = os.path.join(BASE_DIR, "daemon_status.json")
    def write_daemon_status(state, extra=None):
        info = {"state": state, "timestamp": time.time()}
        if extra:
            info.update(extra)
        try:
            with open(status_file, "w", encoding="utf-8") as f:
                json.dump(info, f, indent=2)
        except Exception:
            pass

    session_count = 0
    cleanup_counter = 0
    while True:
        session_count += 1
        write_daemon_status("running", {"session": session_count})
        logging.info(f"[DAEMON] ===== Sesi #{session_count} dimulai =====")
        if telegram_configured():
            notify_session_start(session_count)

        try:
            await main()
        except KeyboardInterrupt:
            logging.info("[DAEMON] Dihentikan oleh user (Ctrl+C).")
            write_daemon_status("stopped")
            break
        except Exception as e:
            logging.error(f"[DAEMON] Sesi #{session_count} CRASH: {e}")
            logging.info("[DAEMON] Auto-restart dalam 30 detik...")
            write_daemon_status("restarting", {"last_error": str(e), "session": session_count})
            if telegram_configured():
                notify_daemon_crash(str(e))
            await asyncio.sleep(30)
            continue

        # AUTO-CLEANUP: jalankan setiap 6 sesi
        cleanup_counter += 1
        if cleanup_counter >= 6:
            cleanup_counter = 0
            try:
                auto_cleanup_run()
            except Exception:
                pass

        # Cek apakah masih ada file yang perlu diupload
        remaining = []
        if os.path.isdir(AUTOMATION_DIR):
            remaining = [f for f in os.listdir(AUTOMATION_DIR)
                        if f.startswith("fbupload_") and f.endswith(".mp4")]

        if remaining:
            logging.info(f"[DAEMON] Masih {len(remaining)} file tersisa — retry dalam {daemon_interval}s...")
            write_daemon_status("retrying", {"remaining": len(remaining), "session": session_count})
            await asyncio.sleep(daemon_interval)
        else:
            logging.info(f"[DAEMON] Folder automasi kosong — menunggu file baru ({daemon_interval}s)...")
            write_daemon_status("idle", {"remaining": 0, "session": session_count})
            # Cek setiap 10 detik apakah ada file baru
            for i in range(daemon_interval // 10):
                await asyncio.sleep(10)
                if os.path.isdir(AUTOMATION_DIR):
                    new_files = [f for f in os.listdir(AUTOMATION_DIR)
                                if f.startswith("fbupload_") and f.endswith(".mp4")]
                    if new_files:
                        logging.info(f"[DAEMON] File baru terdeteksi: {len(new_files)} file. Mulai upload!")
                        break


if __name__ == "__main__":
    import sys as _sys
    if "--daemon" in _sys.argv:
        # Hitung interval dari argumen --interval=N (default 60)
        _interval = 60
        for arg in _sys.argv[1:]:
            if arg.startswith("--interval="):
                try:
                    _interval = int(arg.split("=")[1])
                except Exception:
                    pass
        asyncio.run(daemon_loop(_interval))
    else:
        asyncio.run(main())
