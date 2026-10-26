"""
telegram_bot.py — AI CLIPPER TELEGRAM NOTIFICATION BOT
======================================================
Bot ini HANYA mengirim notifikasi ke Telegram.
TIDAK ada chatbot, TIDAK ada polling untuk user messages.

Notifikasi dikirim saat:
  - Upload selesai
  - Ada error
  - Sesi baru dimulai
  - Render selesai

Setiap notifikasi menampilkan:
  - Judul video
  - Link sumber (YouTube)
  - Nama channel YouTube

Cara pakai:
  from telegram_bot import notify_upload_complete, notify_error, notify_session_start

Cara test (kirim notifikasi test):
  python telegram_bot.py --test
"""

import os
import sys
import json
import urllib.request

# Force UTF-8
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    except Exception:
        pass

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ENV_FILE = os.path.join(BASE_DIR, ".env")

# =====================================================================
# LOAD .env
# =====================================================================
def load_env():
    env = {}
    if os.path.exists(ENV_FILE):
        with open(ENV_FILE, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    env[k.strip()] = v.strip()
    return env

ENV = load_env()
BOT_TOKEN = ENV.get("TELEGRAM_BOT_TOKEN", "")
CHAT_ID = ENV.get("TELEGRAM_CHAT_ID", "")

if not BOT_TOKEN or not CHAT_ID:
    print("[ERROR] TELEGRAM_BOT_TOKEN atau TELEGRAM_CHAT_ID belum diisi di .env")


# =====================================================================
# TELEGRAM API (pure urllib — no external dependencies)
# =====================================================================
def tg_api(method, data=None):
    """Call Telegram Bot API."""
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/{method}"
    try:
        if data:
            payload = json.dumps(data).encode("utf-8")
            req = urllib.request.Request(url, data=payload,
                                         headers={"Content-Type": "application/json"},
                                         method="POST")
        else:
            req = urllib.request.Request(url)
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        print(f"[TG API ERROR] {method}: {e}")
        return None


def send_message(text, chat_id=None, parse_mode="HTML", silent=False):
    """Kirim pesan ke Telegram."""
    cid = chat_id or CHAT_ID
    data = {"chat_id": cid, "text": text, "parse_mode": parse_mode}
    if silent:
        data["disable_notification"] = True
    return tg_api("sendMessage", data)


# =====================================================================
# MONITORING FUNCTIONS — Fungsi baru untuk monitoring jarak jauh
# =====================================================================
def get_program_status():
    """Ambil status singkat program dari file status json."""
    status_path = os.path.join(BASE_DIR, "session_status.json")
    if os.path.exists(status_path):
        try:
            with open(status_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"status": "Unknown", "current_task": "None"}

def get_latest_logs(lines=10):
    """Ambil N baris terakhir dari automation_run.log."""
    log_path = os.path.join(BASE_DIR, "automation_run.log")
    if os.path.exists(log_path):
        try:
            with open(log_path, "r", encoding="utf-8") as f:
                # Baca seluruh file dan ambil tail-nya
                content = f.readlines()
                return "".join(content[-lines:]) if content else "Log kosong."
        except Exception as e:
            return f"Gagal membaca log: {e}"
    return "File log tidak ditemukan."

def notify_progress(current_part, total_parts, video_title=""):
    """Kirim update progress upload."""
    msg = (
        f"⏳ <b>Progress Upload</b>\n\n"
        f"📌 {video_title}\n"
        f"📦 Part {current_part} dari {total_parts}\n"
        f"📈 {int((current_part/total_parts)*100)}% selesai"
    )
    return send_message(msg, silent=True)
# =====================================================================
def _format_video_link(video_id):
    """Format link YouTube dari video_id."""
    return f"https://youtu.be/{video_id}"


def notify_upload_complete(total_parts, success_parts, failed_parts, duration_minutes,
                           video_id=None, video_title=None, channel_name=None, source_url=None):
    """
    Notifikasi upload selesai dengan info video lengkap.
    
    Args:
        total_parts: Total jumlah part
        success_parts: Jumlah part yang berhasil
        failed_parts: Jumlah part yang gagal
        duration_minutes: Durasi dalam menit
        video_id: ID video YouTube (opsional, untuk link)
        video_title: Judul video (opsional)
        channel_name: Nama channel YouTube (opsional)
        source_url: URL sumber (opsional, fallback jika video_id tidak ada)
    """
    # Build info video section
    video_info = ""
    if video_id or video_title:
        video_info = "\n\n📹 <b>Video:</b>\n"
        if video_title:
            video_info += f"  📌 {video_title}\n"
        if channel_name:
            video_info += f"  📺 Channel: {channel_name}\n"
        if video_id:
            link = source_url or _format_video_link(video_id)
            video_info += f"  🔗 <a href=\"{link}\">{link}</a>\n"

    if failed_parts == 0:
        msg = (
            f"✅ <b>Upload Selesai!</b>\n\n"
            f"📊 {success_parts}/{total_parts} part sukses\n"
            f"⏱️ Durasi: {duration_minutes} menit\n"
            f"🎯 Semua part berhasil di-upload!"
            f"{video_info}"
        )
    else:
        msg = (
            f"⚠️ <b>Upload Selesai (ada gagal)</b>\n\n"
            f"✅ Sukses: {success_parts}/{total_parts}\n"
            f"❌ Gagal: {failed_parts} part\n"
            f"⏱️ Durasi: {duration_minutes} menit"
            f"{video_info}"
        )
    return send_message(msg)


def notify_error(error_type, details=""):
    """Notifikasi error."""
    msg = f"🚨 <b>Error: {error_type}</b>\n\n{details}" if details else f"🚨 <b>{error_type}</b>"
    return send_message(msg)


def notify_daemon_crash(error_msg):
    """Notifikasi daemon crash."""
    msg = (
        f"💥 <b>Daemon Crash!</b>\n\n"
        f"Error: {error_msg[:200]}\n"
        f"Auto-restart dalam 30 detik..."
    )
    return send_message(msg)


def notify_session_start(session_id):
    """Notifikasi sesi baru."""
    msg = f"🤖 <b>Sesi #{session_id} Dimulai</b>\nUpload otomatis berjalan..."
    return send_message(msg, silent=True)


def notify_render_complete(video_id, video_title, channel_name, total_parts, source_url=None):
    """Notifikasi render selesai (siap upload)."""
    link = source_url or _format_video_link(video_id)
    msg = (
        f"🎬 <b>Render Selesai!</b>\n\n"
        f"📌 {video_title}\n"
        f"📺 Channel: {channel_name}\n"
        f"🔢 {total_parts} part siap upload\n"
        f"🔗 <a href=\"{link}\">{link}</a>\n\n"
        f"⏳ Upload otomatis akan segera dimulai..."
    )
    return send_message(msg)

def backup_history_to_tg():
    """Kirim file upload_history.json ke Telegram sebagai backup."""
    history_path = os.path.join(BASE_DIR, "upload_history.json")
    if os.path.exists(history_path):
        try:
            with open(history_path, "rb") as f:
                # Gunakan API sendDocument
                url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendDocument"
                # Payload untuk file upload harus Multipart, urllib.request.Request 
                # kurang cocok untuk file upload kompleks. 
                # Namun, kita bisa mengirim isinya sebagai teks jika file kecil.
                f.seek(0)
                content = f.read().decode("utf-8")
                return send_message(f"📦 <b>Backup Riwayat Upload:</b>\n\n<code>{content[:4000]}</code>")
        except Exception as e:
            print(f"Gagal backup history: {e}")
    return None



def is_configured():
    """Cek apakah Telegram sudah dikonfigurasi."""
    return bool(BOT_TOKEN and CHAT_ID)


# =====================================================================
# TEST MODE — kirim notifikasi test
# =====================================================================
if __name__ == "__main__":
    if "--test" in sys.argv:
        print("Mengirim notifikasi test ke Telegram...")
        ok = send_message(
            "🤖 <b>AI Clipper Bot — Test Notifikasi</b>\n\n"
            "Notifikasi Telegram berhasil dikonfigurasi!\n\n"
            "📌 Contoh notifikasi:\n"
            "  • Upload selesai dengan info video\n"
            "  • Error & crash alerts\n"
            "  • Status sesi\n\n"
            "🔗 <a href=\"https://youtu.be/dQw4w9WgXcQ\">Contoh Link</a>"
        )
        print("OK" if ok else "Gagal mengirim")
    else:
        print("AI Clipper Telegram Bot (Notification Only)")
        print("Gunakan --test untuk mengirim notifikasi test")
        print("Import module ini untuk notifikasi dari program lain")
