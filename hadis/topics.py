"""Konu konu okuma: Câmiu'l-Usûl tasnifi ve HadeethEnc kategorileri için sorgular."""
import json
import re

from hadis.api import db, hadith_detail
from hadis.normalize import normalize

BOOK_NAMES = {"bukhari": "Buhârî", "muslim": "Müslim", "abudawud": "Ebû Dâvûd", "tirmidhi": "Tirmizî",
              "nasai": "Nesâî", "malik": "Muvatta", "ibnmajah": "İbn Mâce"}
COLLECTION = "jamiusul"
TAXONOMIES = {
    "jamiusul": {"title": "Câmiu'l-Usûl", "scheme": "openiti.jamiusul",
                 "note": "Tasnif: İbnü'l-Esîr, Câmiu'l-Usûl (İbrahim Canan'ın Kütüb-i Sitte'sinin dayandığı sıra). "
                         "Başlıkların Türkçesi proje çevirisidir."},
    "hadeethenc": {"title": "HadeethEnc", "scheme": "hadeethenc.id",
                   "note": "Kaynak: HadeethEnc.com Türkçe (seçilmiş sahih hadisler). Konular ve metinler kaynaktan, "
                           "değiştirilmeden; sürüm numarası kartlarda."},
}
DESC_CTE = """WITH RECURSIVE tree(id) AS (SELECT ? UNION ALL SELECT s.id FROM sections s JOIN tree t ON s.parent_id = t.id)"""


def _coll(conn, slug=COLLECTION):
    r = conn.execute("SELECT id FROM collections WHERE slug=?", (slug,)).fetchone()
    return r[0] if r else None


def section_counts(conn, coll):
    """Her bölüm için kendisi + alt bölümlerdeki farklı hadis sayısı."""
    members = {}
    for sid, hid in conn.execute("""SELECT m.section_id, m.hadith_id FROM section_members m
                                    JOIN sections s ON s.id = m.section_id WHERE s.collection_id = ?""", (coll,)):
        members.setdefault(sid, set()).add(hid)
    rows = conn.execute("SELECT id, parent_id FROM sections WHERE collection_id=? ORDER BY level DESC", (coll,)).fetchall()
    total = {sid: set(v) for sid, v in members.items()}
    for sid, parent in rows:  # en derin seviyeden yukarı doğru birleştir
        if parent is not None and sid in total:
            total.setdefault(parent, set()).update(total[sid])
    return {k: len(v) for k, v in total.items()}


def kitabs(slug=COLLECTION):
    """1. seviye gruplar > 2. seviye kartlar (madde içerenler)."""
    with db() as conn:
        coll = _coll(conn, slug)
        if coll is None:
            return []
        counts = section_counts(conn, coll)
        out, by_id = [], {}
        for r in conn.execute("""SELECT id, number, level, name_ar, name_tr, parent_id FROM sections
                                 WHERE collection_id=? AND level IN (1, 2) ORDER BY level, sort_key""", (coll,)):
            if r["level"] == 1:
                g = {"id": r["id"], "number": r["number"], "name_ar": r["name_ar"], "name_tr": r["name_tr"],
                     "count": counts.get(r["id"], 0), "kitabs": []}
                by_id[r["id"]] = g
                out.append(g)
            elif counts.get(r["id"]) and r["parent_id"] in by_id:
                by_id[r["parent_id"]]["kitabs"].append({"id": r["id"], "number": r["number"], "name_ar": r["name_ar"],
                                                        "name_tr": r["name_tr"], "count": counts[r["id"]]})
        for g in out:  # alt konusu olmayan ama hadis içeren grup kendisi kart olur
            if not g["kitabs"] and g["count"]:
                g["kitabs"].append({k: g[k] for k in ("id", "number", "name_ar", "name_tr", "count")})
        return [g for g in out if g["kitabs"]]


def _descendants(conn, sid):
    return [r[0] for r in conn.execute(DESC_CTE + " SELECT id FROM tree WHERE id != ?", (sid, sid))]


def path(conn, section_id):
    out = []
    while section_id:
        r = conn.execute("SELECT id, level, number, name_ar, name_tr, parent_id FROM sections WHERE id=?",
                         (section_id,)).fetchone()
        if r is None:
            break
        out.append(dict(r))
        section_id = r["parent_id"]
    return list(reversed(out))


def entry_ids(conn, section_id):
    return [r[0] for r in conn.execute(
        DESC_CTE + """ SELECT h.id FROM hadiths h JOIN section_members m ON m.hadith_id = h.id
                       WHERE m.section_id IN (SELECT id FROM tree) GROUP BY h.id ORDER BY MIN(h.sort_key)""",
        (section_id,))]


def section_slug(conn, section_id):
    r = conn.execute("""SELECT c.slug FROM sections s JOIN collections c ON c.id = s.collection_id WHERE s.id=?""",
                     (section_id,)).fetchone()
    return r[0] if r else None


def section(section_id):
    with db() as conn:
        s = conn.execute("SELECT * FROM sections WHERE id=?", (section_id,)).fetchone()
        if s is None:
            return None
        coll = s["collection_id"]
        counts = section_counts(conn, coll)
        ids = [section_id] + _descendants(conn, section_id)
        order = entry_ids(conn, section_id)
        pos = {hid: i + 1 for i, hid in enumerate(order)}
        first_index = {}
        ph = ",".join("?" * len(ids))
        for sid, hid in conn.execute(f"SELECT section_id, hadith_id FROM section_members WHERE section_id IN ({ph})", ids):
            if hid in pos:
                first_index[sid] = min(first_index.get(sid, 10 ** 9), pos[hid])
        rows = conn.execute(f"""SELECT id, level, name_ar, name_tr, parent_id, sort_key FROM sections
                                  WHERE id IN ({ph}) AND id != ? ORDER BY sort_key""", (*ids, section_id)).fetchall()
        kids = {}
        for r in rows:
            kids.setdefault(r["parent_id"], []).append(r)
        children = []

        def walk(pid):  # ağaç sırası (derinlik öncelikli)
            for r in kids.get(pid, []):
                if counts.get(r["id"]):
                    starts = [first_index[k] for k in [r["id"]] + _descendants(conn, r["id"]) if k in first_index]
                    children.append({**dict(r), "count": counts[r["id"]], "start": min(starts) if starts else None})
                    walk(r["id"])
        walk(section_id)
        return {"section": dict(s), "count": counts.get(section_id, 0), "children": children,
                "path": path(conn, section_id), "slug": section_slug(conn, section_id)}


def _jamiusul_entry(conn, hid):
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
        has_tr = conn.execute("SELECT 1 FROM hadith_texts WHERE hadith_id=? AND language='tr'",
                              (r["hadith_id_b"],)).fetchone() is not None
        matches.append({"book": book, "book_name": BOOK_NAMES.get(book, book), "number": r["ref"],
                        "score": r["score"], "has_tr": has_tr, "hadith_id": r["hadith_id_b"],
                        "outside_codes": bool(r["outside"])})
    best = next((m for m in matches if m["has_tr"]), None)
    he = [dict(r) for r in conn.execute(
        """SELECT n.value AS number, json_extract(h.attributes_json, '$.title') AS title,
                  json_extract(l.note, '$.score') AS score, t.text AS turkish, e.version
           FROM hadith_links l JOIN hadiths h ON h.id = l.hadith_id_a
           JOIN hadith_numbers n ON n.hadith_id = h.id AND n.scheme = 'hadeethenc.id'
           LEFT JOIN hadith_texts t ON t.hadith_id = h.id AND t.edition_id = (SELECT id FROM editions WHERE code = 'hadeethenc-tr')
           LEFT JOIN editions e ON e.id = t.edition_id
           WHERE l.hadith_id_b = ? AND l.relation = 'hadeethenc_jamiusul' ORDER BY score DESC""", (hid,))]
    return {
        "kind": "jamiusul", "collection": "jamiusul", "hadeethenc": he,
        "he_turkish": next((x for x in he if x["turkish"]), None) if best is None else None,
        "id": hid, "number": h["number"], "books": [BOOK_NAMES[b] for b in attrs.get("books", [])],
        "razin": attrs.get("razin", False), "text": dict(t) if t else None,
        "path": path(conn, h["section_id"]), "matches": matches,
        "turkish": hadith_detail(conn, best["hadith_id"]) if best else None, "turkish_match": best,
    }


def _hadeethenc_entry(conn, hid, section_id=None):
    h = conn.execute("""SELECT h.id, h.section_id, h.attributes_json, n.value AS number FROM hadiths h
                        JOIN hadith_numbers n ON n.hadith_id = h.id AND n.scheme = 'hadeethenc.id' WHERE h.id = ?""",
                     (hid,)).fetchone()
    attrs = json.loads(h["attributes_json"] or "{}")
    layers = {r["code"]: dict(r) for r in conn.execute(
        """SELECT e.code, t.text, e.version, src.license FROM hadith_texts t JOIN editions e ON e.id = t.edition_id
           JOIN sources src ON src.id = e.source_id WHERE t.hadith_id = ?""", (hid,))}
    hints = []
    if "hadeethenc-tr-faydalar" in layers:
        raw = layers["hadeethenc-tr-faydalar"]["text"]
        try:
            hints = [x.strip() for x in json.loads(raw) if x and x.strip()]
        except ValueError:
            hints = [raw]
    cats = [path(conn, r[0]) for r in conn.execute("SELECT section_id FROM section_members WHERE hadith_id=?", (hid,))]
    jam = conn.execute("""SELECT l.hadith_id_b, n.value FROM hadith_links l
                          JOIN hadith_numbers n ON n.hadith_id = l.hadith_id_b AND n.scheme = 'openiti.jamiusul'
                          WHERE l.hadith_id_a = ? AND l.relation = 'hadeethenc_jamiusul'""", (hid,)).fetchone()
    jamiusul = None
    if jam:
        jpath = path(conn, conn.execute("SELECT section_id FROM hadiths WHERE id=?", (jam[0],)).fetchone()[0])
        kitab = _kitab_of(jpath)
        position = entry_ids(conn, kitab["id"]).index(jam[0]) + 1 if kitab else None
        jamiusul = {"number": jam[1], "kitab": kitab, "position": position}
    version = next((v["version"] for v in layers.values()), None)
    return {
        "kind": "hadeethenc", "collection": "hadeethenc", "id": hid, "number": h["number"],
        "title": attrs.get("title"), "grade": attrs.get("grade"), "attribution": attrs.get("attribution"),
        "turkish": (layers.get("hadeethenc-tr") or {}).get("text"), "arabic": (layers.get("hadeethenc-ar") or {}).get("text"),
        "explanation": (layers.get("hadeethenc-tr-serh") or {}).get("text"), "hints": hints,
        "version": version, "license": next((v["license"] for v in layers.values()), None),
        "path": path(conn, section_id or h["section_id"]), "categories": cats,
        "url": f"https://hadeethenc.com/tr/browse/hadith/{h['number']}", "jamiusul": jamiusul,
    }


def entry(conn, hid, section_id=None):
    slug = conn.execute("""SELECT c.slug FROM hadiths h JOIN collections c ON c.id = h.collection_id WHERE h.id=?""",
                        (hid,)).fetchone()[0]
    if slug == "hadeethenc":
        return _hadeethenc_entry(conn, hid, section_id)
    return _jamiusul_entry(conn, hid)


def read(section_id, i):
    with db() as conn:
        ids = entry_ids(conn, section_id)
        if not ids:
            return 0, None
        i = min(max(1, i), len(ids))
        return len(ids), entry(conn, ids[i - 1], section_id)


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
    return next((p for p in path_list if p["level"] == 2), None) or (path_list[0] if path_list else None)


def search(q, lang="tr", page=1, per_page=20, collection=COLLECTION):
    """Konu başlıklarında ve maddelerde arama.

    Câmiu'l-Usûl: tr = eşleşen rivayetlerin Türkçesi, ar = Câmi' metni.
    HadeethEnc: tr = Türkçe tercüme, ar = Arapça metin (şerh aranmaz).
    """
    tokens = re.findall(r"\w+", normalize(q, lang))
    empty = {"titles": [], "titles_total": 0, "entries": [], "total": 0}
    if not tokens:
        return empty
    match = " ".join(f'"{t}"*' for t in tokens)
    with db() as conn:
        coll = _coll(conn, collection)
        if coll is None:
            return empty
        counts = section_counts(conn, coll)
        titles = []
        for r in conn.execute("SELECT id, level, name_ar, name_tr FROM sections WHERE collection_id=? ORDER BY sort_key", (coll,)):
            name = r["name_tr"] if lang == "tr" else r["name_ar"]
            if name and counts.get(r["id"]) and all(t in normalize(name, lang) for t in tokens):
                titles.append({**dict(r), "count": counts[r["id"]], "path": path(conn, r["id"])})
        if collection == "jamiusul" and lang == "tr":
            rows = conn.execute(
                """WITH m AS MATERIALIZED (SELECT t.hadith_id AS hid, bm25(texts_fts) AS r FROM texts_fts
                              JOIN hadith_texts t ON t.id = texts_fts.rowid
                              WHERE texts_fts MATCH ? AND t.language = 'tr')
                   SELECT l.hadith_id_a AS id, MIN(m.r) AS r FROM m JOIN hadith_links l ON l.hadith_id_b = m.hid
                   WHERE l.relation IN ('jamiusul_bukhari','jamiusul_muslim','jamiusul_abudawud',
                                        'jamiusul_tirmidhi','jamiusul_nasai','jamiusul_malik','jamiusul_ibnmajah')
                   GROUP BY l.hadith_id_a ORDER BY r""", (match,)).fetchall()
        else:
            kinds = ("original",) if lang == "ar" else ("translation",)
            rows = conn.execute(
                f"""WITH m AS MATERIALIZED (SELECT t.hadith_id AS hid, t.kind, bm25(texts_fts) AS r FROM texts_fts
                              JOIN hadith_texts t ON t.id = texts_fts.rowid WHERE texts_fts MATCH ?)
                   SELECT h.id, MIN(m.r) AS r FROM m JOIN hadiths h ON h.id = m.hid
                   WHERE h.collection_id = ? AND m.kind IN ({','.join('?' * len(kinds))})
                   GROUP BY h.id ORDER BY r""", (match, coll, *kinds)).fetchall()
        ids = [r[0] for r in rows]
        positions, entries = {}, []
        for hid in ids[(page - 1) * per_page: page * per_page]:
            e = entry(conn, hid)
            kitab = _kitab_of(e["path"])
            if kitab:
                if kitab["id"] not in positions:
                    positions[kitab["id"]] = {x: i + 1 for i, x in enumerate(entry_ids(conn, kitab["id"]))}
                e["kitab"] = kitab
                e["position"] = positions[kitab["id"]].get(hid)
            entries.append(e)
        return {"titles": titles[:30], "titles_total": len(titles), "entries": entries, "total": len(ids)}


def progress_key(section_number, slug=COLLECTION):
    """İlerleme anahtarı: bölümün kalıcı numarası (DB ID'si her deploy'da değişebilir)."""
    return f"{slug}:k{section_number}"


def section_number(section_id):
    with db() as conn:
        r = conn.execute("SELECT number FROM sections WHERE id=?", (section_id,)).fetchone()
        return r[0] if r else None


def entry_by_number(number, collection=COLLECTION):
    scheme = TAXONOMIES[collection]["scheme"]
    with db() as conn:
        r = conn.execute("""SELECT n.hadith_id FROM hadith_numbers n JOIN collections c ON c.id = n.collection_id
                            WHERE c.slug = ? AND n.scheme = ? AND n.value = ?""", (collection, scheme, number)).fetchone()
        return entry(conn, r[0]) if r else None
