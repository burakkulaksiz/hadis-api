"""Kullanıcı verisi (okuma ilerlemesi). Hadis veritabanından AYRI, yazılabilir SQLite.

Yol: HADIS_USER_DB (canlıda Fly volume: /data/user.db), varsayılan data/user.db.
"""
import os
import sqlite3
from datetime import datetime, timezone

from hadis.db import ROOT

SCHEMA = """
CREATE TABLE IF NOT EXISTS reading_progress (
  collection  TEXT PRIMARY KEY,
  position    INTEGER NOT NULL,      -- tekrarsız listedeki sıra (1'den başlar)
  updated_at  TEXT NOT NULL
);
"""


def path():
    return os.environ.get("HADIS_USER_DB", str(ROOT / "data" / "user.db"))


def connect():
    p = path()
    os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
    conn = sqlite3.connect(p)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def get_progress():
    with connect() as c:
        return {r["collection"]: dict(r) for r in c.execute("SELECT * FROM reading_progress")}


def set_progress(collection, position):
    with connect() as c:
        c.execute(
            """INSERT INTO reading_progress(collection, position, updated_at) VALUES (?,?,?)
               ON CONFLICT(collection) DO UPDATE SET position=excluded.position, updated_at=excluded.updated_at""",
            (collection, position, datetime.now(timezone.utc).isoformat(timespec="seconds")))
