import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = ROOT / "data" / "hadis.db"
SCHEMA = Path(__file__).with_name("schema.sql")
SCHEMA_VERSION = 5

# Eski veritabanlarına eklenecek sütunlar: (tablo, sütun, tanım)
MIGRATIONS = [
    ("collections", "collection_grade", "TEXT"),
    ("collections", "collection_grade_basis", "TEXT"),
    ("hadiths", "attributes_json", "TEXT"),
    ("sections", "parent_id", "INTEGER REFERENCES sections(id)"),
    ("sections", "level", "INTEGER"),
    ("sections", "name_tr_source", "TEXT"),
]


def connect(path=None, readonly=False) -> sqlite3.Connection:
    path = Path(path or DEFAULT_DB)
    if readonly:
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True, check_same_thread=False)
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(path)
        conn.execute("PRAGMA journal_mode=WAL")
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA.read_text(encoding="utf-8"))
    for table, column, decl in MIGRATIONS:
        cols = {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}
        if column not in cols:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {decl}")
    conn.execute("DELETE FROM schema_version")
    conn.execute("INSERT INTO schema_version(version) VALUES (?)", (SCHEMA_VERSION,))
    conn.commit()
