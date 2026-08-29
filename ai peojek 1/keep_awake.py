"""
keep_awake.py — MENCEGAH WINDOWS SLEEP/HIBERNATE SAAT PROGRAM BERJALAN
======================================================================

Masalah:
  Saat laptop ditinggal/kunci, Windows otomatis sleep setelah beberapa menit.
  Program automation (download, render, upload) BERHENTI TOTAL.

Solusi:
  Modul ini mengaktifkan Windows "thread execution state" via ctypes
  sehingga Windows TIDAK pernah sleep selama program berjalan.

Cara pakai:
  import keep_awake  # Cukup import sekali di awal program

Atau jalankan langsung:
  python keep_awake.py          # Aktifkan anti-sleep
  python keep_awake.py --off    # Nonaktifkan anti-sleep

Catatan:
  - Aman untuk semua Windows (XP - 11)
  - Tidak butuh hak admin
  - Otomatis nonaktif saat program selesai (atau restart)
  - Untuk membatalkan manual: restart Windows
"""

import sys
import ctypes
import ctypes.wintypes
import threading
import time
import atexit

# Windows API constants
ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001
ES_DISPLAY_REQUIRED = 0x00000002  # Mencegah screen timeout juga
ES_AWAYMODE_REQUIRED = 0x00000040  # Windows 8+ sleep prevention

# State tracking
_is_active = False
_keep_thread = None
_stop_event = threading.Event()


def _keep_awake_worker():
    """Worker thread: terus set Windows execution state agar tidak sleep."""
    while not _stop_event.is_set():
        try:
            # Set state setiap 30 detik (safety margin)
            ctypes.windll.kernel32.SetThreadExecutionState(
                ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED
            )
        except Exception:
            pass
        _stop_event.wait(30)


def enable():
    """Aktifkan anti-sleep mode."""
    global _is_active, _keep_thread
    
    if _is_active:
        return True
    
    if sys.platform != "win32":
        print("[keep_awake] Anti-sleep hanya untuk Windows. Di Linux/Mac tidak perlu.")
        return False
    
    try:
        # Set sekali langsung
        ctypes.windll.kernel32.SetThreadExecutionState(
            ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED
        )
        
        # Mulai background thread untuk safety
        _stop_event.clear()
        _keep_thread = threading.Thread(target=_keep_awake_worker, daemon=True)
        _keep_thread.start()
        
        _is_active = True
        print("[keep_awake] Anti-sleep AKTIF - program tidak akan sleep/hibernate.")
        return True
    except Exception as e:
        print(f"[keep_awake] Gagal mengaktifkan anti-sleep: {e}")
        print("[keep_awake]    Jalankan ANTI_SLEEP.bat sebagai alternatif.")
        return False


def disable():
    """Nonaktifkan anti-sleep mode."""
    global _is_active
    
    if not _is_active:
        return
    
    _stop_event.set()
    try:
        ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS)
    except Exception:
        pass
    _is_active = False
    print("[keep_awake] Anti-sleep dinonaktifkan.")


def is_active():
    """Cek apakah anti-sleep sedang aktif."""
    return _is_active


# --- Auto-activate saat import ---
# Modul ini langsung aktif saat di-import
if sys.platform == "win32":
    # Register cleanup saat program selesai
    atexit.register(disable)
    
    # Auto-activate (kecuali di mode --off)
    if "--off" not in sys.argv:
        enable()


# --- CLI mode ---
if __name__ == "__main__":
    if "--off" in sys.argv:
        disable()
        print("[keep_awake] Anti-sleep dinonaktifkan.")
    elif "--status" in sys.argv:
        if _is_active:
            print("[keep_awake] Status: AKTIF")
        else:
            print("[keep_awake] Status: NONAKTIF")
    else:
        print("[keep_awake] Anti-sleep diaktifkan.")
        print("[keep_awake] Tekan Ctrl+C untuk berhenti...")
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            disable()
            print("[keep_awake] Selesai.")
