"""
smart_retry.py — RETRY CERDAS BERDASARKAN WAKTU & TIPE ERROR
=============================================================
Retry tidak lagi statis — sesuaikan jeda berdasarkan:
1. Jam (peak hours = jeda lebih lama)
2. Tipe error (rate limit = jeda sangat lama)

Cara pakai:
  from smart_retry import SmartRetry
  retry = SmartRetry()
  delay = retry.get_delay(attempt=1, error_msg="try again later", platform="facebook")
"""

import time
from datetime import datetime
from typing import Any


class SmartRetry:
    # Base delays per attempt (detik)
    BASE_DELAYS: dict[int, int] = {
        1: 20,    # Percobaan pertama: 20 detik
        2: 60,    # Percobaan kedua: 1 menit
        3: 180,   # Percobaan ketiga: 3 menit
    }

    # Error types yang butuh jeda sangat lama
    SEVERE_ERRORS: dict[str, int] = {
        "try again later": 600,       # 10 menit
        "rate limit": 900,            # 15 menit
        "too many requests": 900,     # 15 menit
        "slow down": 600,             # 10 menit
        "temporarily blocked": 1800,  # 30 menit
        "spam": 3600,                 # 1 jam
    }

    PLATFORM_MULTIPLIER: dict[str, float] = {
        "facebook": 1.0,
    }

    # Peak hours (WIB) — jam sibuk upload = jeda lebih lama
    PEAK_HOURS: list[int] = list(range(18, 23))  # 18:00 - 22:59 WIB
    PEAK_MULTIPLIER: float = 1.5

    def get_delay(self, attempt: int = 1, error_msg: str | None = None,
                  platform: str = "facebook") -> int:
        """
        Hitung jeda retry cerdas.

        attempt: nomor percobaan (1, 2, 3, ...)
        error_msg: pesan error dari upload
        platform: "facebook"
        """
        # 1. Base delay
        delay: int = self.BASE_DELAYS.get(attempt, 300)

        # 2. Cek error severity
        if error_msg:
            error_lower = error_msg.lower()
            for keyword, severe_delay in self.SEVERE_ERRORS.items():
                if keyword in error_lower:
                    delay = max(delay, severe_delay)
                    break

        # 3. Platform multiplier
        multiplier: float = self.PLATFORM_MULTIPLIER.get(platform, 1.0)
        delay = int(delay * multiplier)

        # 4. Peak hours multiplier
        try:
            now = datetime.now()
            if now.hour in self.PEAK_HOURS:
                delay = int(delay * self.PEAK_MULTIPLIER)
        except Exception:
            pass

        return delay

    def is_rate_limit_error(self, error_msg: str | None) -> bool:
        """Cek apakah error adalah rate limit."""
        if not error_msg:
            return False
        msg_lower = error_msg.lower()
        rate_limit_keywords = [
            "try again later", "rate limit", "too many requests",
            "slow down", "temporarily blocked", "spam"
        ]
        return any(k in msg_lower for k in rate_limit_keywords)

    def get_delay_text(self, delay_seconds: int) -> str:
        """Konversi delay ke teks yang mudah dibaca."""
        if delay_seconds < 60:
            return f"{delay_seconds} detik"
        elif delay_seconds < 3600:
            return f"{delay_seconds // 60} menit {delay_seconds % 60} detik"
        else:
            return f"{delay_seconds // 3600} jam {(delay_seconds % 3600) // 60} menit"

    def get_recommendation(self, error_msg: str | None, platform: str,
                           attempt: int) -> str | None:
        """Rekomendasi untuk user berdasarkan kondisi."""
        if self.is_rate_limit_error(error_msg):
            return (
                f"⚠️ Rate limit terdeteksi! "
                f"Program akan jeda {self.get_delay_text(self.get_delay(attempt, error_msg, platform))} "
                f"sebelum mencoba ulang. Jangan jalankan upload manual selama jeda."
            )
        return None


# Singleton instance
_smart_retry: SmartRetry | None = None


def get_smart_retry() -> SmartRetry:
    global _smart_retry
    if _smart_retry is None:
        _smart_retry = SmartRetry()
    return _smart_retry
