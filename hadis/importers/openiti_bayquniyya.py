"""Beykûniyye manzumesi (hadis usulü, 34 beyit) içe aktarıcı.

- Arapça beyitler: OpenITI (sabit commit), değiştirilmeden.
- Türkçe: yapay zekâ tercümesi (Claude), ayrı katman ve etiketli; açıklamalar proje açıklaması
  (hadis/data/beykuniyye_tr.json).

Kullanım: python -m hadis.importers.openiti_bayquniyya [--db yol]
"""
import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from hadis.db import connect, init_schema
from hadis.importers.openiti_common import body, clean_line, fetch, raw_url
from hadis.normalize import normalize

REPO = "1100AH"
COMMIT = "aef851961abf65f7cc4986a0fb420179d60f81c4"
VERSION_URI = "1080IbnMuhammadBayquniDimashqi.ManzumaBayquniyya.Shamela0008567-ara1"
PATH = f"data/1080IbnMuhammadBayquniDimashqi/1080IbnMuhammadBayquniDimashqi.ManzumaBayquniyya/{VERSION_URI}"
TR_FILE = Path(__file__).resolve().parent.parent / "data" / "beykuniyye_tr.json"
TR_VERSION = "2026-12-10"
COLLECTION = ("beykuniyye", "Beykûniyye Manzumesi (hadis usulü)", "al-Manzuma al-Bayquniyya", "المنظومة البيقونية")


def parse(text):
    beyits, cur = [], None
    for raw in body(text).splitlines():
        m = re.match(r"^### \| (\d+) - *$", raw)
        if m:
            cur = {"number": int(m.group(1)), "lines": []}
            beyits.append(cur)
            continue
        if raw.startswith("###"):
            continue
        if cur is not None:
            line = clean_line(raw)
            if line:
                cur["lines"].append(line)
    for b in beyits:
        b["text"] = " ".join(b.pop("lines")).strip()
    return beyits


def run(db_path=None, refresh=False, log=print):
    raw, _ = fetch(REPO, COMMIT, PATH, refresh)
    beyits = parse(raw.decode("utf-8"))
    tr = json.loads(TR_FILE.read_text(encoding="utf-8"))["beyitler"]
    conn = connect(db_path)
    init_schema(conn)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with conn:
        for code, name, url, lic in (("openiti", "OpenITI: a Machine-Readable Corpus of Islamicate Texts",
                                      "https://github.com/OpenITI", "CC BY-NC-SA 4.0"),
                                     ("proje", "Hadis API projesi", None, "Yapay zekâ tercümesi ve proje açıklaması")):
            conn.execute("""INSERT INTO sources(code, name, url, license) VALUES (?,?,?,?)
                            ON CONFLICT(code) DO UPDATE SET name=excluded.name, url=excluded.url, license=excluded.license""",
                         (code, name, url, lic))
        src = {r[0]: r[1] for r in conn.execute("SELECT code, id FROM sources")}
        slug, ctr, cen, car = COLLECTION
        conn.execute("""INSERT INTO collections(slug, name_tr, name_en, name_ar, kind) VALUES (?,?,?,?, 'usul')
                        ON CONFLICT(slug) DO UPDATE SET name_tr=excluded.name_tr, name_en=excluded.name_en,
                          name_ar=excluded.name_ar, kind=excluded.kind""", (slug, ctr, cen, car))
        coll = conn.execute("SELECT id FROM collections WHERE slug=?", (slug,)).fetchone()[0]
        editions = [
            (src["openiti"], VERSION_URI, "ar", "original", "Ömer b. Muhammed el-Beykûnî (ö. 1080)", COMMIT,
             raw_url(REPO, COMMIT, PATH), hashlib.sha256(raw).hexdigest()),
            (src["proje"], "beykuniyye-yz-tr", "tr", "translation_ai", "Claude (yapay zekâ)", TR_VERSION, None,
             hashlib.sha256(TR_FILE.read_bytes()).hexdigest()),
            (src["proje"], "beykuniyye-aciklama", "tr", "commentary_project", "Hadis API projesi", TR_VERSION, None,
             hashlib.sha256(TR_FILE.read_bytes()).hexdigest()),
        ]
        eds = {}
        for s, code, lang, kind, author, version, url, sha in editions:
            conn.execute("""INSERT INTO editions(source_id, code, collection_id, language, kind, author, version, url,
                                                 content_sha256, fetched_at, metadata_json) VALUES (?,?,?,?,?,?,?,?,?,?,?)
                            ON CONFLICT(source_id, code) DO UPDATE SET collection_id=excluded.collection_id,
                              language=excluded.language, kind=excluded.kind, author=excluded.author,
                              version=excluded.version, url=excluded.url, content_sha256=excluded.content_sha256,
                              fetched_at=excluded.fetched_at""",
                         (s, code, coll, lang, kind, author, version, url, sha, now,
                          json.dumps({"translated_from": VERSION_URI} if kind != "original" else {}, ensure_ascii=False)))
            eds[code] = conn.execute("SELECT id FROM editions WHERE source_id=? AND code=?", (s, code)).fetchone()[0]
        existing = {v: h for v, h in conn.execute(
            "SELECT value, hadith_id FROM hadith_numbers WHERE collection_id=? AND scheme='beyit'", (coll,))}
        missing = []
        for b in beyits:
            value = str(b["number"])
            t = tr.get(value)
            if t is None:
                missing.append(value)
            attrs = {"terms": t["terms"] if t else []}
            hid = existing.get(value)
            if hid is None:
                hid = conn.execute("INSERT INTO hadiths(collection_id, sort_key, attributes_json) VALUES (?,?,?)",
                                   (coll, float(b["number"]), json.dumps(attrs))).lastrowid
                conn.execute("INSERT INTO hadith_numbers(hadith_id, scheme, value, source_id, collection_id) VALUES (?,?,?,?,?)",
                             (hid, "beyit", value, src["openiti"], coll))
            else:
                conn.execute("UPDATE hadiths SET attributes_json=? WHERE id=?", (json.dumps(attrs), hid))
            layers = [(VERSION_URI, "ar", "original", b["text"])]
            if t:
                layers.append(("beykuniyye-yz-tr", "tr", "translation_ai", t["tr"]))
                if t.get("aciklama"):
                    layers.append(("beykuniyye-aciklama", "tr", "commentary_project", t["aciklama"]))
            for code, lang, kind, text in layers:
                conn.execute("""INSERT INTO hadith_texts(hadith_id, edition_id, language, kind, text, text_normalized)
                                VALUES (?,?,?,?,?,?) ON CONFLICT(hadith_id, edition_id) DO UPDATE SET
                                text=excluded.text, text_normalized=excluded.text_normalized""",
                             (hid, eds[code], lang, kind, text, normalize(text, lang)))
    log(f"Beykûniyye: {len(beyits)} beyit, Türkçesi eksik: {missing or 'yok'}")
    if len(beyits) != 34:
        raise SystemExit(f"Beklenen 34 beyit, bulunan {len(beyits)}")
    return conn, beyits


def poem(conn):
    rows = conn.execute(
        """SELECT h.id, n.value, h.attributes_json FROM hadiths h JOIN collections c ON c.id = h.collection_id
           JOIN hadith_numbers n ON n.hadith_id = h.id AND n.scheme = 'beyit' WHERE c.slug = 'beykuniyye'
           ORDER BY h.sort_key""").fetchall()
    out = []
    for hid, num, attrs in rows:
        layers = {k: (t, v, a, sc) for k, t, v, a, sc in conn.execute(
            """SELECT t.kind, t.text, e.version, e.author, src.license FROM hadith_texts t
               JOIN editions e ON e.id = t.edition_id JOIN sources src ON src.id = e.source_id
               WHERE t.hadith_id = ?""", (hid,))}
        out.append({"number": num, "terms": json.loads(attrs or "{}").get("terms", []),
                    "ar": layers.get("original", (None,))[0], "tr": layers.get("translation_ai", (None,))[0],
                    "aciklama": layers.get("commentary_project", (None,))[0]})
    return out


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db")
    p.add_argument("--refresh", action="store_true")
    a = p.parse_args(argv)
    run(a.db, a.refresh)


if __name__ == "__main__":
    main()
