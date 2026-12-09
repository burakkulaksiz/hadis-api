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
        for r in conn.execute("""SELECT id, number, level, name_ar, name_tr, parent_id FROM sections
                                 WHERE collection_id=? AND level IN (1, 2) ORDER BY sort_key""", (coll,)):
            if r["level"] == 1:
                current = {"id": r["id"], "name_ar": r["name_ar"], "name_tr": r["name_tr"], "kitabs": []}
                out.append(current)
            elif counts.get(r["id"]) and current is not None:
                current["kitabs"].append({"id": r["id"], "number": r["number"], "name_ar": r["name_ar"],
                                          "name_tr": r["name_tr"], "count": counts[r["id"]]})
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
                                    json_extract(l.note, '$.ref') AS ref, json_extract(l.note, '$.outside_codes') AS outside
                             FROM hadith_links l WHERE l.hadith_id_a = ? AND l.relation LIKE 'jamiusul_%'
                             ORDER BY score DESC""", (hid,)):
        book = r["relation"].split("_", 1)[1]
        has_tr = conn.execute("""SELECT 1 FROM hadith_texts WHERE hadith_id=? AND language='tr'""",
                              (r["hadith_id_b"],)).fetchone() is not None
        matches.append({"book": book, "book_name": BOOK_NAMES.get(book, book), "number": r["ref"],
                        "score": r["score"], "has_tr": has_tr, "hadith_id": r["hadith_id_b"],
                        "outside_codes": bool(r["outside"])})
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


def _kitab_of(path_list):
    return next((p for p in path_list if p["level"] == 2), None)


def search(q, lang="tr", page=1, per_page=20):
    """Konu başlıklarında ve Câmi' maddelerinde arama.

    - tr: başlıkların Türkçesi + maddelerin eşleşen rivayetlerinin Türkçe metni
    - ar: başlıkların Arapçası + Câmi' madde metni (harekesiz/normalize)
    """
    import re as _re

    from hadis.normalize import normalize

    nq = normalize(q, lang)
    tokens = _re.findall(r"\w+", nq)
    if not tokens:
        return {"titles": [], "entries": [], "total": 0}
    match = " ".join(f'"{t}"*' for t in tokens)
    with db() as conn:
        coll = _coll(conn)
        if coll is None:
            return {"titles": [], "entries": [], "total": 0}
        counts = section_counts(conn, coll)
        titles = []
        for r in conn.execute("SELECT id, level, name_ar, name_tr FROM sections WHERE collection_id=? ORDER BY sort_key", (coll,)):
            name = r["name_tr"] if lang == "tr" else r["name_ar"]
            if name and counts.get(r["id"]) and all(t in normalize(name, lang) for t in tokens):
                titles.append({**dict(r), "count": counts[r["id"]], "path": path(conn, r["id"])})
        if lang == "ar":
            rows = conn.execute(
                """WITH m AS MATERIALIZED (SELECT t.hadith_id AS hid, bm25(texts_fts) AS r FROM texts_fts
                              JOIN hadith_texts t ON t.id = texts_fts.rowid WHERE texts_fts MATCH ?)
                   SELECT h.id, MIN(m.r) AS r FROM m JOIN hadiths h ON h.id = m.hid
                   WHERE h.collection_id = ? GROUP BY h.id ORDER BY r""", (match, coll)).fetchall()
        else:
            rows = conn.execute(
                """WITH m AS MATERIALIZED (SELECT t.hadith_id AS hid, bm25(texts_fts) AS r FROM texts_fts
                              JOIN hadith_texts t ON t.id = texts_fts.rowid
                              WHERE texts_fts MATCH ? AND t.language = 'tr')
                   SELECT l.hadith_id_a AS id, MIN(m.r) AS r FROM m JOIN hadith_links l ON l.hadith_id_b = m.hid
                   WHERE l.relation IN ('jamiusul_bukhari','jamiusul_muslim','jamiusul_abudawud',
                                        'jamiusul_tirmidhi','jamiusul_nasai','jamiusul_malik')
                   GROUP BY l.hadith_id_a ORDER BY r""", (match,)).fetchall()
        ids = [r[0] for r in rows]
        total = len(ids)
        page_ids = ids[(page - 1) * per_page: page * per_page]
        positions = {}
        entries = []
        for hid in page_ids:
            e = entry(conn, hid)
            kitab = _kitab_of(e["path"])
            if kitab:
                if kitab["id"] not in positions:
                    positions[kitab["id"]] = {x: i + 1 for i, x in enumerate(entry_ids(conn, kitab["id"]))}
                e["kitab"] = kitab
                e["position"] = positions[kitab["id"]].get(hid)
            entries.append(e)
        return {"titles": titles[:30], "titles_total": len(titles), "entries": entries, "total": total}


def progress_key(section_number):
    """İlerleme anahtarı: bölümün kaynak sırasına dayalı numarası (DB ID'si her deploy'da değişebilir)."""
    return f"jamiusul:k{section_number}"


def section_number(section_id):
    with db() as conn:
        r = conn.execute("SELECT number FROM sections WHERE id=?", (section_id,)).fetchone()
        return r[0] if r else None


def entry_by_number(number):
    with db() as conn:
        r = conn.execute("""SELECT n.hadith_id FROM hadith_numbers n JOIN collections c ON c.id = n.collection_id
                            WHERE c.slug = ? AND n.scheme = 'openiti.jamiusul' AND n.value = ?""",
                         (COLLECTION, number)).fetchone()
        return entry(conn, r[0]) if r else None
