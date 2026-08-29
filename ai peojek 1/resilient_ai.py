"""
resilient_ai.py - AI FALLBACK (GRATIS + BERBAYAR)
=================================================
Cocokkan pertanyaan user ke AI terbaik yang tersedia:

  1. Hugging Face Inference API (GRATIS, tanpa API key, model Qwen/Llama)
  2. Groq (GRATIS - daftar 30 dtk di https://console.groq.com/keys)
  3. OpenAI / OpenRouter (berbayar)

Jika TIDAK ADA API key sama sekali -> fallback ke knowledge base lokal
(jawaban otomatis tentang program ini berdasarkan README & dokumentasi).
"""

import os
import sys
import json
import urllib.request
import urllib.error
from dotenv import load_dotenv

# Load API keys
_PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(_PROJECT_DIR, ".env"), override=False)
load_dotenv(os.path.expanduser("~/.env"), override=False)

_groq_key = os.getenv("GROQ_API_KEY", "")
_openai_key = os.getenv("OPENAI_API_KEY", "")
_openrouter_key = os.getenv("OPENROUTER_API_KEY", "")
_hf_key = os.getenv("HUGGINGFACE_API_KEY", "")


# =========================================================================
# 1. HUGGING FACE INFERENCE API (GRATIS - tidak perlu API key)
# =========================================================================
_HF_MODELS = [
    "Qwen/Qwen2.5-3B-Instruct",
    "microsoft/Phi-3-mini-4k-instruct",
    "meta-llama/Llama-3.2-3B-Instruct",
]


def _call_hf_inference(prompt, max_tokens=1024):
    """Panggil Hugging Face Inference API (gratis)."""
    headers = {"Content-Type": "application/json"}
    if _hf_key:
        headers["Authorization"] = f"Bearer {_hf_key}"

    for model in _HF_MODELS:
        url = f"https://api-inference.huggingface.co/models/{model}"
        payload = json.dumps({
            "inputs": prompt,
            "parameters": {
                "max_new_tokens": max_tokens,
                "temperature": 0.7,
                "return_full_text": False,
            }
        }).encode("utf-8")

        try:
            req = urllib.request.Request(url, data=payload, headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=60) as resp:
                result = json.loads(resp.read().decode("utf-8"))
                if isinstance(result, list) and len(result) > 0:
                    text = result[0].get("generated_text", "").strip()
                    if text:
                        print(f"[AI] Dijawab oleh HuggingFace ({model})", file=sys.stderr)
                        return text
        except urllib.error.HTTPError as e:
            if e.code in (503, 429):
                continue
            print(f"[AI] HF error {e.code}", file=sys.stderr)
            continue
        except Exception as e:
            print(f"[AI] HF gagal: {e}", file=sys.stderr)
            continue

    return None


# =========================================================================
# 2. LITELLM PROVIDERS (GROQ / OPENAI / OPENROUTER)
# =========================================================================
def _call_litellm(prompt, max_tokens=2048):
    """Coba Groq -> OpenAI -> OpenRouter via litellm."""
    try:
        from litellm import completion
    except ImportError:
        return None

    candidates = [
        ("groq/llama-3.3-70b-versatile", _groq_key),
        ("groq/llama-4-scout-17b-16e-instruct", _groq_key),
        ("openai/gpt-4o-mini", _openai_key),
        ("openrouter/google/gemini-2.5-flash", _openrouter_key),
        ("openrouter/openrouter/auto", _openrouter_key),
    ]

    for model_name, key in candidates:
        if not key:
            continue
        try:
            response = completion(
                model=model_name,
                messages=[{"role": "user", "content": prompt}],
                api_key=key,
                max_tokens=max_tokens,
                timeout=35
            )
            used_model = response.get('model', model_name)
            print(f"[AI] Dijawab oleh {used_model}", file=sys.stderr)
            return response.choices[0].message.content
        except Exception as e:
            print(f"[AI] {model_name} gagal: {e}", file=sys.stderr)
            continue

    return None


# =========================================================================
# 3. KNOWLEDGE BASE LOKAL (TANPA API - selalu tersedia)
# =========================================================================
def _local_knowledge_reply(prompt):
    """
    Jawaban lokal tanpa AI - smart pattern matching berdasarkan pertanyaan user.
    Aman di Windows cp1252 (tidak pakai karakter unicode khusus).
    """
    q = prompt.lower()

    # --- Jawaban khusus per topik ---
    if any(w in q for w in ("cara pakai", "how to use", "gimana pakai", "mulai", "start")):
        return (
            "Cara pakai AI Clipper:\n\n"
            "1. Buka Aiclipper.bat\n"
            "2. Masukkan link YouTube\n"
            "3. Tunggu proses klip selesai\n"
            "4. Jawab y untuk upload otomatis ke Facebook\n\n"
            "File lain yang berguna:\n"
            "- KLIP_UPLOAD_FB.bat : Klip tanpa upload\n"
            "- UPLOAD_PILIH_TUJUAN.bat : Upload manual pilih tujuan\n"
            "- BUKA_LOGIN_SOSMED.bat : Login/refresh sesi sosmed\n"
            "- TELEGRAM_BOT.bat : Bot notifikasi + AI chatbot"
        )

    if any(w in q for w in ("upload gagal", "upload failed", "error upload", "gagal")):
        return (
            "Upload gagal? Ini solusinya:\n\n"
            "1. Login ulang via BUKA_LOGIN_SOSMED.bat\n"
            "2. Pastikan sesi Facebook masih aktif\n"
            "3. Jalankan ulang program\n\n"
            "File yang sudah gagal TIDAK hilang - tetap di folder automasi/\n"
            "dan akan dicoba ulang otomatis pada sesi berikutnya."
        )

    if any(w in q for w in ("install", "instalasi", "pasang", "setup")):
        return (
            "Instalasi AI Clipper:\n\n"
            "1. Pastikan Python 3.11/3.12 terpasang\n"
            "2. Klik INSTALL.bat (sekali saja, 5-15 menit)\n"
            "3. Isi API key di file .env (GROQ gratis)\n"
            "4. Login sosmed via BUKA_LOGIN_SOSMED.bat\n"
            "5. Jalankan Aiclipper.bat"
        )

    if any(w in q for w in ("telegram", "bot", "notif")):
        return (
            "Telegram Bot AI Clipper:\n\n"
            "Fungsi:\n"
            "- Notifikasi otomatis (upload selesai, error, sesi baru)\n"
            "- AI Chatbot (tanya tentang program)\n\n"
            "Setup:\n"
            "1. Buat bot via @BotFather di Telegram\n"
            "2. Isi TELEGRAM_BOT_TOKEN dan TELEGRAM_CHAT_ID di .env\n"
            "3. Bot otomatis aktif saat Aiclipper.bat dijalankan\n\n"
            "Commands: /start, /help, /status"
        )

    if any(w in q for w in ("login", "sesi", "session", "cookies")):
        return (
            "Login Sosial Media:\n\n"
            "1. Buka BUKA_LOGIN_SOSMED.bat\n"
            "2. Pilih 1 (Facebook Business Suite)\n"
            "3. Login di browser yang muncul\n"
            "4. Setelah masuk dashboard, tekan ENTER di terminal\n\n"
            "Jika upload gagal karena sesi expired, jalankan ulang\n"
            "BUKA_LOGIN_SOSMED.bat untuk login lagi."
        )

    if any(w in q for w in ("fitur", "feature", "apa bisa", "what can")):
        return (
            "Fitur AI Clipper:\n\n"
            "- Auto-Split: Video YouTube dipotong jadi part berurutan\n"
            "- Upload Otomatis: Part diterbitkan 1 per 1 ke Facebook Reels\n"
            "- Anti Video Terlewat: File gagal tetap di automasi/ & retry\n"
            "- Anti Double-Post: Tidak pernah upload ulang yang sudah sukses\n"
            "- Pembersihan Otomatis: File yang 100% ter-upload dihapus\n"
            "- Upload Manual: Pilih video & tujuan upload\n"
            "- Telegram Bot: Notifikasi + AI Chatbot"
        )

    if any(w in q for w in ("folder", "automasi", "downloads", "done")):
        return (
            "Struktur Folder:\n\n"
            "- automasi/ : Hasil klip siap upload\n"
            "- automasi/done/ : Part yang sudah ter-upload\n"
            "- downloads/ : Video YouTube yang sudah diunduh\n"
            "- browser_profiles/ : Sesi login sosmed\n"
            "- debug_meta/ : Screenshot debug upload"
        )

    if any(w in q for w in ("durasi", "duration", "part", "berapa lama")):
        return (
            "Durasi Part:\n\n"
            "Default: 800 detik (13:20 menit) per part\n"
            "Video < 20:20 menit diupload FULL tanpa split (lebih banyak yang nonton).\n"
            "Video >= 20:20 menit di-split jadi beberapa part.\n"
            "Ganti durasi part: python batch_clipper_fb.py <url> 180\n"
            "       (180 detik per part)\n\n"
            "Part terakhir yang sangat pendek (< 30% durasi part)\n"
            "otomatis digabung ke part sebelumnya."
        )

    if any(w in q for w in ("web ui", "webui", "dashboard")):
        return (
            "Web UI Dashboard:\n\n"
            "Buka: klik WEB_UI.bat atau python web.py\n"
            "Akses: http://localhost:5000\n\n"
            "Fitur: Monitor progress, jalankan clipping,\n"
            "lihat log real-time, kontrol daemon upload."
        )

    # Default
    return (
        "AI Clipper adalah program untuk memotong video YouTube secara otomatis\n"
        "dan mengunggahnya ke Facebook Reels.\n\n"
        "Cara pakai: Buka Aiclipper.bat, masukkan link YouTube, tunggu selesai.\n\n"
        "Tanya lebih lanjut tentang: cara pakai, upload gagal, install,\n"
        "telegram bot, login sosmed, fitur, folder, durasi part, atau web UI."
    )


# =========================================================================
# FUNGSI UTAMA - fallback chain
# =========================================================================
def chat_with_fallback(prompt, max_tokens=2048):
    """
    Kirim pertanyaan ke AI dengan fallback chain:
      1. Hugging Face (gratis, tanpa API key)
      2. Groq / OpenAI / OpenRouter (perlu API key)
      3. Knowledge base lokal (selalu tersedia)
    """
    # 1. Hugging Face - gratis, tanpa API key
    result = _call_hf_inference(prompt, max_tokens=min(max_tokens, 1024))
    if result:
        return result

    # 2. Groq / OpenAI / OpenRouter - perlu API key
    result = _call_litellm(prompt, max_tokens=max_tokens)
    if result:
        return result

    # 3. Knowledge base lokal - selalu tersedia
    print("[AI] Menggunakan knowledge base lokal", file=sys.stderr)
    return _local_knowledge_reply(prompt)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        user_prompt = " ".join(sys.argv[1:])
        print(chat_with_fallback(user_prompt))
    else:
        print("Usage: python resilient_ai.py 'your prompt here'")
