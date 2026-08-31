"""
session_stats.py — STATISTIK UPLOAD PER SESI
=============================================
Mencatat statistik upload: berapa sukses, gagal, durasi, pattern kegagalan.
Data disimpan di session_stats.json untuk analisis.

Cara pakai:
  from session_stats import SessionStats
  stats = SessionStats()
  stats.start_session()
  stats.record_attempt("part_1", "facebook", True)
  stats.record_attempt("part_1", "facebook", False, "login expired")
  stats.end_session()
"""

import json
import os
import time
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATS_FILE = os.path.join(BASE_DIR, "session_stats.json")


class SessionStats:
    def __init__(self):
        self.data = self._load()
        self.current_session = None
        self.session_start = None

    def _load(self):
        if os.path.exists(STATS_FILE):
            try:
                with open(STATS_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return {"sessions": [], "totals": {
            "total_uploads": 0,
            "total_success": 0,
            "total_failed": 0,
            "avg_duration_minutes": 0
        }}

    def _save(self):
        try:
            with open(STATS_FILE, "w", encoding="utf-8") as f:
                json.dump(self.data, f, indent=2, ensure_ascii=False)
        except Exception:
            pass

    def start_session(self):
        """Mulai sesi baru."""
        self.session_start = time.time()
        self.current_session = {
            "id": len(self.data["sessions"]) + 1,
            "start_time": datetime.now().isoformat(),
            "start_timestamp": self.session_start,
            "end_time": None,
            "duration_minutes": 0,
            "total_parts": 0,
            "success_parts": 0,
            "failed_parts": 0,
            "attempts": [],
            "failed_details": [],
            "platform_stats": {},
        }

    def record_attempt(self, part_name, platform, success, error_msg=None, duration_seconds=0):
        """Catat satu attempt upload."""
        if not self.current_session:
            return

        self.current_session["attempts"].append({
            "part": part_name,
            "platform": platform,
            "success": success,
            "error": error_msg,
            "duration_seconds": duration_seconds,
            "timestamp": datetime.now().isoformat(),
        })

        # Platform stats
        ps = self.current_session["platform_stats"].setdefault(platform, {
            "success": 0, "failed": 0, "errors": []
        })
        if success:
            ps["success"] += 1
            self.current_session["success_parts"] += 1
        else:
            ps["failed"] += 1
            self.current_session["failed_parts"] += 1
            if error_msg:
                ps["errors"].append(error_msg)
                self.current_session["failed_details"].append({
                    "part": part_name,
                    "platform": platform,
                    "error": error_msg,
                })

    def record_part_done(self, part_name, total_platforms_ok):
        """Catat satu part selesai (semua platform sukses)."""
        if not self.current_session:
            return
        self.current_session["total_parts"] += 1

    def end_session(self):
        """Akhiri sesi dan simpan."""
        if not self.current_session or not self.session_start:
            return

        duration = time.time() - self.session_start
        self.current_session["end_time"] = datetime.now().isoformat()
        self.current_session["duration_minutes"] = round(duration / 60, 1)

        self.data["sessions"].append(self.current_session)

        # Update totals
        t = self.data["totals"]
        t["total_uploads"] += self.current_session["total_parts"]
        t["total_success"] += self.current_session["success_parts"]
        t["total_failed"] += self.current_session["failed_parts"]
        n = len(self.data["sessions"])
        total_dur = sum(s["duration_minutes"] for s in self.data["sessions"])
        t["avg_duration_minutes"] = round(total_dur / n, 1) if n > 0 else 0

        self._save()
        session = self.current_session
        self.current_session = None
        self.session_start = None
        return session

    def get_recent_sessions(self, count=10):
        """Ambil N sesi terakhir."""
        return self.data["sessions"][-count:]

    def get_failure_patterns(self):
        """Analisis pattern kegagalan."""
        error_counts: dict[str, int] = {}
        platform_failures: dict[str, int] = {}

        for session in self.data["sessions"]:
            for detail in session.get("failed_details", []):
                err = detail.get("error", "unknown")
                plat = detail.get("platform", "unknown")
                error_counts[err] = error_counts.get(err, 0) + 1
                platform_failures[plat] = platform_failures.get(plat, 0) + 1

        return {
            "top_errors": sorted(error_counts.items(), key=lambda x: -x[1])[:5],
            "platform_failures": platform_failures,
            "total_sessions": len(self.data["sessions"]),
            "overall_success_rate": self._success_rate(),
        }

    def _success_rate(self):
        t = self.data["totals"]
        total = t["total_success"] + t["total_failed"]
        if total == 0:
            return "N/A"
        return f"{round(t['total_success'] / total * 100, 1)}%"

    def get_summary(self):
        """Ringkasan untuk Web UI."""
        recent = self.get_recent_sessions(5)
        patterns = self.get_failure_patterns()
        return {
            "totals": self.data["totals"],
            "recent_sessions": [
                {
                    "id": s["id"],
                    "start": s["start_time"],
                    "duration": s["duration_minutes"],
                    "total": s["total_parts"],
                    "success": s["success_parts"],
                    "failed": s["failed_parts"],
                }
                for s in recent
            ],
            "patterns": patterns,
        }


def get_stats_summary():
    """Helper untuk Web UI — baca stats tanpa class."""
    stats = SessionStats()
    return stats.get_summary()
