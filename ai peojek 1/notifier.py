"""
notifier.py — NOTIFIKASI TELEGRAM
===================================
Kirim notifikasi ke Telegram saat:
- Upload selesai 100%
- Ada error permanen (login expired)
- Daemon crash
- Sesi selesai

Cara pakai:
  1. Buat bot Telegram via @BotFather, dapatkan token
  2. Kirim pesan ke bot, lalu cek https://api.telegram.org/bot<TOKEN>/getUpdates
     untuk dapat chat_id
  3. Isi di .env:
     TELEGRAM_BOT_TOKEN=your_token_here
     TELEGRAM_CHAT_ID=your_chat_id_here

  from notifier import notify
  notify("Upload selesai! 15/15 part sukses.")
"""

import os
import sys
import json
import urllib.request
import urllib.error

# Baca .env
ENV_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
_env_cache: dict[str, str] | None = None


def _load_env():
    global _env_cache
    if _env_cache is not None:
        return _env_cache
    _env_cache = {}
    if os.path.exists(ENV_FILE):
        try:
            with open(ENV_FILE, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        k, v = line.split("=", 1)
                        _env_cache[k.strip()] = v.strip()
        except Exception:
            pass
    return _env_cache


def _get_config():
    env = _load_env()
    return {
        "token": env.get("TELEGRAM_BOT_TOKEN", ""),
        "chat_id": env.get("TELEGRAM_CHAT_ID", ""),
    }


def notify(message, silent=False):
    """
    Kirim notifikasi ke Telegram.
    silent=True → tanpa suara di HP.
    """
    config = _get_config()
    if not config["token"] or not config["chat_id"]:
        return False  # Belum dikonfigurasi

    try:
        url = f"https://api.telegram.org/bot{config['token']}/sendMessage"
        data = json.dumps({
            "chat_id": config["chat_id"],
            "text": message,
            "parse_mode": "HTML",
            "disable_notification": silent,
        }).encode("utf-8")

        req = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status == 200
    except Exception:
        return False


def notify_upload_complete(total_parts, success_parts, failed_parts, duration_minutes,
                           video_id=None, video_title=None, channel_name=None, source_url=None):
    """
    Notifikasi saat upload selesai dengan info video lengkap.
    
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
            link = source_url or f"https://youtu.be/{video_id}"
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
    return notify(msg)


def notify_error(error_type, details=""):
    """Notifikasi error permanen."""
    msg = (
        f"🚨 <b>Error: {error_type}</b>\n\n"
        f"{details}" if details else f"🚨 <b>{error_type}</b>"
    )
    return notify(msg)


def notify_daemon_crash(error_msg):
    """Notifikasi saat daemon crash."""
    msg = (
        f"💥 <b>Daemon Crash!</b>\n\n"
        f"Error: {error_msg[:200]}\n"
        f"Auto-restart dalam 30 detik..."
    )
    return notify(msg)


def notify_session_start(session_id):
    """Notifikasi sesi baru dimulai."""
    msg = f"🤖 <b>Sesi #{session_id} Dimulai</b>\nUpload otomatis berjalan..."
    return notify(msg, silent=True)


def notify_render_complete(video_id, video_title, channel_name, total_parts, source_url=None):
    """Notifikasi render selesai (siap upload)."""
    link = source_url or f"https://youtu.be/{video_id}"
    msg = (
        f"🎬 <b>Render Selesai!</b>\n\n"
        f"📌 {video_title}\n"
        f"📺 Channel: {channel_name}\n"
        f"🔢 {total_parts} part siap upload\n"
        f"🔗 <a href=\"{link}\">{link}</a>\n\n"
        f"⏳ Upload otomatis akan segera dimulai..."
    )
    return notify(msg)


def is_configured():
    """Cek apakah Telegram sudah dikonfigurasi."""
    config = _get_config()
    return bool(config["token"] and config["chat_id"])


if __name__ == "__main__":
    if is_configured():
        ok = notify("🤖 <b>Test Notifikasi</b>\n\nNotifikasi Telegram berhasil dikonfigurasi!")
        print("OK" if ok else "Gagal mengirim")
    else:
        print("Telegram belum dikonfigurasi.")
        print("Isi TELEGRAM_BOT_TOKEN dan TELEGRAM_CHAT_ID di file .env")
