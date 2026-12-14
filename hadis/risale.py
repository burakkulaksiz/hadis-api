"""Risale-i Nur'daki hadis alıntıları: ekran yardımcıları (veri: importers/risale.py)."""
import json
from functools import lru_cache

from hadis.api import db, db_path

SCHEMES = {"hadeethenc": "hadeethenc.id", "jamiusul": "openiti.jamiusul"}


def _scheme(slug):
    return SCHEMES.get(slug, "fawaz.hadithnumber")


def link_for(slug, number):
    if slug == "hadeethenc":
        return f"/hadeethenc/{number}"
    if slug == "jamiusul":
        return f"/camiul-usul/{number}"
    return f"/hadis/{slug}/{number}"


def linked_counts():
    """{(koleksiyon, numara): Risale'de geçme sayısı} — hadis kartlarındaki rozet için."""
    return _linked_counts(db_path())


@lru_cache
def _linked_counts(_path):
    with db() as conn:
        rows = conn.execute(
            """SELECT c.slug, n.value, COUNT(*) FROM hadith_links l JOIN hadiths h ON h.id = l.hadith_id_b
               JOIN collections c ON c.id = h.collection_id
               JOIN hadith_numbers n ON n.hadith_id = h.id AND n.scheme = CASE c.slug
                    WHEN 'hadeethenc' THEN 'hadeethenc.id' WHEN 'jamiusul' THEN 'openiti.jamiusul'
                    ELSE 'fawaz.hadithnumber' END
               WHERE l.relation = 'risale_quote' GROUP BY c.slug, n.value""").fetchall()
    return {(s, v): k for s, v, k in rows}


def count(slug, number):
    return linked_counts().get((slug, str(number)), 0)


def _quote(conn, hid):
    attrs = json.loads(conn.execute("SELECT attributes_json FROM hadiths WHERE id=?", (hid,)).fetchone()[0])
    texts = {r[0]: r[1] for r in conn.execute(
        """SELECT e.code, t.text FROM hadith_texts t JOIN editions e ON e.id = t.edition_id WHERE t.hadith_id=?""", (hid,))}
    qid = conn.execute("SELECT value FROM hadith_numbers WHERE hadith_id=? AND scheme='risale.id'", (hid,)).fetchone()[0]
    book_name = conn.execute("SELECT s.name_tr FROM hadiths h JOIN sections s ON s.id = h.section_id WHERE h.id=?",
                             (hid,)).fetchone()[0]
    matches = []
    for slug, name, num, note, tr in conn.execute(
            """SELECT c.slug, c.name_tr, n.value, l.note,
                      (SELECT t.text FROM hadith_texts t WHERE t.hadith_id = h.id AND t.language='tr'
                         AND t.kind='translation' LIMIT 1)
               FROM hadith_links l JOIN hadiths h ON h.id = l.hadith_id_b JOIN collections c ON c.id = h.collection_id
               JOIN hadith_numbers n ON n.hadith_id = h.id AND n.scheme = CASE c.slug
                    WHEN 'hadeethenc' THEN 'hadeethenc.id' WHEN 'jamiusul' THEN 'openiti.jamiusul'
                    ELSE 'fawaz.hadithnumber' END
               WHERE l.hadith_id_a = ? AND l.relation = 'risale_quote' ORDER BY c.id""", (hid,)):
        matches.append({"slug": slug, "name": name, "number": num, "url": link_for(slug, num),
                        "score": json.loads(note)["score"], "turkish": tr})
    fallback = next((m for m in matches if m["turkish"]), None)
    return {"id": qid, "hid": hid, "book_name": book_name, **attrs, "ar": texts.get("erisale-ar"),
            "meal": texts.get("erisale-meal"), "context": json.loads(texts.get("erisale-baglam") or "[]"),
            "matches": matches, "fallback": fallback}


def quotes_for(slug, number):
    with db() as conn:
        r = conn.execute("""SELECT n.hadith_id FROM hadith_numbers n JOIN collections c ON c.id = n.collection_id
                            WHERE c.slug=? AND n.scheme=? AND n.value=?""", (slug, _scheme(slug), str(number))).fetchone()
        if not r:
            return []
        ids = [x[0] for x in conn.execute(
            """SELECT l.hadith_id_a FROM hadith_links l JOIN hadiths h ON h.id = l.hadith_id_a
               WHERE l.hadith_id_b=? AND l.relation='risale_quote' ORDER BY h.sort_key""", (r[0],))]
        return [_quote(conn, i) for i in ids]


def books():
    with db() as conn:
        return [dict(r) for r in conn.execute(
            """SELECT s.id, s.name_tr AS name, s.name_en AS slug, COUNT(h.id) AS count,
                      SUM(EXISTS(SELECT 1 FROM hadith_links l WHERE l.hadith_id_a = h.id AND l.relation='risale_quote')) AS matched
               FROM sections s JOIN collections c ON c.id = s.collection_id AND c.slug = 'risale'
               JOIN hadiths h ON h.section_id = s.id GROUP BY s.id ORDER BY s.sort_key""")]


def book_quotes(book_slug):
    with db() as conn:
        s = conn.execute("""SELECT s.id, s.name_tr FROM sections s JOIN collections c ON c.id = s.collection_id
                            WHERE c.slug = 'risale' AND s.name_en = ?""", (book_slug,)).fetchone()
        if not s:
            return None, []
        ids = [r[0] for r in conn.execute("SELECT id FROM hadiths WHERE section_id=? ORDER BY sort_key", (s[0],))]
        return s[1], [_quote(conn, i) for i in ids]
