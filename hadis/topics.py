"""Konu konu okuma (Câmiu'l-Usûl tasnifi) için sorgular."""
import json

from hadis.api import db, hadith_detail

BOOK_NAMES = {"bukhari": "Buhârî", "muslim": "Müslim", "abudawud": "Ebû Dâvûd", "tirmidhi": "Tirmizî",
              "nasai": "Nesâî", "malik": "Muvatta", "ibnmajah": "İbn Mâce"}
COLLECTION = "jamiusul"


def _coll(conn):
    r = conn.execute("SELECT id FROM collections WHERE slug=?", (COLLECTION,)).fetchone()
    return r[0] if r else None


DESC_CTE = """WITH RECURSIVE tree(id) AS (SELECT ? UNION ALL SELECT s.id FROM sections s JOIN tree t ON s.parent_id = t.id)"""


def section_counts(conn, coll):
    """Her bölüm için kendisi + alt bölümlerdeki madde sayısı."""
    direct = dict(conn.execute("SELECT section_id, COUNT(*) FROM hadiths WHERE collection_id=? GROUP BY 1", (coll,)))
    rows = conn.execute("SELECT id, parent_id FROM sections WHERE collection_id=? ORDER BY sort_key DESC", (coll,)).fetchall()
    total = dict(direct)
    for sid, parent in rows:  # çocuklar ebeveynden sonra eklendiği için ters sırada toplanır
        if parent is not None:
            total[parent] = total.get(parent, 0) + total.get(sid, 0)
    return total


def kitabs():
    """Harf > kitap listesi (madde içeren)."""
    with db() as conn:
        coll = _coll(conn)
        if coll is None:
            return []
        counts = section_counts(conn, coll)
        out, current = [], None
        for r in conn.execute("""SELECT id, level, name_ar, name_tr, parent_id FROM sections
                                 WHERE collection_id=? AND level IN (1, 2) ORDER BY sort_key""", (coll,)):
            if r["level"] == 1:
                current = {"id": r["id"], "name_ar": r["name_ar"], "name_tr": r["name_tr"], "kitabs": []}
                out.append(current)
            elif counts.get(r["id"]) and current is not None:
                current["kitabs"].append({"id": r["id"], "name_ar": r["name_ar"], "name_tr": r["name_tr"],
                                          "count": counts[r["id"]]})
        return [h for h in out if h["kitabs"]]


def section(section_id):
    with db() as conn:
        coll = _coll(conn)
        s = conn.execute("SELECT * FROM sections WHERE id=? AND collection_id=?", (section_id, coll)).fetchone()
        if s is None:
            return None
        counts = section_counts(conn, coll)
        ids = [r[0] for r in conn.execute(DESC_CTE + " SELECT id FROM tree", (section_id,))]
        # alt ağaç (düz liste, seviye ile) ve her başlığın okuma listesindeki ilk sırası
        order = entry_ids(conn, section_id)
        first_index = {}
        pos = {hid: i + 1 for i, hid in enumerate(order)}
        for hid, sid in conn.execute(f"SELECT id, section_id FROM hadiths WHERE section_id IN ({','.join('?' * len(ids))})", ids):
            if hid in pos:
                first_index[sid] = min(first_index.get(sid, 10 ** 9), pos[hid])
        children = []
        for r in conn.execute(f"""SELECT id, level, name_ar, name_tr, parent_id, sort_key FROM sections
                                  WHERE id IN ({','.join('?' * len(ids))}) AND id != ? ORDER BY sort_key""",
                              (*ids, section_id)):
            if counts.get(r["id"]):
                starts = [first_index[k] for k in [r["id"]] + _descendants(conn, r["id"]) if k in first_index]
                children.append({**dict(r), "count": counts[r["id"]], "start": min(starts) if starts else None})
        return {"section": dict(s), "count": counts.get(section_id, 0), "children": children,
                "path": path(conn, section_id)}


def _descendants(conn, sid):
    return [r[0] for r in conn.execute(DESC_CTE + " SELECT id FROM tree WHERE id != ?", (sid, sid))]


def path(conn, section_id):
    out = []
    while section_id:
        r = conn.execute("SELECT id, level, name_ar, name_tr, parent_id FROM sections WHERE id=?", (section_id,)).fetchone()
        if r is None:
            break
        out.append(dict(r))
        section_id = r["parent_id"]
    return list(reversed(out))


def entry_ids(conn, section_id):
    return [r[0] for r in conn.execute(
        DESC_CTE + " SELECT h.id FROM hadiths h WHERE h.section_id IN (SELECT id FROM tree) ORDER BY h.sort_key",
        (section_id,))]


def entry(conn, hid):
    h = conn.execute("""SELECT h.id, h.section_id, h.attributes_json, n.value AS number FROM hadiths h
                        JOIN hadith_numbers n ON n.hadith_id = h.id AND n.scheme = 'openiti.jamiusul'
                        WHERE h.id = ?""", (hid,)).fetchone()
    attrs = json.loads(h["attributes_json"] or "{}")
    t = conn.execute("""SELECT t.text, e.code AS edition, e.version, src.code AS source, src.license
                        FROM hadith_texts t JOIN editions e ON e.id = t.edition_id JOIN sources src ON src.id = e.source_id
                        WHERE t.hadith_id = ?""", (hid,)).fetchone()
    matches = []
    for r in conn.execute("""SELECT l.hadith_id_b, l.relation, json_extract(l.note, '$.score') AS score,
                                    json_extract(l.note, '$.ref') AS ref
                             FROM hadith_links l WHERE l.hadith_id_a = ? AND l.relation LIKE 'jamiusul_%'
                             ORDER BY score DESC""", (hid,)):
        book = r["relation"].split("_", 1)[1]
        has_tr = conn.execute("""SELECT 1 FROM hadith_texts WHERE hadith_id=? AND language='tr'""",
                              (r["hadith_id_b"],)).fetchone() is not None
        matches.append({"book": book, "book_name": BOOK_NAMES.get(book, book), "number": r["ref"],
                        "score": r["score"], "has_tr": has_tr, "hadith_id": r["hadith_id_b"]})
    best = next((m for m in matches if m["has_tr"]), None)
    return {
        "id": hid, "number": h["number"], "books": [BOOK_NAMES[b] for b in attrs.get("books", [])],
        "razin": attrs.get("razin", False), "text": dict(t) if t else None,
        "path": path(conn, h["section_id"]), "matches": matches,
        "turkish": hadith_detail(conn, best["hadith_id"]) if best else None, "turkish_match": best,
    }


def read(kitab_id, i):
    with db() as conn:
        ids = entry_ids(conn, kitab_id)
        if not ids:
            return 0, None
        i = min(max(1, i), len(ids))
        return len(ids), entry(conn, ids[i - 1])


def ibnmajah_zawaid_ids(conn):
    return [r[0] for r in conn.execute(
        """SELECT h.id FROM hadiths h JOIN collections c ON c.id = h.collection_id WHERE c.slug = 'ibnmajah'
           AND NOT EXISTS (SELECT 1 FROM hadith_links l WHERE l.hadith_id_a = h.id AND l.relation = 'ibnmajah_in_jamiusul')
           ORDER BY h.sort_key""")]


def read_zawaid(i):
    with db() as conn:
        if conn.execute("SELECT 1 FROM hadith_links WHERE relation='ibnmajah_in_jamiusul' LIMIT 1").fetchone() is None:
            return 0, None
        ids = ibnmajah_zawaid_ids(conn)
        if not ids:
            return 0, None
        i = min(max(1, i), len(ids))
        return len(ids), hadith_detail(conn, ids[i - 1])
