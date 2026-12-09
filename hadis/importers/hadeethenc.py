"""HadeethEnc.com Türkçe veri seti içe aktarıcı.

Kullanım şartları: içerik değiştirilmeden, HadeethEnc.com kaynak ve sürüm numarası belirtilerek
yeniden yayınlanabilir. Metinler olduğu gibi saklanır; şerh ve faydalar ayrı katmanlardır.
Konular (kategori ağacı) ve hadislerin konu üyelikleri kaynaktan gelir.

Kullanım: python -m hadis.importers.hadeethenc [--db yol] [--refresh]
"""
import argparse
import hashlib
import io
import json
import re
import sqlite3
import urllib.request
import zipfile
from datetime import datetime, timezone

from hadis.db import ROOT, connect, init_schema
from hadis.normalize import normalize

LANG = "tr"
SQLITE_URL = f"https://hadeethenc.com/{LANG}/browse/download/{LANG}/sqlite"
CSV_URL = f"https://hadeethenc.com/{LANG}/browse/download/{LANG}/csv"
SOURCE = {"code": "hadeethenc", "name": "HadeethEnc.com: Tercüme Edilmiş Nebevî Hadisler Ansiklopedisi",
          "url": f"https://hadeethenc.com/{LANG}",
          "license": "İçerik değiştirilmeden, HadeethEnc.com kaynak ve sürüm numarası belirtilerek yeniden yayınlanabilir"}
COLLECTION = ("hadeethenc", "HadeethEnc: Tercüme Edilmiş Hadisler", "HadeethEnc", "موسوعة الأحاديث النبوية المترجمة")
RAW = ROOT / "data" / "raw" / "hadeethenc"
# (baskı kodu, dil, tür, sütun)
LAYERS = [
    ("hadeethenc-tr", "tr", "translation", "hadeeth"),
    ("hadeethenc-ar", "ar", "original", "hadeeth_ar"),
    ("hadeethenc-tr-serh", "tr", "commentary", "explanation"),
    ("hadeethenc-tr-faydalar", "tr", "commentary_hints", "hints"),
]
VERSION_RE = re.compile(r"\(v(\d+\.\d+\.\d+)\)")


def _get(url, headers=None):
    req = urllib.request.Request(url, headers={"User-Agent": "hadis-api-importer", **(headers or {})})
    with urllib.request.urlopen(req, timeout=300) as r:
        return r.read()


def fetch(refresh=False):
    """(sürüm, sqlite baytları, zip baytları). Sürüm CSV başlığından okunur."""
    RAW.mkdir(parents=True, exist_ok=True)
    cached = sorted(RAW.glob("*/hadeethenc-tr.zip"))
    if cached and not refresh:
        z = cached[-1]
        version = z.parent.name
        data = z.read_bytes()
    else:
        head = _get(CSV_URL, {"Range": "bytes=0-4095"})[:4096].decode("utf-8", "ignore")
        m = VERSION_RE.search(head)
        if not m:
            raise RuntimeError("HadeethEnc sürüm numarası CSV başlığında bulunamadı")
        version = m.group(1)
        data = _get(SQLITE_URL)
        (RAW / version).mkdir(parents=True, exist_ok=True)
        (RAW / version / "hadeethenc-tr.zip").write_bytes(data)
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        name = next(n for n in zf.namelist() if n.endswith(".sqlite"))
        db_bytes = zf.read(name)
    return version, db_bytes, data


def run(db_path=None, refresh=False, log=print):
    version, db_bytes, zbytes = fetch(refresh)
    tmp = RAW / version / "hadeethenc-tr.sqlite"
    tmp.write_bytes(db_bytes)
    src_db = sqlite3.connect(tmp)
    src_db.row_factory = sqlite3.Row
    cats = src_db.execute("SELECT id, title, parent_id FROM categories ORDER BY id").fetchall()
    hads = src_db.execute("SELECT * FROM hadeeths ORDER BY tarteeb, id").fetchall()
    members = src_db.execute("SELECT category_id, hadeeth_id FROM category_hadeeth").fetchall()

    conn = connect(db_path)
    init_schema(conn)
    with conn:
        conn.execute("""INSERT INTO sources(code, name, url, license) VALUES (:code,:name,:url,:license)
                        ON CONFLICT(code) DO UPDATE SET name=excluded.name, url=excluded.url, license=excluded.license""",
                     SOURCE)
        src = conn.execute("SELECT id FROM sources WHERE code='hadeethenc'").fetchone()[0]
        slug, tr, en, ar = COLLECTION
        conn.execute("""INSERT INTO collections(slug, name_tr, name_en, name_ar, kind) VALUES (?,?,?,?, 'selection')
                        ON CONFLICT(slug) DO UPDATE SET name_tr=excluded.name_tr, name_en=excluded.name_en,
                          name_ar=excluded.name_ar, kind=excluded.kind""", (slug, tr, en, ar))
        coll = conn.execute("SELECT id FROM collections WHERE slug=?", (slug,)).fetchone()[0]
        sha = hashlib.sha256(zbytes).hexdigest()
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        eds = {}
        for code, lang, kind, col in LAYERS:
            meta = {"download": SQLITE_URL, "column": col, "check": f"https://hadeethenc.com/en/check/{LANG}/v{version}"}
            conn.execute(
                """INSERT INTO editions(source_id, code, collection_id, language, kind, author, version, url,
                                        content_sha256, fetched_at, metadata_json) VALUES (?,?,?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(source_id, code) DO UPDATE SET collection_id=excluded.collection_id,
                     language=excluded.language, kind=excluded.kind, version=excluded.version, url=excluded.url,
                     content_sha256=excluded.content_sha256, fetched_at=excluded.fetched_at,
                     metadata_json=excluded.metadata_json""",
                (src, code, coll, lang, kind, "HadeethEnc.com", version, SOURCE["url"], sha, now,
                 json.dumps(meta, ensure_ascii=False)))
            eds[code] = conn.execute("SELECT id FROM editions WHERE source_id=? AND code=?", (src, code)).fetchone()[0]
            conn.execute("DELETE FROM import_issues WHERE edition_id=?", (eds[code],))

        # Konu ağacı (kategori id'si kalıcı numaradır)
        conn.execute("DELETE FROM section_members WHERE section_id IN (SELECT id FROM sections WHERE collection_id=?)", (coll,))
        conn.execute("UPDATE hadiths SET section_id=NULL WHERE collection_id=?", (coll,))
        conn.execute("DELETE FROM sections WHERE collection_id=?", (coll,))
        by_id = {r["id"]: r for r in cats}

        def depth(cid):
            d, seen = 1, set()
            while by_id[cid]["parent_id"] and by_id[cid]["parent_id"] in by_id and cid not in seen:
                seen.add(cid)
                cid = by_id[cid]["parent_id"]
                d += 1
            return d

        sids = {}
        for r in sorted(cats, key=lambda r: (depth(r["id"]), r["id"])):
            parent = sids.get(r["parent_id"]) if r["parent_id"] else None
            sids[r["id"]] = conn.execute(
                """INSERT INTO sections(collection_id, source_id, number, sort_key, name_tr, name_tr_source, parent_id, level)
                   VALUES (?,?,?,?,?,?,?,?)""",
                (coll, src, str(r["id"]), float(r["id"]), r["title"], "kaynak", parent, depth(r["id"]))).lastrowid

        existing = {v: h for v, h in conn.execute(
            "SELECT value, hadith_id FROM hadith_numbers WHERE collection_id=? AND scheme='hadeethenc.id'", (coll,))}
        seen, ids = set(), {}
        for i, h in enumerate(hads):
            value = str(h["id"])
            seen.add(value)
            attrs = {"title": h["title"], "grade": h["grade"], "attribution": h["attribution"]}
            hid = existing.get(value)
            if hid is None:
                hid = conn.execute("INSERT INTO hadiths(collection_id, sort_key, attributes_json) VALUES (?,?,?)",
                                   (coll, float(i + 1), json.dumps(attrs, ensure_ascii=False))).lastrowid
            else:
                conn.execute("UPDATE hadiths SET sort_key=?, attributes_json=? WHERE id=?",
                             (float(i + 1), json.dumps(attrs, ensure_ascii=False), hid))
            ids[h["id"]] = hid
            conn.execute("DELETE FROM hadith_numbers WHERE hadith_id=?", (hid,))
            conn.execute("INSERT INTO hadith_numbers(hadith_id, scheme, value, source_id, collection_id) VALUES (?,?,?,?,?)",
                         (hid, "hadeethenc.id", value, src, coll))
            for code, lang, kind, col in LAYERS:
                text = h[col]
                if text is None or not str(text).strip():
                    conn.execute("DELETE FROM hadith_texts WHERE hadith_id=? AND edition_id=?", (hid, eds[code]))
                    if kind in ("translation", "original"):
                        conn.execute("INSERT INTO import_issues(edition_id, number, issue) VALUES (?,?,?)",
                                     (eds[code], value, "empty_text"))
                    continue
                conn.execute("""INSERT INTO hadith_texts(hadith_id, edition_id, language, kind, text, text_normalized)
                                VALUES (?,?,?,?,?,?) ON CONFLICT(hadith_id, edition_id) DO UPDATE SET
                                text=excluded.text, text_normalized=excluded.text_normalized""",
                             (hid, eds[code], lang, kind, text, normalize(text, lang)))
        for value, hid in existing.items():
            if value not in seen:
                conn.execute("DELETE FROM hadiths WHERE id=?", (hid,))
        missing = 0
        for m in members:
            if m["category_id"] in sids and m["hadeeth_id"] in ids:
                conn.execute("INSERT OR IGNORE INTO section_members(section_id, hadith_id) VALUES (?,?)",
                             (sids[m["category_id"]], ids[m["hadeeth_id"]]))
            else:
                missing += 1
        # birincil bölüm: hadisin ilk kategorisi
        conn.execute("""UPDATE hadiths SET section_id = (SELECT MIN(section_id) FROM section_members m WHERE m.hadith_id = hadiths.id)
                        WHERE collection_id = ?""", (coll,))
        conn.execute("INSERT INTO texts_fts(texts_fts) VALUES ('rebuild')")
    log(f"HadeethEnc v{version}: {len(hads)} hadis, {len(cats)} kategori, {len(members)} üyelik (eşleşmeyen {missing})")
    return conn, version, len(hads)


def verify(conn, expected):
    n = conn.execute("""SELECT COUNT(*) FROM hadiths h JOIN collections c ON c.id=h.collection_id
                        WHERE c.slug='hadeethenc'""").fetchone()[0]
    print("Kontrol:", "TAMAM" if n == expected else f"HATA ({n} != {expected})")
    return n == expected


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db")
    p.add_argument("--refresh", action="store_true")
    a = p.parse_args(argv)
    conn, _, n = run(a.db, a.refresh)
    raise SystemExit(0 if verify(conn, n) else 1)


if __name__ == "__main__":
    main()
