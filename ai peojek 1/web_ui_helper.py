"""
web_ui_helper.py — HELPER MODUL UNTUK WEB UI
=============================================
Menyediakan akses program ke semua data & fungsi yang dibutuhkan web dashboard.
Semua operasi yang berat dijalankan di thread terpisah agar tidak blocking.
"""

import asyncio
import json
import os
import re
import sys
import subprocess
import threading
import time
from typing import Any
import math
import shutil

# Paksa UTF-8
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    except Exception:
        pass

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Daemon control file — write a command here for auto_upload_trigger.py to read
DAEMON_CMD_FILE = os.path.join(BASE_DIR, "daemon_command.json")
AUTOMASI_DIR = os.path.join(BASE_DIR, "automasi")
DONE_DIR = os.path.join(AUTOMASI_DIR, "done")
DOWNLOADS_DIR = os.path.join(BASE_DIR, "downloads")
OUTPUT_CLIPS_DIR = os.path.join(BASE_DIR, "output_clips")
DEBUG_DIR = os.path.join(BASE_DIR, "debug_meta")
CACHE_DIR = os.path.join(BASE_DIR, "cache")
PROFILES_DIR = os.path.join(BASE_DIR, "browser_profiles")

HISTORY_FILE = os.path.join(BASE_DIR, "upload_history.json")
PROGRESS_FILE = os.path.join(BASE_DIR, "clipper_progress.json")
PLATFORM_FILE = os.path.join(BASE_DIR, "upload_platforms.json")
REGISTRY_FILE = os.path.join(BASE_DIR, "clip_registry.json")
QUEUE_FILE = os.path.join(BASE_DIR, "clip_queue.json")
LOG_FILE = os.path.join(BASE_DIR, "automation_run.log")


# ---------------------------------------------------------------------------
# JSON loaders
# ---------------------------------------------------------------------------
def _load_json(path, default=None):
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data
        except Exception:
            pass
    return default if default is not None else {}


def load_history():
    return _load_json(HISTORY_FILE, {})


def load_progress():
    return _load_json(PROGRESS_FILE, {})


def load_platforms():
    return _load_json(PLATFORM_FILE, {})


def load_registry():
    return _load_json(REGISTRY_FILE, {"projects": {}}).get("projects", {})


def load_queue():
    data = _load_json(QUEUE_FILE, {"items": []})
    return data.get("items", [])


# ---------------------------------------------------------------------------
# Status helper
# ---------------------------------------------------------------------------
def get_disk_usage():
    """Get disk usage info for key folders."""
    info = {}
    for name, path in [("downloads", DOWNLOADS_DIR), ("automasi", AUTOMASI_DIR),
                       ("output_clips", OUTPUT_CLIPS_DIR), ("debug_meta", DEBUG_DIR)]:
        total_size = 0
        file_count = 0
        if os.path.isdir(path):
            for root, dirs, files in os.walk(path):
                for f in files:
                    fp = os.path.join(root, f)
                    try:
                        total_size += os.path.getsize(fp)
                        file_count += 1
                    except OSError:
                        pass
        info[name] = {"size_bytes": total_size, "file_count": file_count}
    return info


def get_clip_progress():
    """Compute per-project upload progress."""
    history = load_history()
    progress = load_progress()
    registry = load_registry()
    platforms = load_platforms()
    result = []

    # Gabungkan video_id dari SEMUA sumber: progress, registry, history
    all_video_ids = set()
    all_video_ids.update(progress.keys())
    all_video_ids.update(registry.keys())
    all_video_ids.update(history.keys())

    # Hitung expected_parts dari file automasi/ jika tidak ada di progress
    automasi_parts: dict[str, int] = {}  # vid -> max part number found
    if os.path.isdir(AUTOMASI_DIR):
        for f in os.listdir(AUTOMASI_DIR):
            if f.startswith("fbupload_") and f.endswith(".mp4"):
                match = re.search(r'fbupload_([A-Za-z0-9_-]{6,12})_(\d+)', f)
                if match:
                    vid, part = match.group(1), int(match.group(2))
                    automasi_parts[vid] = max(automasi_parts.get(vid, 0), part)
    # Juga cek done folder
    if os.path.isdir(DONE_DIR):
        for f in os.listdir(DONE_DIR):
            if f.startswith("fbupload_") and f.endswith(".mp4"):
                match = re.search(r'fbupload_([A-Za-z0-9_-]{6,12})_(\d+)', f)
                if match:
                    vid, part = match.group(1), int(match.group(2))
                    automasi_parts[vid] = max(automasi_parts.get(vid, 0), part)

    for vid in all_video_ids:
        # Hitung expected_parts dari berbagai sumber
        pdata = progress.get(vid, {})
        expected = pdata.get("last_part", 0)
        # Fallback: hitung dari automasi_parts (file yang ada di folder)
        if expected == 0 and vid in automasi_parts:
            expected = automasi_parts[vid]
        # Fallback: hitung dari history (jumlah part yang sudah di-upload)
        if expected == 0:
            hist_parts = history.get(vid, [])
            if hist_parts:
                expected = max(hist_parts)
        uploaded = sorted(history.get(vid, []))
        uploaded_count = len(uploaded)
        is_complete = uploaded_count >= expected and expected > 0

        # Per-platform status
        per_platform = {}
        for p in ["facebook"]:
            parts_done = 0
            for part_num in range(1, expected + 1):
                key = f"{vid}_{part_num}"
                if platforms.get(key, {}).get(p):
                    parts_done += 1
            per_platform[p] = {"done": parts_done, "total": expected}

        # Check automasi/ folder for remaining files
        remaining = []
        if os.path.isdir(AUTOMASI_DIR):
            for f in os.listdir(AUTOMASI_DIR):
                if f.startswith(f"fbupload_{vid}_") and f.endswith(".mp4"):
                    remaining.append(f)

        done_files = []
        if os.path.isdir(DONE_DIR):
            for f in os.listdir(DONE_DIR):
                if f.startswith(f"fbupload_{vid}_") and f.endswith(".mp4"):
                    done_files.append(f)

        # Raw video
        raw_exists = os.path.isfile(os.path.join(DOWNLOADS_DIR, f"{vid}.mp4"))
        raw_size = 0
        if raw_exists:
            try:
                raw_size = os.path.getsize(os.path.join(DOWNLOADS_DIR, f"{vid}.mp4"))
            except OSError:
                pass

        proj_info = registry.get(vid, {})
        result.append({
            "video_id": vid,
            "title": proj_info.get("title", vid),
            "url": proj_info.get("url", ""),
            "kind": proj_info.get("kind", ""),
            "expected_parts": expected,
            "uploaded_parts": uploaded,
            "uploaded_count": uploaded_count,
            "is_complete": is_complete,
            "per_platform": per_platform,
            "remaining_files": remaining,
            "done_files": done_files,
            "raw_video_exists": raw_exists,
            "raw_video_size": raw_size,
        })

    # Sort: incomplete first, then by uploaded count ascending
    result.sort(key=lambda x: (x["is_complete"], x["uploaded_count"]))
    return result


def get_automasi_files():
    """List files in automasi/ folder with metadata."""
    files: list[dict[str, Any]] = []
    if not os.path.isdir(AUTOMASI_DIR):
        return files
    history = load_history()
    platforms = load_platforms()

    for f in sorted(os.listdir(AUTOMASI_DIR)):
        if not f.startswith("fbupload_") or not f.endswith(".mp4"):
            continue
        fpath = os.path.join(AUTOMASI_DIR, f)
        try:
            size = os.path.getsize(fpath)
        except OSError:
            size = 0

        # Extract video_id and part
        match = re.search(r'fbupload_([A-Za-z0-9_-]{11})_(\d+)', f)
        vid = match.group(1) if match else ""
        part = int(match.group(2)) if match else 0

        already_uploaded = part in history.get(vid, [])
        plat_status = platforms.get(f"{vid}_{part}", {})

        files.append({
            "name": f,
            "size": size,
            "size_mb": round(size / (1024 * 1024), 1),
            "video_id": vid,
            "part": part,
            "already_uploaded": already_uploaded,
            "platforms": plat_status,
        })

    files.sort(key=lambda x: (x["video_id"], x["part"]))
    return files


def get_done_files():
    """List files in automasi/done/ folder."""
    files: list[dict[str, Any]] = []
    if not os.path.isdir(DONE_DIR):
        return files
    for f in sorted(os.listdir(DONE_DIR)):
        if not f.endswith(".mp4"):
            continue
        fpath = os.path.join(DONE_DIR, f)
        try:
            size = os.path.getsize(fpath)
        except OSError:
            size = 0
        files.append({"name": f, "size": size, "size_mb": round(size / (1024 * 1024), 1)})
    return files


def get_download_files():
    """List files in downloads/ folder."""
    files: list[dict[str, Any]] = []
    if not os.path.isdir(DOWNLOADS_DIR):
        return files
    for f in sorted(os.listdir(DOWNLOADS_DIR)):
        fpath = os.path.join(DOWNLOADS_DIR, f)
        if os.path.isfile(fpath):
            try:
                size = os.path.getsize(fpath)
            except OSError:
                size = 0
            files.append({"name": f, "size": size, "size_mb": round(size / (1024 * 1024), 1)})
    return files


def get_login_status():
    """Check if browser profiles exist (rough login status)."""
    profiles = {}
    for name, folder in [("Facebook", "FBautomation")]:
        path = os.path.join(PROFILES_DIR, folder)
        exists = os.path.isdir(path)
        has_cookies = False
        if exists:
            # Check if Default/Cookies exists (rough indicator)
            cookies_path = os.path.join(path, "Default", "Cookies")
            has_cookies = os.path.isfile(cookies_path)
        profiles[name] = {"exists": exists, "has_cookies": has_cookies}
    return profiles


def get_recent_logs(lines=50):
    """Read last N lines from automation_run.log."""
    if not os.path.isfile(LOG_FILE):
        return []
    try:
        with open(LOG_FILE, "r", encoding="utf-8", errors="replace") as f:
            all_lines = f.readlines()
        return [l.rstrip() for l in all_lines[-lines:]]
    except Exception:
        return []


DAEMON_STATUS_FILE = os.path.join(BASE_DIR, "daemon_status.json")


# ---------------------------------------------------------------------------
# Daemon status
# ---------------------------------------------------------------------------
def get_daemon_status():
    """Read daemon status file written by auto_upload_trigger.py --daemon."""
    if os.path.exists(DAEMON_STATUS_FILE):
        try:
            with open(DAEMON_STATUS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            # Calculate uptime
            if "timestamp" in data:
                data["age_seconds"] = round(time.time() - data["timestamp"], 1)
            return data
        except Exception:
            pass
    return {"state": "unknown"}


def is_daemon_running():
    """Check if a daemon process is actually alive (not just stale status file)."""
    status = get_daemon_status()
    if status.get("state") in ("running", "retrying", "idle"):
        age = status.get("age_seconds", 999)
        return age < 120
    return False


def start_daemon(interval=60):
    """Start auto_upload_trigger.py in daemon mode."""
    args = ["python", "auto_upload_trigger.py", "--daemon", f"--interval={interval}"]
    return run_subprocess(args, name="daemon-uploader")


def stop_daemon():
    """Stop the daemon by killing all daemon-related processes."""
    stopped = False
    for pid, info in list(_running_processes.items()):
        if "daemon" in info.get("name", "").lower():
            try:
                info["proc"].kill()
                stopped = True
            except Exception:
                pass
    # Also clean up the status file
    try:
        if os.path.exists(DAEMON_STATUS_FILE):
            os.remove(DAEMON_STATUS_FILE)
    except Exception:
        pass
    return stopped


def get_env_status():
    """Check if .env file exists and has keys."""
    env_path = os.path.join(BASE_DIR, ".env")
    if not os.path.isfile(env_path):
        return {"exists": False, "keys": []}
    keys = []
    try:
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    if v.strip():
                        keys.append(k.strip())
    except Exception:
        pass
    return {"exists": True, "keys": keys}


# ---------------------------------------------------------------------------
# Process runners (all run in subprocess, non-blocking)
# ---------------------------------------------------------------------------

# Global registry of running processes
_running_processes: dict[int, Any] = {}
_process_logs: dict[int, list[str]] = {}  # pid -> list of log lines


def _reader_thread(proc, pid, log_callback=None):
    """Read stdout/stderr from subprocess and store lines."""
    _process_logs[pid] = []
    try:
        for line in iter(proc.stdout.readline, ""):
            if not line:
                break
            line = line.rstrip("\n\r")
            _process_logs[pid].append(line)
            # Keep only last 500 lines per process
            if len(_process_logs[pid]) > 500:
                _process_logs[pid] = _process_logs[pid][-500:]
            if log_callback:
                log_callback(pid, line)
    except Exception:
        pass
    try:
        proc.wait()
    except Exception:
        pass
    _running_processes.pop(pid, None)


def run_subprocess(args, name="process", cwd=None):
    """Start a subprocess in background thread. Returns pid."""
    if cwd is None:
        cwd = BASE_DIR
    try:
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        env["KLIP_AUTO_UPLOAD"] = "y"  # Auto-confirm upload for batch_clipper

        # Use venv python if available
        venv_python = os.path.join(BASE_DIR, ".venv", "Scripts", "python.exe")
        if os.path.isfile(venv_python) and args[0] in ("python", "python.exe"):
            args = [venv_python] + args[1:]

        proc = subprocess.Popen(
            args,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            cwd=cwd,
            env=env,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        pid = proc.pid
        _running_processes[pid] = {"name": name, "proc": proc, "started": time.time(), "args": args}

        t = threading.Thread(target=_reader_thread, args=(proc, pid), daemon=True)
        t.start()
        return pid
    except Exception as e:
        return None


def run_batch_clipper(youtube_url, part_duration=800):
    """Run batch_clipper_fb.py with given URL."""
    args = ["python", "batch_clipper_fb.py", youtube_url, str(part_duration)]
    return run_subprocess(args, name=f"klip: {youtube_url[:40]}")


def run_auto_upload():
    """Run auto_upload_trigger.py."""
    args = ["python", "auto_upload_trigger.py"]
    return run_subprocess(args, name="upload-otomatis")


def run_upload_pilih_tujuan():
    """Run upload_pilih_tujuan.py (manual mode)."""
    args = ["python", "upload_pilih_tujuan.py"]
    return run_subprocess(args, name="upload-manual")


def run_login_facebook():
    """Run login_manager.py for Facebook."""
    args = ["python", "login_manager.py", "1"]
    return run_subprocess(args, name="login-facebook")




def run_clean_preview():
    """Run bersihkan_dalam.py (preview mode)."""
    args = ["python", "bersihkan_dalam.py"]
    return run_subprocess(args, name="bersihkan-preview")


def run_clean_execute():
    """Run bersihkan_dalam.py --delete."""
    args = ["python", "bersihkan_dalam.py", "--delete"]
    return run_subprocess(args, name="bersihkan-eksekusi")


def run_check_install():
    """Run cek_instalasi.py."""
    args = ["python", "cek_instalasi.py"]
    return run_subprocess(args, name="cek-instalasi")


def run_kill_browsers():
    """Kill browser processes that lock automasi profiles."""
    try:
        ps_script = (
            "Get-CimInstance Win32_Process -Filter \"Name='chrome.exe'\" | "
            "Where-Object { $_.CommandLine -like '*browser_profiles*' } | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
        )
        subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_script],
                       capture_output=True, timeout=30)
        subprocess.run(["taskkill", "/F", "/IM", "chromedriver.exe", "/T"], capture_output=True)
        return True
    except Exception:
        return False


def get_process_status(pid):
    """Get status of a running process."""
    info = _running_processes.get(pid)
    if not info:
        # Check if it has logs (might have finished)
        logs = _process_logs.get(pid, [])
        return {"running": False, "logs": logs}
    proc = info["proc"]
    running = proc.poll() is None
    return {
        "running": running,
        "name": info["name"],
        "started": info["started"],
        "elapsed": round(time.time() - info["started"], 1),
        "logs": _process_logs.get(pid, []),
    }


def get_all_processes():
    """Get all tracked processes."""
    result = {}
    for pid, info in list(_running_processes.items()):
        proc = info["proc"]
        running = proc.poll() is None
        result[pid] = {
            "running": running,
            "name": info["name"],
            "started": info["started"],
            "elapsed": round(time.time() - info["started"], 1),
            "logs": _process_logs.get(pid, [])[-20:],
        }
    return result


def kill_process(pid):
    """Kill a running process."""
    info = _running_processes.get(pid)
    if info:
        try:
            info["proc"].kill()
            return True
        except Exception:
            return False
    return False
