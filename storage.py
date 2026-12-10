"""
storage.py - settings (JSON), results (SQLite), TXT report and model download.
"""
import datetime
import json
import re
import sqlite3
import urllib.request

import config


def ensure_dirs():
    for d in (config.DATA_DIR, config.MODEL_DIR, config.REPORT_DIR):
        d.mkdir(parents=True, exist_ok=True)


# ---------- Settings ----------
def load_settings():
    s = dict(config.DEFAULT_SETTINGS)
    try:
        with open(config.SETTINGS_FILE, "r", encoding="utf-8") as f:
            s.update(json.load(f))
    except Exception:
        pass
    return s


def save_settings(s):
    ensure_dirs()
    with open(config.SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(s, f, indent=2)


# ---------- Face model ----------
def ensure_model():
    """Downloads the face model from the internet if it is missing (first run only)."""
    ensure_dirs()
    if config.MODEL_PATH.exists():
        return
    tmp = config.MODEL_PATH.with_suffix(".tmp")
    urllib.request.urlretrieve(config.MODEL_URL, tmp)
    tmp.replace(config.MODEL_PATH)


# ---------- Results (database) ----------
def _db():
    ensure_dirs()
    conn = sqlite3.connect(config.DB_FILE)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS results ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, created TEXT, name TEXT, "
        "age INTEGER, summary TEXT, report TEXT)"
    )
    return conn


def save_result(name, age, summary, report):
    conn = _db()
    with conn:
        conn.execute(
            "INSERT INTO results(created, name, age, summary, report) VALUES (?,?,?,?,?)",
            (datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), name, age, summary, report),
        )
    conn.close()


def list_results():
    conn = _db()
    rows = conn.execute(
        "SELECT id, created, name, age, summary, report FROM results ORDER BY id DESC"
    ).fetchall()
    conn.close()
    return rows


def export_report(report, name):
    ensure_dirs()
    safe = re.sub(r"[^A-Za-z0-9_-]+", "_", name or "user").strip("_") or "user"
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    path = config.REPORT_DIR / f"report_{safe}_{stamp}.txt"
    header = f"{config.APP_TITLE} v{config.APP_VERSION}\nName: {name or '-'}\n" \
             f"Date: {datetime.datetime.now():%Y-%m-%d %H:%M}\n\n"
    path.write_text(header + report, encoding="utf-8")
    return path
