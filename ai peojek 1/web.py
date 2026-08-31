# web.py - WEB DASHBOARD UNTUK AI CLIPPER
# Flask + SocketIO server yang menjalankan semua fungsi program
# dengan real-time logging via WebSocket.
# Jalankan: python web.py  atau klik WEB_UI.bat
# Buka browser: http://localhost:5000

import os
import sys
import json
import time
import threading
from typing import Any

# Paksa UTF-8
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    except Exception:
        pass

from flask import Flask, render_template, jsonify, request
from flask_socketio import SocketIO

import web_ui_helper as helper

app = Flask(__name__)
app.config["SECRET_KEY"] = "ai_clipper_web_dashboard_2026"
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="threading")

# Track active log streaming threads
_log_streams: dict[str, object] = {}


# ---------------------------------------------------------------------------
# Routes — Pages
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    return render_template("index.html")


# ---------------------------------------------------------------------------
# Routes — API
# ---------------------------------------------------------------------------
@app.route("/api/dashboard")
def api_dashboard():
    """Get all dashboard data."""
    try:
        return jsonify({
            "ok": True,
            "projects": helper.get_clip_progress(),
            "automasi_files": helper.get_automasi_files(),
            "done_files": helper.get_done_files(),
            "download_files": helper.get_download_files(),
            "disk_usage": helper.get_disk_usage(),
            "login_status": helper.get_login_status(),
            "env_status": helper.get_env_status(),
            "processes": helper.get_all_processes(),
            "queue": helper.load_queue(),
        })
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500


@app.route("/api/logs")
def api_logs():
    """Get recent log lines."""
    lines = request.args.get("lines", 80, type=int)
    return jsonify({"ok": True, "logs": helper.get_recent_logs(lines)})


@app.route("/api/process/<int:pid>")
def api_process_status(pid):
    """Get process status."""
    status = helper.get_process_status(pid)
    return jsonify({"ok": True, **status})


@app.route("/api/processes")
def api_processes():
    """Get all running processes."""
    return jsonify({"ok": True, "processes": helper.get_all_processes()})


@app.route("/api/kill/<int:pid>", methods=["POST"])
def api_kill_process(pid):
    """Kill a running process."""
    ok = helper.kill_process(pid)
    return jsonify({"ok": ok})


# ---------------------------------------------------------------------------
# Routes — Actions
# ---------------------------------------------------------------------------
@app.route("/api/action/clip", methods=["POST"])
def action_clip():
    """Start batch clipping."""
    data = request.get_json() or {}
    url = data.get("url", "").strip()
    duration = data.get("duration", 800)
    if not url:
        return jsonify({"ok": False, "error": "URL YouTube tidak boleh kosong"})
    pid = helper.run_batch_clipper(url, int(duration))
    if pid:
        return jsonify({"ok": True, "pid": pid, "message": f"Proses klip dimulai (PID: {pid})"})
    return jsonify({"ok": False, "error": "Gagal menjalankan proses"})


@app.route("/api/action/upload", methods=["POST"])
def action_upload():
    """Start auto upload."""
    pid = helper.run_auto_upload()
    if pid:
        return jsonify({"ok": True, "pid": pid, "message": f"Upload otomatis dimulai (PID: {pid})"})
    return jsonify({"ok": False, "error": "Gagal menjalankan proses"})


@app.route("/api/action/upload-manual", methods=["POST"])
def action_upload_manual():
    """Start manual upload (pilih tujuan)."""
    pid = helper.run_upload_pilih_tujuan()
    if pid:
        return jsonify({"ok": True, "pid": pid, "message": f"Upload manual dimulai (PID: {pid})"})
    return jsonify({"ok": False, "error": "Gagal menjalankan proses"})


@app.route("/api/action/login", methods=["POST"])
def action_login():
    """Open login browser."""
    data = request.get_json() or {}
    platform = data.get("platform", "facebook")
    if platform == "facebook":
        pid = helper.run_login_facebook()
    else:
        return jsonify({"ok": False, "error": "Platform tidak valid"})
    if pid:
        return jsonify({"ok": True, "pid": pid, "message": f"Login {platform} dimulai"})
    return jsonify({"ok": False, "error": "Gagal menjalankan proses"})


@app.route("/api/action/check-install", methods=["POST"])
def action_check_install():
    """Run installation check."""
    pid = helper.run_check_install()
    if pid:
        return jsonify({"ok": True, "pid": pid, "message": "Pemeriksaan instalasi dimulai"})
    return jsonify({"ok": False, "error": "Gagal menjalankan proses"})


@app.route("/api/action/kill-browsers", methods=["POST"])
def action_kill_browsers():
    """Kill browser processes."""
    ok = helper.run_kill_browsers()
    return jsonify({"ok": ok, "message": "Browser automasi ditutup" if ok else "Gagal menutup browser"})


@app.route("/api/action/clean-preview", methods=["POST"])
def action_clean_preview():
    """Run cleanup preview."""
    pid = helper.run_clean_preview()
    if pid:
        return jsonify({"ok": True, "pid": pid, "message": "Preview pembersihan dimulai"})
    return jsonify({"ok": False, "error": "Gagal menjalankan proses"})


@app.route("/api/action/clean-execute", methods=["POST"])
def action_clean_execute():
    """Run cleanup with delete."""
    pid = helper.run_clean_execute()
    if pid:
        return jsonify({"ok": True, "pid": pid, "message": "Pembersihan dimulai"})
    return jsonify({"ok": False, "error": "Gagal menjalankan proses"})


@app.route("/api/daemon/status")
def api_daemon_status():
    """Get daemon status."""
    status = helper.get_daemon_status()
    running = helper.is_daemon_running()
    return jsonify({"ok": True, "status": status, "running": running})


@app.route("/api/daemon/start", methods=["POST"])
def api_daemon_start():
    """Start daemon mode."""
    data = request.get_json() or {}
    interval = int(data.get("interval", 60))
    if helper.is_daemon_running():
        return jsonify({"ok": False, "error": "Daemon sudah berjalan"})
    pid = helper.start_daemon(interval)
    if pid:
        return jsonify({"ok": True, "pid": pid, "message": f"Daemon dimulai (interval: {interval}s)"})
    return jsonify({"ok": False, "error": "Gagal menjalankan daemon"})


@app.route("/api/daemon/stop", methods=["POST"])
def api_daemon_stop():
    """Stop daemon mode."""
    ok = helper.stop_daemon()
    return jsonify({"ok": ok, "message": "Daemon dihentikan" if ok else "Tidak ada daemon aktif"})


# === SESSION & STATS ===
@app.route("/api/session/check", methods=["POST"])
def api_session_check():
    """Run session health check."""
    pid = helper.run_subprocess(["python", "session_checker.py"], name="cek-sesi")
    if pid:
        return jsonify({"ok": True, "pid": pid, "message": "Pengecekan sesi dimulai"})
    return jsonify({"ok": False, "error": "Gagal menjalankan pengecekan"})


@app.route("/api/session/status")
def api_session_status():
    """Get session status from file."""
    try:
        from session_checker import get_session_status
        return jsonify({"ok": True, "status": get_session_status()})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)})


@app.route("/api/stats")
def api_stats():
    """Get session statistics."""
    try:
        from session_stats import get_stats_summary
        return jsonify({"ok": True, "stats": get_stats_summary()})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)})


@app.route("/api/screenshots")
def api_screenshots():
    """List debug screenshots."""
    debug_dir = os.path.join(helper.BASE_DIR, "debug_meta")
    files: list[dict[str, Any]] = []
    if os.path.isdir(debug_dir):
        for f in sorted(os.listdir(debug_dir)):
            if f.endswith(".png"):
                fpath = os.path.join(debug_dir, f)
                try:
                    mtime = os.path.getmtime(fpath)
                    size = os.path.getsize(fpath)
                    files.append({"name": f, "size": size, "mtime": mtime})
                except Exception:
                    pass
    files.sort(key=lambda x: -x["mtime"])
    return jsonify({"ok": True, "screenshots": files[:20]})


@app.route("/api/screenshot/<name>")
def api_screenshot_image(name):
    """Serve a debug screenshot image."""
    from flask import send_file
    fpath = os.path.join(helper.BASE_DIR, "debug_meta", name)
    if os.path.isfile(fpath) and name.endswith(".png"):
        return send_file(fpath, mimetype="image/png")
    return "Not found", 404


@app.route("/api/action/cleanup", methods=["POST"])
def api_cleanup():
    """Run auto cleanup."""
    pid = helper.run_subprocess(["python", "auto_cleanup.py"], name="auto-cleanup")
    if pid:
        return jsonify({"ok": True, "pid": pid, "message": "Cleanup dimulai"})
    return jsonify({"ok": False, "error": "Gagal menjalankan cleanup"})


# ---------------------------------------------------------------------------
# SocketIO — Real-time log streaming
# ---------------------------------------------------------------------------
@socketio.on("connect")
def handle_connect():
    print("[Web] Client terhubung.")


@socketio.on("disconnect")
def handle_disconnect():
    print("[Web] Client terputus.")


@socketio.on("subscribe_logs")
def handle_subscribe_logs(data):
    """Client subscribes to log updates from a process."""
    pid = data.get("pid")
    if not pid:
        return

    def stream_logs():
        last_count = 0
        while pid in helper._process_logs or pid in helper._running_processes:
            logs = helper._process_logs.get(pid, [])
            if len(logs) > last_count:
                new_lines = logs[last_count:]
                last_count = len(logs)
                socketio.emit("log_update", {"pid": pid, "lines": new_lines})
            if pid not in helper._running_processes and pid not in helper._process_logs:
                break
            socketio.sleep(0.5)
        # Send final status
        status = helper.get_process_status(pid)
        socketio.emit("process_done", {"pid": pid, "status": status})

    socketio.start_background_task(stream_logs)


@socketio.on("subscribe_all_logs")
def handle_subscribe_all_logs():
    """Subscribe to the automation_run.log file tail."""
    def stream_log_file():
        last_size = 0
        while True:
            try:
                log_path = os.path.join(helper.BASE_DIR, "automation_run.log")
                if os.path.isfile(log_path):
                    size = os.path.getsize(log_path)
                    if size > last_size:
                        with open(log_path, "r", encoding="utf-8", errors="replace") as f:
                            f.seek(last_size)
                            new_data = f.read()
                            last_size = size
                            if new_data.strip():
                                lines = [l for l in new_data.split("\n") if l.strip()]
                                socketio.emit("log_tail", {"lines": lines})
            except Exception:
                pass
            socketio.sleep(1)

    socketio.start_background_task(stream_log_file)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    print("=" * 60)
    print("   AI CLIPPER — WEB DASHBOARD")
    print("   http://localhost:5000")
    print("=" * 60)
    print("   Ctrl+C untuk berhenti")
    print("=" * 60)
    socketio.run(app, host="0.0.0.0", port=5000, debug=False, allow_unsafe_werkzeug=True)
