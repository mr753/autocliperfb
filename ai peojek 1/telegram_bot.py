"""
telegram_bot.py — AI CLIPPER TELEGRAM BOT (Notification + AI Chatbot)
======================================================================
Bot ini berfungsi sebagai:
  1. Notifikasi otomatis — menerima notifikasi dari program (upload, error, dll)
  2. AI Chatbot Admin — menjawab pertanyaan tentang program ini

Semua fungsi utama (upload, klip, cleanup, dll) hanya bisa diakses
via Web UI dan CMD. Bot Telegram TIDAK punya tombol remote control.

Cara pakai:
  python telegram_bot.py              # Jalankan bot (oneshot mode)
  python telegram_bot.py --daemon     # Jalankan bot + upload daemon

Bot akan otomatis aktif saat AI Clipper dijalankan (via Aiclipper.bat).
"""

import os
import sys
import json
import time
import asyncio
import logging
import subprocess
import threading
import urllib.request
import urllib.error
from datetime import datetime

# Force UTF-8
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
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
    sys.exit(1)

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


def send_message(text, chat_id=None, parse_mode="HTML"):
    """Kirim pesan ke Telegram."""
    cid = chat_id or CHAT_ID
    data = {"chat_id": cid, "text": text, "parse_mode": parse_mode}
    return tg_api("sendMessage", data)


# =====================================================================
# PROJECT KNOWLEDGE BASE — untuk AI Chatbot
# =====================================================================
def load_project_knowledge():
    """Muat pengetahuan proyek dari file-file dokumentasi."""
    knowledge_files = [
        "README.md",
        "MEMORY.md",
        "SKILL.md",
        "GEMINI.md",
    ]
    knowledge = ""
    for fname in knowledge_files:
        fpath = os.path.join(BASE_DIR, fname)
        if os.path.exists(fpath):
            try:
                with open(fpath, "r", encoding="utf-8", errors="replace") as f:
                    content = f.read()
                    knowledge += f"\n\n=== {fname} ===\n{content}"
            except Exception:
                pass
    return knowledge.strip()


# Muat knowledge saat bot start
PROJECT_KNOWLEDGE = load_project_knowledge()


# =====================================================================
# AI CHATBOT — jawab pertanyaan tentang program
# =====================================================================
def chat_with_ai(user_message):
    """
    Kirim pertanyaan ke AI dan kembalikan jawaban.
    Menggunakan resilient_ai.py (Groq/OpenAI/OpenRouter fallback).
    """
    system_prompt = (
        "Kamu adalah asisten admin untuk program AI Clipper. "
        "Program ini adalah tools untuk memotong video YouTube secara otomatis "
        "menggunakan AI dan mengunggahnya ke Facebook Reels & Instagram Reels.\n\n"
        "Tugas kamu:\n"
        "- Menjawab pertanyaan pengguna tentang program ini\n"
        "- Membantu troubleshooting masalah\n"
        "- Menjelaskan cara pakai fitur-fitur program\n"
        "- Memberikan tips dan saran\n\n"
        "Aturan:\n"
        "- Jawab dalam Bahasa Indonesia yang ramah dan jelas\n"
        "- Jika tidak tahu jawabannya, bilang saja\n"
        "- Jangan mengarang informasi\n"
        "- Fokus pada program AI Clipper ini saja\n"
        "- Jika ditanya tentang upload/klip/cleanup, arahkan ke Web UI atau CMD\n"
    )

    full_prompt = f"{system_prompt}\n\n=== PENGETAHUAN PROGRAM ===\n{PROJECT_KNOWLEDGE}\n\n=== PERTANYAAN PENGGUNA ===\n{user_message}"

    try:
        # Import resilient_ai
        sys.path.insert(0, BASE_DIR)
        from resilient_ai import chat_with_fallback
        response = chat_with_fallback(full_prompt, max_tokens=1024)
        return response
    except Exception as e:
        return f"⚠️ Maaf, AI sedang tidak tersedia. Error: {str(e)[:100]}"


# =====================================================================
# BOT POLLING (long-polling)
# =====================================================================
def get_updates(offset=None):
    """Get updates from Telegram."""
    params = {"offset": offset, "timeout": 30, "allowed_updates": json.dumps(["message"])}
    query = "&".join(f"{k}={v}" for k, v in params.items() if v is not None)
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/getUpdates?{query}"
    try:
        req = urllib.request.Request(url)
        with urllib.request.urlopen(req, timeout=35) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        print(f"[POLL ERROR] {e}")
        return None


def process_update(update):
    """Process a single update — hanya handle text messages sebagai chatbot."""
    if "message" not in update:
        return

    msg = update["message"]
    text = msg.get("text", "").strip()
    chat_id = str(msg.get("chat", {}).get("id", ""))
    user_name = msg.get("from", {}).get("first_name", "User")

    if not text:
        return

    # Handle /start — sambutan
    if text == "/start":
        send_message(
            f"🤖 <b>AI Clipper Bot</b>\n\n"
            f"Halo {user_name}! 👋\n\n"
            f"Aku adalah asisten AI untuk program AI Clipper.\n"
            f"Kamu bisa bertanya apapun tentang program ini:\n\n"
            f"💡 <b>Contoh pertanyaan:</b>\n"
            f"• \"Bagaimana cara upload video?\"\n"
            f"• \"Kenapa upload gagal?\"\n"
            f"• \"Apa itu automasi folder?\"\n"
            f"• \"Bagaimana cara login sosmed?\"\n"
            f"• \"Jelaskan fitur program ini\"\n\n"
            f"📱 <b>Notifikasi</b> akan masuk otomatis saat:\n"
            f"• Upload selesai\n"
            f"• Ada error\n"
            f"• Sesi baru dimulai\n\n"
            f"⚡ Untuk menjalankan fungsi utama, gunakan <b>Web UI</b> atau <b>CMD</b>."
        )
        return

    # Handle /help
    if text == "/help":
        send_message(
            f"❓ <b>Bantuan — AI Clipper Bot</b>\n\n"
            f"Bot ini punya 2 fungsi:\n\n"
            f"1️⃣ <b>AI Chatbot</b> — Tanya apa saja tentang program\n"
            f"   Cukup kirim pesan biasa, AI akan menjawab.\n\n"
            f"2️⃣ <b>Notifikasi</b> — Notifikasi otomatis dari program\n"
            f"   Upload selesai, error, sesi baru, dll.\n\n"
            f"<b>Commands:</b>\n"
            f"/start — Sambutan & menu\n"
            f"/status — Status program singkat\n"
            f"/help — Bantuan ini\n\n"
            f"💡 <b>Tips:</b> Kirim pertanyaan apa saja tentang program!"
        )
        return

    # Handle /status — info singkat
    if text == "/status":
        # Baca status dari file
        status_file = os.path.join(BASE_DIR, "daemon_status.json")
        daemon_state = "tidak diketahui"
        if os.path.exists(status_file):
            try:
                with open(status_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                daemon_state = data.get("state", "tidak diketahui")
            except Exception:
                pass

        # Hitung file
        auto_dir = os.path.join(BASE_DIR, "automasi")
        pending = 0
        if os.path.isdir(auto_dir):
            pending = len([f for f in os.listdir(auto_dir)
                          if f.startswith("fbupload_") and f.endswith(".mp4")])

        done_dir = os.path.join(BASE_DIR, "automasi", "done")
        done = 0
        if os.path.isdir(done_dir):
            done = len([f for f in os.listdir(done_dir) if f.endswith(".mp4")])

        state_emoji = {
            "running": "🟢", "idle": "🟡", "retrying": "🟠",
            "restarting": "🔴", "stopped": "⚫", "tidak diketahui": "❓"
        }
        emoji = state_emoji.get(daemon_state, "❓")

        send_message(
            f"📊 <b>Status Program</b>\n\n"
            f"📁 <b>Siap Upload:</b> {pending} file\n"
            f"✅ <b>Sudah Upload:</b> {done} file\n"
            f"{emoji} <b>Daemon:</b> {daemon_state.upper()}\n\n"
            f"💡 Gunakan Web UI untuk detail lengkap."
        )
        return

    # Handle semua pesan lainnya — AI Chatbot
    # Kirim "typing" indicator
    tg_api("sendChatAction", {"chat_id": chat_id or CHAT_ID, "action": "typing"})

    # Dapatkan jawaban AI
    answer = chat_with_ai(text)

    # Batasi panjang jawaban (Telegram max 4096 chars)
    if len(answer) > 4000:
        answer = answer[:4000] + "\n\n... (dipotong)"

    send_message(answer)


# =====================================================================
# BOT POLLING LOOP
# =====================================================================
def main():
    """Main bot loop."""
    print("=" * 60)
    print("  AI CLIPPER — TELEGRAM BOT")
    print("  Notifikasi + AI Chatbot")
    print("=" * 60)
    print(f"  Bot: @AlexclipperBot")
    print(f"  Chat ID: {CHAT_ID}")
    print(f"  Mode: Notification + AI Chatbot")
    print(f"  Tekan Ctrl+C untuk berhenti")
    print("=" * 60)

    # Kirim pesan startup
    send_message(
        "🤖 <b>AI Clipper Bot Aktif!</b>\n\n"
        "Ketik /start untuk sambutan.\n"
        "Kirim pesan apa saja untuk bertanya tentang program!"
    )

    offset = None
    conflict_count = 0
    while True:
        try:
            resp = get_updates(offset)
            if resp and resp.get("ok"):
                conflict_count = 0  # Reset jika polling berhasil
                for update in resp.get("result", []):
                    offset = update["update_id"] + 1
                    process_update(update)
        except KeyboardInterrupt:
            print("\n[DONE] Bot dihentikan.")
            send_message("🔴 <b>AI Clipper Bot Offline</b>")
            break
        except Exception as e:
            error_str = str(e)
            # 409 Conflict = ada instance bot lain yang sudah polling token yang sama
            if "409" in error_str or "Conflict" in error_str:
                conflict_count += 1
                if conflict_count >= 3:
                    print(f"[STOP] Telegram 409 Conflict terlalu banyak ({conflict_count}x).")
                    print("       Kemungkinan ada instance bot lain yang sedang berjalan.")
                    print("       Tutup bot lain dulu, lalu jalankan ulang program ini.")
                    break
                print(f"[WARN] Telegram 409 Conflict (percobaan {conflict_count}/3) — menunggu 10 dtk...")
                time.sleep(10)
            else:
                print(f"[ERROR] {e}")
                conflict_count = 0
                time.sleep(5)


# =====================================================================
# NOTIFICATION FUNCTIONS — dipanggil oleh notifier.py atau program lain
# =====================================================================
def notify_upload_complete(total_parts, success_parts, failed_parts, duration_minutes):
    """Notifikasi upload selesai (untuk dipanggil dari luar)."""
    if failed_parts == 0:
        msg = (
            f"✅ <b>Upload Selesai!</b>\n\n"
            f"📊 {success_parts}/{total_parts} part sukses\n"
            f"⏱️ Durasi: {duration_minutes} menit\n"
            f"🎯 Semua part berhasil di-upload!"
        )
    else:
        msg = (
            f"⚠️ <b>Upload Selesai (ada gagal)</b>\n\n"
            f"✅ Sukses: {success_parts}/{total_parts}\n"
            f"❌ Gagal: {failed_parts} part\n"
            f"⏱️ Durasi: {duration_minutes} menit"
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
    return send_message(msg)


def is_configured():
    """Cek apakah Telegram sudah dikonfigurasi."""
    return bool(BOT_TOKEN and CHAT_ID)


if __name__ == "__main__":
    if "--daemon" in sys.argv:
        # Mode: jalankan bot + upload daemon bersamaan
        print("[INFO] Mode: Bot + Daemon")

        def run_daemon():
            from auto_upload_trigger import daemon_loop
            asyncio.run(daemon_loop(60))

        daemon_thread = threading.Thread(target=run_daemon, daemon=True)
        daemon_thread.start()

    main()
