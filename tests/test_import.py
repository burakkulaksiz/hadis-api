import sqlite3

import hadis.importers.fawaz as fawaz
from hadis.verify import check
from tests.conftest import BOOKS, FIXTURES, load

TABLES = ["hadiths", "hadith_numbers", "hadith_texts", "grades", "sections", "import_issues", "editions"]


def snapshot(path):
    c = sqlite3.connect(path)
    out = {t: c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in TABLES}
    out["max_id"] = c.execute("SELECT MAX(id) FROM hadiths").fetchone()[0]
    c.close()
    return out


def test_counts_match_source(db_path, monkeypatch):
    monkeypatch.setattr(fawaz, "RAW_DIR", FIXTURES)
    conn = sqlite3.connect(db_path)
    ok, rows = check(conn, BOOKS)
    assert ok, rows


def test_idempotent(db_path, monkeypatch):
    monkeypatch.setattr(fawaz, "RAW_DIR", FIXTURES)
    before = snapshot(db_path)
    fawaz.run(db_path, books=BOOKS, log=lambda *a: None).close()
    assert snapshot(db_path) == before


def test_text_stored_verbatim(db_path):
    c = sqlite3.connect(db_path)
    for code in ("ara-abudawud", "tur-abudawud"):
        src = {fawaz.num_str(h["hadithnumber"]): h["text"] for h in load(code)["hadiths"]}
        rows = c.execute(
            """SELECT n.value, t.text FROM hadith_texts t JOIN editions e ON e.id = t.edition_id
               JOIN hadith_numbers n ON n.hadith_id = t.hadith_id AND n.scheme = 'fawaz.hadithnumber'
               WHERE e.code = ?""", (code,)).fetchall()
        assert rows and all(src[n] == text for n, text in rows)


def test_empty_texts_reported(db_path):
    c = sqlite3.connect(db_path)
    src_empty = {fawaz.num_str(h["hadithnumber"]) for h in load("tur-nasai")["hadiths"] if not h["text"].strip()}
    assert src_empty, "fixture boş metin içermeli"
    reported = {r[0] for r in c.execute(
        """SELECT i.number FROM import_issues i JOIN editions e ON e.id = i.edition_id
           WHERE e.code = 'tur-nasai' AND i.issue = 'empty_text'""")}
    assert reported == src_empty


def test_grades_keep_scholar_names(db_path):
    c = sqlite3.connect(db_path)
    src = [(g["name"], g["grade"]) for h in load("ara-abudawud")["hadiths"] for g in h["grades"]]
    db = c.execute("""SELECT s.name, g.grade FROM grades g JOIN scholars s ON s.id = g.scholar_id
                      JOIN editions e ON e.id = g.edition_id WHERE e.code = 'ara-abudawud'
                      ORDER BY g.hadith_id, g.position""").fetchall()
    assert db == src


def test_provenance(db_path):
    c = sqlite3.connect(db_path)
    rows = c.execute("""SELECT e.code, e.version, e.content_sha256, s.code FROM editions e
                        JOIN sources s ON s.id = e.source_id""").fetchall()
    fawaz_rows = [r for r in rows if r[3] == "fawazahmed0"]
    assert len(fawaz_rows) == 9
    assert all(v == "1" and sha and len(sha) == 64 for _, v, sha, _ in fawaz_rows)
    openiti = {r[0]: r for r in rows if r[3] == "openiti"}
    from hadis.importers import openiti_humaydi, openiti_tajrid
    assert openiti[openiti_tajrid.VERSION_URI][1] == openiti_tajrid.COMMIT
    assert openiti[openiti_humaydi.VERSION_URI][1] == openiti_humaydi.COMMIT
    assert all(len(r[2]) == 64 for r in openiti.values())

