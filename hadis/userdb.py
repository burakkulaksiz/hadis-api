"""Kullanıcı verisi (okuma ilerlemesi). Hadis veritabanından AYRI, yazılabilir SQLite.

Yol: HADIS_USER_DB (canlıda Fly volume: /data/user.db), varsayılan data/user.db.
"""
import os
import sqlite3
from datetime import datetime, timezone

from hadis.db import ROOT

SCHEMA = """
CREATE TABLE IF NOT EXISTS reading_progress (
  collection  TEXT PRIMARY KEY,      -- okuma listesi anahtarı (ör. bukhari, jamiusul:k12)
  position    INTEGER NOT NULL,      -- listedeki sıra (1'den başlar)
  updated_at  TEXT NOT NULL
);
-- Yer imleri ve notlar. Kalıcı anahtar: koleksiyon + numara (veritabanı ID'si değil; her deploy'da DB yeniden üretilir)
CREATE TABLE IF NOT EXISTS bookmarks (
  id          INTEGER PRIMARY KEY,
  collection  TEXT NOT NULL,         -- bukhari, muslim, ..., jamiusul
  number      TEXT NOT NULL,         -- fawaz.hadithnumber / openiti.jamiusul
  note        TEXT,
  created_at  TEXT NOT NULL,
  updated_at  TEXT NOT NULL,
  UNIQUE (collection, number)
);
-- Sünnet-i Seniyye: "uyguluyorum" işaretleri (madde kimliği: sunnetler.json'daki s001…)
CREATE TABLE IF NOT EXISTS sunnah_practice (
  item_id     TEXT PRIMARY KEY,
  created_at  TEXT NOT NULL
);
"""


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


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
            (collection, position, _now()))


def get_bookmark(collection, number):
    with connect() as c:
        r = c.execute("SELECT * FROM bookmarks WHERE collection=? AND number=?", (collection, number)).fetchone()
        return dict(r) if r else None


def toggle_bookmark(collection, number):
    """Yer imi varsa siler (notuyla birlikte), yoksa ekler. Yeni durumu döner."""
    with connect() as c:
        r = c.execute("SELECT id, note FROM bookmarks WHERE collection=? AND number=?", (collection, number)).fetchone()
        if r:
            c.execute("DELETE FROM bookmarks WHERE id=?", (r["id"],))
            return None
        now = _now()
        c.execute("INSERT INTO bookmarks(collection, number, created_at, updated_at) VALUES (?,?,?,?)",
                  (collection, number, now, now))
    return get_bookmark(collection, number)


def save_note(collection, number, note):
    note = (note or "").strip() or None
    now = _now()
    with connect() as c:
        c.execute("""INSERT INTO bookmarks(collection, number, note, created_at, updated_at) VALUES (?,?,?,?,?)
                     ON CONFLICT(collection, number) DO UPDATE SET note=excluded.note, updated_at=excluded.updated_at""",
                  (collection, number, note, now, now))
    return get_bookmark(collection, number)


def list_bookmarks():
    with connect() as c:
        return [dict(r) for r in c.execute("SELECT * FROM bookmarks ORDER BY updated_at DESC")]


def export_all():
    """Yedek için tüm kullanıcı verisi."""
    with connect() as c:
        return {"exported_at": _now(),
                "reading_progress": [dict(r) for r in c.execute("SELECT * FROM reading_progress")],
                "bookmarks": [dict(r) for r in c.execute("SELECT * FROM bookmarks")],
                "sunnah_practice": [dict(r) for r in c.execute("SELECT * FROM sunnah_practice")]}


def practiced():
    with connect() as c:
        return {r["item_id"] for r in c.execute("SELECT item_id FROM sunnah_practice")}


def toggle_practice(item_id):
    """İşaret varsa kaldırır, yoksa ekler. Yeni durumu (True/False) döner."""
    with connect() as c:
        if c.execute("DELETE FROM sunnah_practice WHERE item_id=?", (item_id,)).rowcount:
            return False
        c.execute("INSERT INTO sunnah_practice(item_id, created_at) VALUES (?,?)", (item_id, _now()))
    return True
