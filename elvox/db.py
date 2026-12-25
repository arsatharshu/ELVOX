import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone

import config

DEFAULTS = {
    "language": "auto", "voice": "", "speed": 1.0, "noise_reduction": False,
    "vad": "auto", "translation_enabled": False, "consent": False,
    "keep_audio": True, "microphone": "",
}


def connect():
    conn = sqlite3.connect(config.DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    return conn


def init():
    for folder in (config.DATA, config.UPLOADS, config.GENERATED):
        folder.mkdir(parents=True, exist_ok=True)
    with closing(connect()) as c, c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS records(
            id INTEGER PRIMARY KEY AUTOINCREMENT, created TEXT, kind TEXT,
            filename TEXT, audio TEXT, text TEXT DEFAULT '', language TEXT,
            words TEXT DEFAULT '[]', confidence REAL, status TEXT,
            error TEXT, seconds REAL, processing REAL,
            generated TEXT, translation TEXT, target TEXT);
        CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
        """)


def add(**fields):
    fields["created"] = datetime.now(timezone.utc).isoformat()
    cols = ",".join(fields)
    marks = ",".join("?" * len(fields))
    with closing(connect()) as c, c:
        return c.execute(f"INSERT INTO records({cols}) VALUES({marks})",
                         list(fields.values())).lastrowid


def update(record_id, **fields):
    sets = ",".join(f"{k}=?" for k in fields)
    with closing(connect()) as c, c:
        c.execute(f"UPDATE records SET {sets} WHERE id=?",
                  [*fields.values(), record_id])


def _row(row):
    item = dict(row)
    item["words"] = json.loads(item["words"] or "[]")
    return item


def get(record_id):
    with closing(connect()) as c:
        row = c.execute("SELECT * FROM records WHERE id=?",
                        (record_id,)).fetchone()
    return _row(row) if row else None


def recent(limit=500):
    with closing(connect()) as c:
        rows = c.execute("SELECT * FROM records ORDER BY id DESC LIMIT ?",
                         (limit,)).fetchall()
    return [_row(r) for r in rows]


def count():
    with closing(connect()) as c:
        return c.execute("SELECT COUNT(*) FROM records").fetchone()[0]


def remove(record_id):
    with closing(connect()) as c, c:
        c.execute("DELETE FROM records WHERE id=?", (record_id,))


def settings():
    with closing(connect()) as c:
        stored = {r["key"]: json.loads(r["value"])
                  for r in c.execute("SELECT * FROM settings")}
    return {**DEFAULTS, **stored}


def save_settings(values):
    with closing(connect()) as c, c:
        for key, value in values.items():
            if key in DEFAULTS and isinstance(value, type(DEFAULTS[key])
                                              if key != "speed"
                                              else (int, float)):
                c.execute("INSERT OR REPLACE INTO settings VALUES(?,?)",
                          (key, json.dumps(value)))
